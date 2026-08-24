import math
import numpy as np
import pytest

from pnv_state_memory.euler_bridge import EulerBridge
from pnv_state_memory.hilbert import HilbertStateSpace


def test_realify_complexify_roundtrip_36d():
    H = HilbertStateSpace(36)
    B = EulerBridge(36)
    v = np.arange(1,37) + 1j*np.arange(36,0,-1)
    s = H.state(v)
    restored = B.complexify(B.realify(s))
    assert H.fidelity(s, restored) == pytest.approx(1.0, abs=1e-12)
    assert H.fubini_study_distance(s, restored) == pytest.approx(0.0, abs=1e-7)


def test_complex_structure_squares_to_minus_identity():
    B = EulerBridge(36)
    J = B.complex_structure()
    I = np.eye(72)
    assert np.allclose(J @ J, -I, atol=1e-12, rtol=0.0)


def test_phase_rotation_real_is_orthogonal():
    B = EulerBridge(36)
    R = B.phase_rotation_real(0.731)
    I = np.eye(72)
    assert np.allclose(R.T @ R, I, atol=1e-12, rtol=0.0)


@pytest.mark.parametrize("theta", [0.0, math.pi/7, math.pi/2, math.pi, 2*math.pi, 4*math.pi])
def test_euler_real_complex_equivalence(theta):
    H = HilbertStateSpace(36)
    B = EulerBridge(36)
    rng = np.random.default_rng(20260824)
    s = H.state(rng.normal(size=36) + 1j*rng.normal(size=36))
    result = B.verify_euler_equivalence(s, theta)
    assert result["pass"]
    assert result["equivalence_error_l2"] < 1e-12


def test_norm_preserved_across_real_imag_bridge():
    H = HilbertStateSpace(36)
    B = EulerBridge(36)
    s = H.state(np.exp(1j*np.linspace(0, 4*np.pi, 36)))
    frame = B.rotate(s, 1.2345)
    assert frame.norm_complex == pytest.approx(1.0, abs=1e-12)
    assert frame.norm_real == pytest.approx(1.0, abs=1e-12)


def test_checkpoint_contains_euler_geometry():
    H = HilbertStateSpace(36)
    B = EulerBridge(36)
    s = H.basis(0)
    frame = B.rotate(s, math.pi/3)
    cp = B.checkpoint(frame, metadata={"source_class":"ENDOGENOUS_RUNTIME_DYNAMICS"})
    assert cp["relation"] == "EULER_REAL_IMAG_BRIDGE"
    assert cp["geometry"]["complex_dimension"] == 36
    assert cp["geometry"]["real_dimension"] == 72
    assert cp["metadata"]["source_class"] == "ENDOGENOUS_RUNTIME_DYNAMICS"
