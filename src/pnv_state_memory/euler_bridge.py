from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np

from .hilbert import HilbertError, HilbertState, HilbertStateSpace


@dataclass(frozen=True)
class EulerBridgeFrame:
    theta: float
    complex_state: HilbertState
    real_state: np.ndarray
    norm_complex: float
    norm_real: float


class EulerBridge:
    """Exact computational bridge C^n <-> R^(2n).

    For z = x + i y, realify(z) = [x, y].
    Multiplication by exp(i theta) becomes a real block rotation:
        [x']   [ cosθ I  -sinθ I ][x]
        [y'] = [ sinθ I   cosθ I ][y]

    This is an algebraic representation identity; it does not make a physical
    quantum-state claim by itself.
    """

    def __init__(self, dim: int = 36, atol: float = 1e-12):
        if not isinstance(dim, int) or dim <= 0:
            raise HilbertError("dim must be a positive integer")
        self.dim = dim
        self.real_dim = 2 * dim
        self.atol = float(atol)
        self.space = HilbertStateSpace(dim=dim, atol=max(atol, 1e-10))

    def realify(self, state: HilbertState | np.ndarray) -> np.ndarray:
        if isinstance(state, HilbertState):
            z = state.vector
        else:
            z = np.asarray(state, dtype=np.complex128)
            if z.shape != (self.dim,):
                raise HilbertError(f"expected complex vector shape {(self.dim,)}")
        r = np.concatenate([z.real, z.imag]).astype(np.float64)
        if r.shape != (self.real_dim,):
            raise HilbertError("realification dimension mismatch")
        return r

    def complexify(self, real_state: np.ndarray, *, label: str = "") -> HilbertState:
        r = np.asarray(real_state, dtype=float)
        if r.shape != (self.real_dim,):
            raise HilbertError(f"expected real vector shape {(self.real_dim,)}")
        if not np.all(np.isfinite(r)):
            raise HilbertError("real state contains non-finite values")
        z = r[:self.dim] + 1j * r[self.dim:]
        return self.space.state(z, label=label)

    def complex_structure(self) -> np.ndarray:
        """J on R^(2n): J(x,y)=(-y,x), so J^2=-I."""
        I = np.eye(self.dim)
        Z = np.zeros((self.dim, self.dim))
        return np.block([[Z, -I], [I, Z]])

    def phase_rotation_real(self, theta: float) -> np.ndarray:
        """Real representation of multiplication by exp(i theta)."""
        c, s = math.cos(theta), math.sin(theta)
        I = np.eye(self.dim)
        return np.block([[c*I, -s*I], [s*I, c*I]])

    def phase_rotation_complex(self, theta: float) -> np.ndarray:
        return np.exp(1j * theta) * np.eye(self.dim, dtype=np.complex128)

    def apply_real_phase(self, real_state: np.ndarray, theta: float) -> np.ndarray:
        r = np.asarray(real_state, dtype=float)
        if r.shape != (self.real_dim,):
            raise HilbertError(f"expected real vector shape {(self.real_dim,)}")
        return self.phase_rotation_real(theta) @ r

    def verify_euler_equivalence(self, state: HilbertState, theta: float) -> dict:
        self.space._require_dim(state)

        z_complex = np.exp(1j * theta) * state.vector

        r0 = self.realify(state)
        r1 = self.apply_real_phase(r0, theta)
        z_real = r1[:self.dim] + 1j * r1[self.dim:]

        err = float(np.linalg.norm(z_complex - z_real))
        n_complex = float(np.linalg.norm(z_complex))
        n_real = float(np.linalg.norm(r1))

        return {
            "theta": float(theta),
            "equivalence_error_l2": err,
            "norm_complex": n_complex,
            "norm_real": n_real,
            "pass": bool(err <= self.atol and abs(n_complex - n_real) <= self.atol),
        }

    def rotate(self, state: HilbertState, theta: float, *, label: str = "") -> EulerBridgeFrame:
        self.space._require_dim(state)
        real0 = self.realify(state)
        real1 = self.apply_real_phase(real0, theta)
        complex1 = self.complexify(real1, label=label or f"euler-{theta:.6f}")
        return EulerBridgeFrame(
            theta=float(theta),
            complex_state=complex1,
            real_state=real1,
            norm_complex=float(np.linalg.norm(complex1.vector)),
            norm_real=float(np.linalg.norm(real1)),
        )

    def checkpoint(
        self,
        frame: EulerBridgeFrame,
        *,
        parent_id: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        return self.space.checkpoint(
            frame.complex_state,
            parent_id=parent_id,
            relation="EULER_REAL_IMAG_BRIDGE",
            geometry={
                "real_dimension": self.real_dim,
                "complex_dimension": self.dim,
                "theta": frame.theta,
                "euler_identity": "exp(i*theta)=cos(theta)+i*sin(theta)",
                "norm_complex": frame.norm_complex,
                "norm_real": frame.norm_real,
            },
            metadata={"bridge": "C^n<->R^(2n)", **(metadata or {})},
        )
