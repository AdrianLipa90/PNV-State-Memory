from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import hashlib
import json

from .storage import FileBackend, ShmBackend, StorageError


class LibraryBundleError(StorageError):
    pass


def _canonical(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _hash(domain: bytes, payload: bytes) -> str:
    return hashlib.blake2b(domain + b"\x00" + payload, digest_size=32).hexdigest()


@dataclass(frozen=True)
class LibraryBundle:
    manifest: dict
    current: dict
    object: dict
    receipt: dict

    def as_dict(self) -> dict:
        return {
            "manifest": self.manifest,
            "current": self.current,
            "object": self.object,
            "receipt": self.receipt,
        }


class LibraryBundleBackend:
    """Portable persistence image for external Library storage.

    This class deliberately does not call an external Library API. It produces
    and verifies a deterministic bundle that can be uploaded/downloaded by the
    surrounding host. Runtime execution remains on /dev/shm.
    """

    SCHEMA = "PNV-LIBRARY-BUNDLE/0.1"

    def export_from(self, backend: FileBackend) -> LibraryBundle:
        recovered = backend.recover()
        if recovered is None:
            raise LibraryBundleError("cannot export empty backend")

        current = recovered["current"]
        obj = recovered["object"]
        receipt = recovered["receipt"]

        payload = {
            "current": current,
            "object": obj,
            "receipt": receipt,
        }

        manifest_core = {
            "schema": self.SCHEMA,
            "object_id": current["object_id"],
            "receipt_hash": current["receipt_hash"],
            "epoch": current["epoch"],
            "state_hash": current["state_hash"],
            "lineage_hash": current["lineage_hash"],
            "payload_hash": _hash(b"PNV_LIBRARY_PAYLOAD", _canonical(payload)),
        }
        manifest_hash = _hash(
            b"PNV_LIBRARY_MANIFEST",
            _canonical(manifest_core),
        )
        manifest = {**manifest_core, "manifest_hash": manifest_hash}
        return LibraryBundle(
            manifest=manifest,
            current=current,
            object=obj,
            receipt=receipt,
        )

    def verify_bundle(self, bundle: LibraryBundle | dict) -> bool:
        if isinstance(bundle, dict):
            try:
                bundle = LibraryBundle(
                    manifest=bundle["manifest"],
                    current=bundle["current"],
                    object=bundle["object"],
                    receipt=bundle["receipt"],
                )
            except Exception:
                return False

        m = bundle.manifest
        required = {
            "schema", "object_id", "receipt_hash", "epoch",
            "state_hash", "lineage_hash", "payload_hash", "manifest_hash",
        }
        if not required.issubset(m):
            return False
        if m["schema"] != self.SCHEMA:
            return False

        payload = {
            "current": bundle.current,
            "object": bundle.object,
            "receipt": bundle.receipt,
        }
        payload_hash = _hash(b"PNV_LIBRARY_PAYLOAD", _canonical(payload))
        if payload_hash != m["payload_hash"]:
            return False

        manifest_core = {k: m[k] for k in (
            "schema", "object_id", "receipt_hash", "epoch",
            "state_hash", "lineage_hash", "payload_hash",
        )}
        expected_manifest_hash = _hash(
            b"PNV_LIBRARY_MANIFEST",
            _canonical(manifest_core),
        )
        if expected_manifest_hash != m["manifest_hash"]:
            return False

        c = bundle.current
        o = bundle.object
        r = bundle.receipt

        if c.get("object_id") != m["object_id"]:
            return False
        if c.get("receipt_hash") != m["receipt_hash"]:
            return False
        if c.get("epoch") != m["epoch"]:
            return False
        if c.get("state_hash") != m["state_hash"]:
            return False
        if c.get("lineage_hash") != m["lineage_hash"]:
            return False
        if o.get("object_id") != m["object_id"]:
            return False
        if r.get("receipt_hash") != m["receipt_hash"]:
            return False
        if r.get("object_id") != m["object_id"]:
            return False
        if r.get("epoch") != m["epoch"]:
            return False
        if r.get("state_hash") != m["state_hash"]:
            return False
        if r.get("lineage_hash") != m["lineage_hash"]:
            return False

        return True

    def write_bundle(self, bundle: LibraryBundle, path: str | Path) -> Path:
        if not self.verify_bundle(bundle):
            raise LibraryBundleError("refusing to write invalid Library bundle")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(_canonical(bundle.as_dict()))
        tmp.replace(path)
        return path

    def read_bundle(self, path: str | Path) -> LibraryBundle:
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise LibraryBundleError(f"failed to read Library bundle: {exc}") from exc
        bundle = LibraryBundle(
            manifest=data["manifest"],
            current=data["current"],
            object=data["object"],
            receipt=data["receipt"],
        )
        if not self.verify_bundle(bundle):
            raise LibraryBundleError("Library bundle verification failed")
        return bundle

    def hydrate_to_shm(
        self,
        bundle: LibraryBundle | dict,
        shm: ShmBackend,
        *,
        require_live_surface: bool = True,
    ) -> dict:
        if not self.verify_bundle(bundle):
            raise LibraryBundleError("refusing to hydrate invalid Library bundle")
        if isinstance(bundle, dict):
            bundle = LibraryBundle(
                manifest=bundle["manifest"],
                current=bundle["current"],
                object=bundle["object"],
                receipt=bundle["receipt"],
            )
        if require_live_surface and not shm.is_live_surface:
            raise LibraryBundleError("hydration target is not on /dev/shm")

        shm.commit(bundle.object, bundle.receipt, bundle.current)
        if not shm.verify_current():
            raise LibraryBundleError("hydrated SHM CURRENT verification failed")

        current = shm.get_current()
        if current["object_id"] != bundle.manifest["object_id"]:
            raise LibraryBundleError("hydrated SHM object differs from Library manifest")
        if current["epoch"] != bundle.manifest["epoch"]:
            raise LibraryBundleError("hydrated SHM epoch differs from Library manifest")

        return {
            "status": "PASS",
            "source": "LIBRARY_BUNDLE",
            "target": str(shm.root),
            "object_id": current["object_id"],
            "epoch": current["epoch"],
            "tick_required": False,
        }

    def writeback_from_shm(self, shm: ShmBackend) -> LibraryBundle:
        if not shm.is_live_surface:
            raise LibraryBundleError("writeback source is not on /dev/shm")
        return self.export_from(shm)
