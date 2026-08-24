import copy
import numpy as np
import pytest

from pnv_state_memory.hilbert import HilbertStateSpace
from pnv_state_memory.aux_tether import EventDrivenAUXTether, TetherError


def make_chain(n=4):
    H = HilbertStateSpace(36)
    cps = []
    parent = None
    for k in range(n):
        v = np.zeros(36, dtype=complex)
        v[k % 36] = 1.0
        s = H.state(v, label=f"s{k}")
        cp = H.checkpoint(
            s,
            parent_id=parent,
            relation="TEST_DESCEND" if k else "TEST_GENESIS",
            metadata={"k": k},
        )
        cps.append(cp)
        parent = cp["object_id"]
    return cps


def test_genesis_commit_sets_current_without_tick():
    t = EventDrivenAUXTether()
    cp = make_chain(1)[0]
    b = t.commit(cp)
    assert b.epoch == 0
    assert t.status()["tick_required"] is False
    assert t.verify_freshness(cp)


def test_descendant_commit_advances_epoch():
    t = EventDrivenAUXTether()
    chain = make_chain(3)
    b0 = t.commit(chain[0])
    b1 = t.commit(chain[1])
    b2 = t.commit(chain[2])
    assert [b0.epoch, b1.epoch, b2.epoch] == [0,1,2]
    assert t.current.object_id == chain[2]["object_id"]


def test_non_descendant_rejected_fail_closed():
    t = EventDrivenAUXTether()
    chain = make_chain(2)
    t.commit(chain[0])
    bad = copy.deepcopy(chain[1])
    bad["parent_id"] = "deadbeef"
    with pytest.raises(TetherError):
        t.commit(bad)


def test_tamper_breaks_freshness():
    t = EventDrivenAUXTether()
    cp = make_chain(1)[0]
    t.commit(cp)
    tampered = copy.deepcopy(cp)
    tampered["metadata"]["k"] = 999
    assert not t.verify_freshness(tampered)


def test_restore_current_roundtrip():
    t = EventDrivenAUXTether()
    chain = make_chain(3)
    for cp in chain:
        t.commit(cp)
    restored = t.restore_current()
    assert restored["object_id"] == chain[-1]["object_id"]
    assert t.verify_freshness(restored)


def test_continuity_transitive():
    t = EventDrivenAUXTether()
    chain = make_chain(5)
    for cp in chain:
        t.commit(cp)
    assert t.continuity(chain[0]["object_id"], chain[-1]["object_id"])
    assert t.continuity(chain[2]["object_id"], chain[4]["object_id"])
    assert not t.continuity(chain[4]["object_id"], chain[0]["object_id"])


def test_genesis_with_parent_rejected():
    t = EventDrivenAUXTether()
    cp = make_chain(2)[1]
    with pytest.raises(TetherError):
        t.commit(cp)
