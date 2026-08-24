import copy
import numpy as np
import pytest

from pnv_state_memory.hilbert import HilbertStateSpace
from pnv_state_memory.aux_tether import EventDrivenAUXTether
from pnv_state_memory.storage import FileBackend, ShmBackend
from pnv_state_memory.library_backend import LibraryBundleBackend, LibraryBundleError


def make_persistent_backend(tmp_path, n=4):
    H = HilbertStateSpace(36)
    tether = EventDrivenAUXTether()
    B = FileBackend(tmp_path / "persistent")
    parent = None

    for k in range(n):
        v = np.zeros(36, dtype=complex)
        v[k] = np.exp(1j * 0.17 * k)
        cp = H.checkpoint(
            H.state(v, label=f"lib-{k}"),
            parent_id=parent,
            relation="LIB_DESCEND" if k else "LIB_GENESIS",
            metadata={"k": k},
        )
        binding = tether.commit(cp)
        receipt = copy.deepcopy(tether._receipts[binding.receipt_hash])
        B.commit(cp, receipt, binding.as_dict())
        parent = cp["object_id"]

    return B


def test_export_bundle_is_self_verifying(tmp_path):
    B = make_persistent_backend(tmp_path, n=3)
    L = LibraryBundleBackend()
    bundle = L.export_from(B)
    assert L.verify_bundle(bundle)
    assert bundle.manifest["epoch"] == 2


def test_bundle_file_roundtrip(tmp_path):
    B = make_persistent_backend(tmp_path, n=2)
    L = LibraryBundleBackend()
    bundle = L.export_from(B)
    path = L.write_bundle(bundle, tmp_path / "bundle.json")
    loaded = L.read_bundle(path)
    assert loaded.manifest["manifest_hash"] == bundle.manifest["manifest_hash"]
    assert L.verify_bundle(loaded)


def test_tampered_bundle_rejected(tmp_path):
    B = make_persistent_backend(tmp_path, n=1)
    L = LibraryBundleBackend()
    bundle = L.export_from(B).as_dict()
    bundle["object"]["metadata"]["k"] = 999
    assert not L.verify_bundle(bundle)


def test_hydrate_library_to_live_shm(tmp_path):
    B = make_persistent_backend(tmp_path, n=4)
    L = LibraryBundleBackend()
    bundle = L.export_from(B)
    shm = ShmBackend("/dev/shm/ciel_noema/pnv_library_hydrate_test")
    result = L.hydrate_to_shm(bundle, shm)
    assert result["status"] == "PASS"
    assert result["tick_required"] is False
    assert shm.verify_current()
    assert shm.get_current()["object_id"] == bundle.manifest["object_id"]


def test_non_shm_hydration_rejected(tmp_path):
    B = make_persistent_backend(tmp_path, n=1)
    L = LibraryBundleBackend()
    bundle = L.export_from(B)
    fake_shm = ShmBackend(tmp_path / "not_shm")
    with pytest.raises(LibraryBundleError):
        L.hydrate_to_shm(bundle, fake_shm, require_live_surface=True)


def test_writeback_from_shm(tmp_path):
    B = make_persistent_backend(tmp_path, n=2)
    L = LibraryBundleBackend()
    bundle = L.export_from(B)
    shm = ShmBackend("/dev/shm/ciel_noema/pnv_library_writeback_test")
    L.hydrate_to_shm(bundle, shm)
    returned = L.writeback_from_shm(shm)
    assert returned.manifest["object_id"] == bundle.manifest["object_id"]
    assert returned.manifest["epoch"] == bundle.manifest["epoch"]
