import math
import numpy as np
import pytest

from pnv_state_memory.hilbert import HilbertError, HilbertStateSpace


def test_36d_basis_and_normalization():
    H = HilbertStateSpace(36)
    s = H.basis(7)
    assert s.dim == 36
    assert np.isclose(np.linalg.norm(s.vector), 1.0)
    assert np.isclose(s.probabilities().sum(), 1.0)


def test_global_phase_is_same_projective_point():
    H = HilbertStateSpace(4)
    a = H.state([1, 1j, 0, 0])
    b = H.state(np.exp(1j * 1.234) * a.vector)
    assert H.fidelity(a, b) == pytest.approx(1.0, abs=1e-12)
    assert H.fubini_study_distance(a, b) == pytest.approx(0.0, abs=1e-7)


def test_orthogonal_fubini_study_distance():
    H = HilbertStateSpace(2)
    a, b = H.basis(0), H.basis(1)
    assert H.fubini_study_distance(a, b) == pytest.approx(math.pi / 2)


def test_plane_rotation_unitary_and_norm_preserved():
    H = HilbertStateSpace(36)
    s = H.basis(0)
    U = H.plane_rotation(0, 1, theta=0.37, phase=0.22)
    assert H.is_unitary(U)
    t = H.apply(U, s)
    assert np.linalg.norm(t.vector) == pytest.approx(1.0)


def test_phase_gate_unitary():
    H = HilbertStateSpace(36)
    U = H.phase_gate(np.linspace(0, 4*np.pi, 36))
    assert H.is_unitary(U)


def test_nonunitary_fails_closed():
    H = HilbertStateSpace(2)
    bad = np.array([[1, 0], [0, 2]], dtype=complex)
    with pytest.raises(HilbertError):
        H.apply(bad, H.basis(0))


def test_run_path_and_checkpoint_lineage():
    H = HilbertStateSpace(4)
    p = H.run(
        H.basis(0, "start"),
        [
            H.plane_rotation(0, 1, 0.2),
            H.phase_gate([0.0, 0.2, 0.4, 0.6]),
        ],
        labels=["rotate", "phase"],
    )
    assert len(p) == 3
    c0 = H.checkpoint(p[0], relation="START")
    c1 = H.checkpoint(p[1], parent_id=c0["object_id"], relation="TRANSFORM")
    assert c1["parent_id"] == c0["object_id"]
    assert c1["object_id"] != c0["object_id"]


def test_closed_path_pancharatnam_phase_is_finite():
    H = HilbertStateSpace(2)
    s0 = H.state([1, 0])
    s1 = H.state([1, 1])
    s2 = H.state([1, 1j])
    gamma = H.pancharatnam_berry_phase([s0, s1, s2], close_loop=True)
    assert np.isfinite(gamma)
    assert -np.pi <= gamma <= np.pi


def test_path_length_positive():
    H = HilbertStateSpace(2)
    p = [H.basis(0), H.state([1, 1]), H.basis(1)]
    assert H.path_length_fs(p) > 0
