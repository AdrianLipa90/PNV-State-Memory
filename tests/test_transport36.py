import numpy as np
import pytest

from pnv_state_memory.htri import HTRIKuramotoHilbert
from pnv_state_memory.transport36 import HilbertTransport36


def test_transport_spreads_htri_state_across_36d():
    q = HTRIKuramotoHilbert(dim=36)
    seed = q.embed(np.array([0.0, 0.8, -0.55]))
    T = HilbertTransport36()
    moved = T.transport(seed, T.schedule(rounds=2))
    assert T.occupied_axes(seed) == 3
    assert T.occupied_axes(moved) >= 30
    assert np.linalg.norm(moved.vector) == pytest.approx(1.0)


def test_transport_is_reversible_by_adjoint():
    q = HTRIKuramotoHilbert(dim=36)
    seed = q.embed(np.array([0.0, 0.8, -0.55]))
    T = HilbertTransport36()
    schedule = T.schedule(rounds=3)
    moved = T.transport(seed, schedule)
    restored = T.reverse(moved, schedule)
    assert T.space.fidelity(seed, restored) == pytest.approx(1.0, abs=1e-12)
    assert T.space.fubini_study_distance(seed, restored) == pytest.approx(0.0, abs=1e-7)


def test_composite_operator_is_unitary():
    T = HilbertTransport36()
    U = T.composite_operator(T.schedule(rounds=2))
    assert T.space.is_unitary(U)
