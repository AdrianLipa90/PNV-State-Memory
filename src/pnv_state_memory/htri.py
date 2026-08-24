from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import math
import numpy as np

from .hilbert import HilbertError, HilbertState, HilbertStateSpace


@dataclass(frozen=True)
class HTRIFrame:
    step: int
    time: float
    theta: np.ndarray
    order_r: float
    order_psi: float
    state: HilbertState
    checkpoint: dict


class HTRIKuramotoHilbert:
    """Map endogenous Kuramoto oscillator dynamics into a finite Hilbert workspace.

    The oscillator amplitudes/phases are embedded into C^dim and normalized by
    HilbertState. This is a computational dynamics representation and does not,
    by itself, assert physical quantum coherence.
    """

    def __init__(self, *, dim: int = 36, frequencies_hz: Sequence[float] = (7.83, 7.91, 7.76), coupling_k: float = 3.4, dt: float = 0.002, amplitude_mode: str = "uniform"):
        if dt <= 0:
            raise HilbertError("dt must be positive")
        if len(frequencies_hz) < 2:
            raise HilbertError("at least two oscillators are required")
        if len(frequencies_hz) > dim:
            raise HilbertError("oscillator count cannot exceed Hilbert dimension")
        if amplitude_mode not in {"uniform", "order_weighted"}:
            raise HilbertError("unsupported amplitude_mode")
        self.space = HilbertStateSpace(dim)
        self.dim = dim
        self.frequencies_hz = np.asarray(frequencies_hz, dtype=float)
        self.omega = 2.0 * np.pi * self.frequencies_hz
        self.n = len(self.frequencies_hz)
        self.coupling_k = float(coupling_k)
        self.dt = float(dt)
        self.amplitude_mode = amplitude_mode

    @staticmethod
    def order_parameter(theta: np.ndarray) -> tuple[float, float]:
        z = np.mean(np.exp(1j * theta))
        return float(abs(z)), float(np.angle(z))

    def derivative(self, theta: np.ndarray) -> np.ndarray:
        theta = np.asarray(theta, dtype=float)
        if theta.shape != (self.n,):
            raise HilbertError(f"expected theta shape {(self.n,)}")
        coupling = np.array([np.mean(np.sin(theta - theta[i])) for i in range(self.n)], dtype=float)
        return self.omega + self.coupling_k * coupling

    def step(self, theta: np.ndarray) -> np.ndarray:
        return np.asarray(theta, dtype=float) + self.dt * self.derivative(theta)

    def embed(self, theta: np.ndarray, *, label: str = "") -> HilbertState:
        theta = np.asarray(theta, dtype=float)
        if theta.shape != (self.n,):
            raise HilbertError(f"expected theta shape {(self.n,)}")
        r, _ = self.order_parameter(theta)
        amps = np.ones(self.n, dtype=float) if self.amplitude_mode == "uniform" else np.full(self.n, max(r, 1e-12), dtype=float)
        v = np.zeros(self.dim, dtype=np.complex128)
        v[:self.n] = amps * np.exp(1j * theta)
        return self.space.state(v, label=label)

    def run(self, *, steps: int, initial_theta: Sequence[float] | None = None, checkpoint_stride: int = 1) -> list[HTRIFrame]:
        if steps <= 0:
            raise HilbertError("steps must be positive")
        if checkpoint_stride <= 0:
            raise HilbertError("checkpoint_stride must be positive")
        theta = np.linspace(0.0, math.pi / 2.0, self.n, dtype=float) if initial_theta is None else np.asarray(initial_theta, dtype=float)
        if theta.shape != (self.n,):
            raise HilbertError(f"expected initial_theta shape {(self.n,)}")
        frames: list[HTRIFrame] = []
        parent_id = None
        for step in range(steps + 1):
            if step % checkpoint_stride == 0:
                r, psi = self.order_parameter(theta)
                state = self.embed(theta, label=f"htri-{step}")
                checkpoint = self.space.checkpoint(state, parent_id=parent_id, relation="HTRI_KURAMOTO_EVOLVE" if step else "HTRI_INITIAL", geometry={"order_r": r, "order_psi": psi}, metadata={"source_class": "ENDOGENOUS_RUNTIME_DYNAMICS", "step": step, "time": step * self.dt, "coupling_k": self.coupling_k, "frequencies_hz": [float(x) for x in self.frequencies_hz]})
                frames.append(HTRIFrame(step=step, time=step * self.dt, theta=theta.copy(), order_r=r, order_psi=psi, state=state, checkpoint=checkpoint))
                parent_id = checkpoint["object_id"]
            if step < steps:
                theta = self.step(theta)
        return frames

    def geometric_summary(self, frames: Sequence[HTRIFrame]) -> dict:
        if len(frames) < 2:
            raise HilbertError("at least two frames are required")
        path = [f.state for f in frames]
        return {"fubini_study_path_length": self.space.path_length_fs(path), "pancharatnam_berry_phase": self.space.pancharatnam_berry_phase(path, close_loop=True), "r_initial": frames[0].order_r, "r_final": frames[-1].order_r, "r_mean": float(np.mean([f.order_r for f in frames]))}
