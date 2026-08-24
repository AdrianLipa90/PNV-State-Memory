from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import numpy as np

from .hilbert import HilbertError, HilbertState
from .htri import HTRIKuramotoHilbert
from .euler_bridge import EulerBridge


@dataclass(frozen=True)
class EulerHTRIRoundTrip:
    theta: np.ndarray
    source_state: HilbertState
    real_state_before: np.ndarray
    real_state_after: np.ndarray
    complex_state_after: HilbertState
    direct_complex_state: HilbertState
    equivalence_error_l2: float
    fidelity: float
    checkpoint: dict


class HTRIEulerPersistencePipeline:
    """HTRI -> C^36 -> R^72 -> real Euler transport -> C^36 -> PNV checkpoint.

    The same phase action is evaluated through two routes:
      complex: z -> exp(i*phi) z
      real:    [Re z, Im z] -> R(phi)[Re z, Im z] -> complexify

    The pipeline fails closed when the routes disagree beyond tolerance.
    """

    def __init__(
        self,
        *,
        frequencies_hz: Sequence[float] = (7.83, 7.91, 7.76),
        coupling_k: float = 3.4,
        dt: float = 0.002,
        atol: float = 1e-12,
    ):
        self.htri = HTRIKuramotoHilbert(
            dim=36,
            frequencies_hz=frequencies_hz,
            coupling_k=coupling_k,
            dt=dt,
        )
        self.euler = EulerBridge(dim=36, atol=atol)
        self.atol = float(atol)

    def one_step(
        self,
        theta: Sequence[float],
        *,
        phase_delta: float,
        parent_id: str | None = None,
        step_index: int = 0,
    ) -> EulerHTRIRoundTrip:
        theta = np.asarray(theta, dtype=float)
        if theta.shape != (self.htri.n,):
            raise HilbertError(f"expected theta shape {(self.htri.n,)}")

        source = self.htri.embed(theta, label=f"htri-source-{step_index}")
        real_before = self.euler.realify(source)
        real_after = self.euler.apply_real_phase(real_before, phase_delta)
        complex_after = self.euler.complexify(
            real_after, label=f"euler-real-route-{step_index}"
        )

        direct_vec = np.exp(1j * phase_delta) * source.vector
        direct_complex = self.euler.space.state(
            direct_vec, label=f"euler-complex-route-{step_index}"
        )

        err = float(np.linalg.norm(
            complex_after.vector - direct_complex.vector
        ))
        fidelity = self.euler.space.fidelity(complex_after, direct_complex)

        if err > self.atol:
            raise HilbertError(
                f"Euler real/complex routes diverged: {err} > {self.atol}"
            )

        checkpoint = self.euler.space.checkpoint(
            complex_after,
            parent_id=parent_id,
            relation="HTRI_EULER_REAL72_PERSIST",
            geometry={
                "complex_dimension": 36,
                "real_dimension": 72,
                "phase_delta": float(phase_delta),
                "route_equivalence_error_l2": err,
                "route_fidelity": fidelity,
            },
            metadata={
                "source_class": "ENDOGENOUS_RUNTIME_DYNAMICS",
                "step_index": int(step_index),
                "coupling_k": self.htri.coupling_k,
                "dt": self.htri.dt,
            },
        )

        return EulerHTRIRoundTrip(
            theta=theta.copy(),
            source_state=source,
            real_state_before=real_before,
            real_state_after=real_after,
            complex_state_after=complex_after,
            direct_complex_state=direct_complex,
            equivalence_error_l2=err,
            fidelity=fidelity,
            checkpoint=checkpoint,
        )

    def run(
        self,
        *,
        steps: int,
        initial_theta: Sequence[float],
        phase_schedule: Sequence[float] | None = None,
    ) -> list[EulerHTRIRoundTrip]:
        if steps <= 0:
            raise HilbertError("steps must be positive")

        theta = np.asarray(initial_theta, dtype=float)
        if theta.shape != (self.htri.n,):
            raise HilbertError(f"expected initial_theta shape {(self.htri.n,)}")

        if phase_schedule is None:
            phase_schedule = np.linspace(0.0, 4.0*np.pi, steps, endpoint=False)
        if len(phase_schedule) != steps:
            raise HilbertError("phase_schedule length must equal steps")

        out: list[EulerHTRIRoundTrip] = []
        parent_id = None

        for k, phase_delta in enumerate(phase_schedule):
            rt = self.one_step(
                theta,
                phase_delta=float(phase_delta),
                parent_id=parent_id,
                step_index=k,
            )
            out.append(rt)
            parent_id = rt.checkpoint["object_id"]
            theta = self.htri.step(theta)

        return out

    @staticmethod
    def verify_lineage(records: Sequence[EulerHTRIRoundTrip]) -> bool:
        if not records:
            return True
        if records[0].checkpoint["parent_id"] is not None:
            return False
        for a, b in zip(records, records[1:]):
            if b.checkpoint["parent_id"] != a.checkpoint["object_id"]:
                return False
        return True

    def summary(self, records: Sequence[EulerHTRIRoundTrip]) -> dict:
        if not records:
            raise HilbertError("records cannot be empty")
        errors = np.array([r.equivalence_error_l2 for r in records], dtype=float)
        fidelities = np.array([r.fidelity for r in records], dtype=float)
        order = np.array([
            self.htri.order_parameter(r.theta)[0] for r in records
        ], dtype=float)
        return {
            "records": len(records),
            "max_route_error_l2": float(errors.max()),
            "mean_route_error_l2": float(errors.mean()),
            "min_route_fidelity": float(fidelities.min()),
            "lineage_valid": bool(self.verify_lineage(records)),
            "r_initial": float(order[0]),
            "r_final": float(order[-1]),
            "r_mean": float(order.mean()),
        }
