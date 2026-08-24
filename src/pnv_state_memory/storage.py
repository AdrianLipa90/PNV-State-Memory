from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import hashlib
import json
import os
import tempfile


class StorageError(RuntimeError):
    pass


def _canonical(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _blake(domain: bytes, payload: bytes) -> str:
    return hashlib.blake2b(domain + b"\x00" + payload, digest_size=32).hexdigest()


@dataclass(frozen=True)
class StoredCommit:
    object_id: str
    receipt_id: str
    current: dict


class FileBackend:
    """Content-addressed PNV persistence backend.

    Commit order:
        OBJECT -> RECEIPT -> CURRENT

    OBJECT and RECEIPT are immutable/content-addressed. CURRENT is the only
    mutable pointer and is replaced atomically with os.replace().
    """

    CURRENT_SCHEMA = "PNV-STORAGE-CURRENT/0.1"
    RECEIPT_SCHEMA = "PNV-STORAGE-RECEIPT/0.1"

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.objects = self.root / "objects"
        self.receipts = self.root / "receipts"
        self.meta = self.root / "meta"
        for p in (self.objects, self.receipts, self.meta):
            p.mkdir(parents=True, exist_ok=True)

    @property
    def current_path(self) -> Path:
        return self.meta / "CURRENT.json"

    def _atomic_write(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb", closefd=True) as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            try:
                dfd = os.open(str(path.parent), os.O_RDONLY)
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            except OSError:
                pass
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)

    @staticmethod
    def _read_json(path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise StorageError(f"failed to read {path}: {exc}") from exc

    def put_object(self, obj: dict) -> str:
        payload = _canonical(obj)
        object_id = obj.get("object_id")
        if not isinstance(object_id, str) or not object_id:
            object_id = _blake(b"PNV_STORAGE_OBJECT", payload)
        path = self.objects / f"{object_id}.json"
        if path.exists():
            existing = path.read_bytes()
            if existing != payload:
                raise StorageError("content-address collision / object mutation detected")
            return object_id
        self._atomic_write(path, payload)
        return object_id

    def get_object(self, object_id: str) -> dict:
        path = self.objects / f"{object_id}.json"
        if not path.exists():
            raise StorageError(f"object not found: {object_id}")
        return self._read_json(path)

    def put_receipt(self, receipt: dict) -> str:
        payload = _canonical(receipt)
        receipt_id = receipt.get("receipt_hash")
        if not isinstance(receipt_id, str) or not receipt_id:
            receipt_id = _blake(b"PNV_STORAGE_RECEIPT", payload)
        path = self.receipts / f"{receipt_id}.json"
        if path.exists():
            existing = path.read_bytes()
            if existing != payload:
                raise StorageError("receipt mutation detected")
            return receipt_id
        self._atomic_write(path, payload)
        return receipt_id

    def get_receipt(self, receipt_id: str) -> dict:
        path = self.receipts / f"{receipt_id}.json"
        if not path.exists():
            raise StorageError(f"receipt not found: {receipt_id}")
        return self._read_json(path)

    def set_current(self, binding: dict) -> None:
        required = {"object_id", "receipt_hash", "epoch", "state_hash", "lineage_hash"}
        if not required.issubset(binding):
            missing = sorted(required - set(binding))
            raise StorageError(f"CURRENT missing fields: {missing}")
        current = {"schema": self.CURRENT_SCHEMA, **binding}
        self._atomic_write(self.current_path, _canonical(current))

    def get_current(self) -> dict | None:
        if not self.current_path.exists():
            return None
        return self._read_json(self.current_path)

    def commit(self, obj: dict, receipt: dict, binding: dict) -> StoredCommit:
        object_id = self.put_object(obj)
        if object_id != binding.get("object_id"):
            raise StorageError("binding object_id does not match stored object")
        receipt_id = self.put_receipt(receipt)
        if receipt_id != binding.get("receipt_hash"):
            raise StorageError("binding receipt_hash does not match stored receipt")
        self.set_current(binding)
        return StoredCommit(object_id=object_id, receipt_id=receipt_id, current=self.get_current())

    def verify_current(self) -> bool:
        current = self.get_current()
        if current is None:
            return False
        try:
            obj = self.get_object(current["object_id"])
            receipt = self.get_receipt(current["receipt_hash"])
        except StorageError:
            return False
        if obj.get("object_id") != current["object_id"]:
            return False
        if receipt.get("receipt_hash") != current["receipt_hash"]:
            return False
        if receipt.get("object_id") != current["object_id"]:
            return False
        if receipt.get("state_hash") != current["state_hash"]:
            return False
        if receipt.get("lineage_hash") != current["lineage_hash"]:
            return False
        if receipt.get("epoch") != current["epoch"]:
            return False
        return True

    def recover(self) -> dict | None:
        current = self.get_current()
        if current is None:
            return None
        if not self.verify_current():
            raise StorageError("CURRENT points to incomplete or inconsistent commit")
        return {
            "current": current,
            "object": self.get_object(current["object_id"]),
            "receipt": self.get_receipt(current["receipt_hash"]),
        }

    def list_orphan_objects(self) -> list[str]:
        current = self.get_current()
        current_id = None if current is None else current.get("object_id")
        reachable = set()
        cursor = current_id
        while cursor and cursor not in reachable:
            reachable.add(cursor)
            try:
                obj = self.get_object(cursor)
            except StorageError:
                break
            cursor = obj.get("parent_id")
        all_ids = {p.stem for p in self.objects.glob("*.json")}
        return sorted(all_ids - reachable)


class ShmBackend(FileBackend):
    """Live PNV backend rooted on the NOEMA tmpfs surface."""

    DEFAULT_ROOT = Path("/dev/shm/ciel_noema/pnv_state_memory")

    def __init__(self, root: str | Path | None = None):
        path = self.DEFAULT_ROOT if root is None else Path(root)
        super().__init__(path)

    @property
    def is_live_surface(self) -> bool:
        try:
            return self.root.resolve().is_relative_to(Path("/dev/shm").resolve())
        except AttributeError:
            return str(self.root.resolve()).startswith(str(Path("/dev/shm").resolve()) + os.sep)
