from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np

from .hilbert import HilbertError, HilbertState, HilbertStateSpace


@dataclass(frozen=True)
class TransportStep:
    index: int
    axis_i: int
    axis_j: int
    theta: float
    phase: float


class HilbertTransport36:
    """Deterministic unitary transport schedule across the full 36D workspace."""

    def __init__(self, dim: int = 36):
        if dim != 36:
            raise HilbertError("HilbertTransport36 requires dim=36")
        self.space = HilbertStateSpace(36)

    def schedule(self, *, rounds: int = 2, theta: float = math.pi / 7.0, phase_increment: float = math.pi / 18.0) -> list[TransportStep]:
        if rounds <= 0:
            raise HilbertError("rounds must be positive")
        out: list[TransportStep] = []
        k = 0
        for r in range(rounds):
            for i in range(36):
                j = (i + 1 + r) % 36
                if i == j:
                    continue
                out.append(TransportStep(index=k, axis_i=i, axis_j=j, theta=float(theta), phase=float((k * phase_increment) % (4.0 * math.pi))))
                k += 1
        return out

    def operator_for_step(self, step: TransportStep) -> np.ndarray:
        return self.space.plane_rotation(step.axis_i, step.axis_j, theta=step.theta, phase=step.phase)

    def composite_operator(self, schedule: list[TransportStep]) -> np.ndarray:
        U = np.eye(36, dtype=np.complex128)
        for step in schedule:
            U = self.operator_for_step(step) @ U
        if not self.space.is_unitary(U):
            raise HilbertError("composite transport lost unitarity")
        return U

    def transport(self, state: HilbertState, schedule: list[TransportStep], *, label: str = "transported") -> HilbertState:
        U = self.composite_operator(schedule)
        return self.space.apply(U, state, require_unitary=True, label=label)

    def reverse(self, state: HilbertState, schedule: list[TransportStep], *, label: str = "restored") -> HilbertState:
        U = self.composite_operator(schedule)
        return self.space.apply(U.conj().T, state, require_unitary=True, label=label)

    @staticmethod
    def occupied_axes(state: HilbertState, threshold: float = 1e-12) -> int:
        return int(np.count_nonzero(np.abs(state.vector) > threshold))
