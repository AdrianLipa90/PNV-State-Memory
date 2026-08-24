import copy
import json
import numpy as np
import pytest

from pnv_state_memory.hilbert import HilbertStateSpace
from pnv_state_memory.aux_tether import EventDrivenAUXTether
from pnv_state_memory.storage import FileBackend, ShmBackend, StorageError


def make_commits(n=3):
    H = HilbertStateSpace(36)
    tether = EventDrivenAUXTether()
    out = []
    parent = None
    for k in range(n):
        v = np.zeros(36, dtype=complex)
        v[k] = np.exp(1j * 0.1 * k)
        cp = H.checkpoint(
            H.state(v, label=f"s{k}"),
            parent_id=parent,
            relation="STORE_DESCEND" if k else "STORE_GENESIS",
            metadata={"k": k},
        )
        binding = tether.commit(cp)
        receipt = copy.deepcopy(tether._receipts[binding.receipt_hash])
        out.append((cp, receipt, binding.as_dict()))
        parent = cp["object_id"]
    return out


def test_file_backend_commit_and_recover(tmp_path):
    B = FileBackend(tmp_path / "store")
    cp, receipt, binding = make_commits(1)[0]
    B.commit(cp, receipt, binding)
    assert B.verify_current()
    recovered = B.recover()
    assert recovered["object"]["object_id"] == cp["object_id"]
    assert recovered["current"]["epoch"] == 0


def test_commit_order_leaves_current_safe_on_object_only_crash(tmp_path):
    B = FileBackend(tmp_path / "store")
    commits = make_commits(2)
    B.commit(*commits[0])
    cp1, receipt1, binding1 = commits[1]
    B.put_object(cp1)
    recovered = B.recover()
    assert recovered["current"]["object_id"] == commits[0][0]["object_id"]
    assert cp1["object_id"] in B.list_orphan_objects()


def test_commit_order_leaves_current_safe_on_receipt_crash(tmp_path):
    B = FileBackend(tmp_path / "store")
    commits = make_commits(2)
    B.commit(*commits[0])
    cp1, receipt1, binding1 = commits[1]
    B.put_object(cp1)
    B.put_receipt(receipt1)
    recovered = B.recover()
    assert recovered["current"]["object_id"] == commits[0][0]["object_id"]


def test_current_advance_makes_new_commit_visible(tmp_path):
    B = FileBackend(tmp_path / "store")
    commits = make_commits(2)
    B.commit(*commits[0])
    B.commit(*commits[1])
    r = B.recover()
    assert r["current"]["object_id"] == commits[1][0]["object_id"]
    assert r["current"]["epoch"] == 1


def test_tampered_current_fails_closed(tmp_path):
    B = FileBackend(tmp_path / "store")
    cp, receipt, binding = make_commits(1)[0]
    B.commit(cp, receipt, binding)
    cur = B.get_current()
    cur["state_hash"] = "00" * 32
    B._atomic_write(B.current_path, json.dumps(cur, sort_keys=True, separators=(",", ":")).encode())
    assert not B.verify_current()
    with pytest.raises(StorageError):
        B.recover()


def test_object_is_immutable(tmp_path):
    B = FileBackend(tmp_path / "store")
    cp, receipt, binding = make_commits(1)[0]
    B.put_object(cp)
    mutated = copy.deepcopy(cp)
    mutated["metadata"]["k"] = 999
    with pytest.raises(StorageError):
        B.put_object(mutated)


def test_shm_backend_is_under_dev_shm():
    B = ShmBackend("/dev/shm/ciel_noema/pnv_state_memory_test")
    assert B.is_live_surface
    cp, receipt, binding = make_commits(1)[0]
    B.commit(cp, receipt, binding)
    assert B.verify_current()


def test_default_shm_root_contract():
    B = ShmBackend()
    assert str(B.root).startswith("/dev/shm/ciel_noema/")
    assert B.is_live_surface
