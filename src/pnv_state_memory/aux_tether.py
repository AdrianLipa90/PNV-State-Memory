from __future__ import annotations

from dataclasses import dataclass
import hashlib
import copy
import json
from typing import Any


class TetherError(ValueError):
    pass


def _canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _hash(domain: bytes, obj: Any) -> str:
    return hashlib.blake2b(domain + b"\x00" + _canonical(obj), digest_size=32).hexdigest()


@dataclass(frozen=True)
class AUXBinding:
    object_id: str
    state_hash: str
    lineage_hash: str
    epoch: int
    receipt_hash: str

    def as_dict(self) -> dict:
        return {
            "object_id": self.object_id,
            "state_hash": self.state_hash,
            "lineage_hash": self.lineage_hash,
            "epoch": self.epoch,
            "receipt_hash": self.receipt_hash,
        }


class EventDrivenAUXTether:
    """Tick-free AUX continuity binding.

    Continuity advances only on a committed descendant. Freshness is proven by
    exact binding equality (object id, state hash, lineage hash, epoch, receipt).
    No timer or polling is part of the state-transition semantics.
    """

    def __init__(self):
        self._current: AUXBinding | None = None
        self._objects: dict[str, dict] = {}
        self._receipts: dict[str, dict] = {}

    @property
    def current(self) -> AUXBinding | None:
        return self._current

    def _state_core(self, checkpoint: dict) -> dict:
        return {
            "schema": checkpoint.get("schema"),
            "state_id": checkpoint.get("state_id"),
            "dimension": checkpoint.get("dimension"),
            "state": checkpoint.get("state"),
            "relation": checkpoint.get("relation"),
            "parent_id": checkpoint.get("parent_id"),
            "phase": checkpoint.get("phase"),
            "geometry": checkpoint.get("geometry"),
            "metadata": checkpoint.get("metadata"),
            "object_id": checkpoint.get("object_id"),
            "integrity_hash": checkpoint.get("integrity_hash"),
        }

    def _lineage_hash(self, checkpoint: dict, parent_binding: AUXBinding | None) -> str:
        payload = {
            "parent_lineage_hash": None if parent_binding is None else parent_binding.lineage_hash,
            "parent_object_id": checkpoint.get("parent_id"),
            "object_id": checkpoint.get("object_id"),
        }
        return _hash(b"PNV_AUX_LINEAGE", payload)

    def commit(self, checkpoint: dict) -> AUXBinding:
        cp = copy.deepcopy(checkpoint)
        object_id = cp.get("object_id")
        integrity_hash = cp.get("integrity_hash")
        if not isinstance(object_id, str) or not object_id:
            raise TetherError("checkpoint object_id missing")
        if not isinstance(integrity_hash, str) or not integrity_hash:
            raise TetherError("checkpoint integrity_hash missing")

        parent = cp.get("parent_id")

        if self._current is None:
            if parent is not None:
                raise TetherError("genesis checkpoint must have parent_id=None")
            epoch = 0
            parent_binding = None
        else:
            if parent != self._current.object_id:
                raise TetherError("checkpoint is not a direct descendant of CURRENT")
            epoch = self._current.epoch + 1
            parent_binding = self._current

        state_hash = _hash(b"PNV_AUX_STATE", self._state_core(cp))
        lineage_hash = self._lineage_hash(cp, parent_binding)

        receipt_core = {
            "schema": "PNV-AUX-COMMIT/0.1",
            "object_id": object_id,
            "state_hash": state_hash,
            "lineage_hash": lineage_hash,
            "epoch": epoch,
            "parent_object_id": parent,
        }
        receipt_hash = _hash(b"PNV_AUX_RECEIPT", receipt_core)
        receipt = {**receipt_core, "receipt_hash": receipt_hash}

        binding = AUXBinding(
            object_id=object_id,
            state_hash=state_hash,
            lineage_hash=lineage_hash,
            epoch=epoch,
            receipt_hash=receipt_hash,
        )

        self._objects[object_id] = cp
        self._receipts[receipt_hash] = receipt
        self._current = binding
        return binding

    def verify_freshness(self, checkpoint: dict, binding: AUXBinding | None = None) -> bool:
        b = self._current if binding is None else binding
        if b is None:
            return False
        if checkpoint.get("object_id") != b.object_id:
            return False

        state_hash = _hash(b"PNV_AUX_STATE", self._state_core(checkpoint))
        if state_hash != b.state_hash:
            return False

        receipt = self._receipts.get(b.receipt_hash)
        if receipt is None:
            return False
        if receipt["object_id"] != b.object_id:
            return False
        if receipt["state_hash"] != b.state_hash:
            return False
        if receipt["lineage_hash"] != b.lineage_hash:
            return False
        if receipt["epoch"] != b.epoch:
            return False

        expected_receipt_hash = _hash(
            b"PNV_AUX_RECEIPT",
            {k: receipt[k] for k in (
                "schema",
                "object_id",
                "state_hash",
                "lineage_hash",
                "epoch",
                "parent_object_id",
            )},
        )
        return expected_receipt_hash == b.receipt_hash

    def restore_current(self) -> dict:
        if self._current is None:
            raise TetherError("CURRENT is unset")
        cp = copy.deepcopy(self._objects[self._current.object_id])
        if not self.verify_freshness(cp):
            raise TetherError("CURRENT freshness verification failed")
        return cp

    def continuity(self, ancestor_id: str, descendant_id: str) -> bool:
        if ancestor_id == descendant_id:
            return True
        seen = set()
        cursor = descendant_id
        while cursor is not None and cursor not in seen:
            seen.add(cursor)
            cp = self._objects.get(cursor)
            if cp is None:
                return False
            parent = cp.get("parent_id")
            if parent == ancestor_id:
                return True
            cursor = parent
        return False

    def status(self) -> dict:
        if self._current is None:
            return {
                "mode": "EVENT_DRIVEN",
                "tick_required": False,
                "current": None,
            }
        return {
            "mode": "EVENT_DRIVEN",
            "tick_required": False,
            "current": self._current.as_dict(),
            "object_count": len(self._objects),
            "receipt_count": len(self._receipts),
        }
