from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import copy
import json
import numpy as np

from .hilbert import HilbertError, HilbertStateSpace
from .htri import HTRIKuramotoHilbert
from .euler_bridge import EulerBridge
from .aux_tether import EventDrivenAUXTether
from .cruzer_backend import CruzerBackend, CruzerBackendError


@dataclass(frozen=True)
class QCRUZERPhaseState:
    epoch: int
    object_id: str
    theta: tuple[float, ...]
    order_parameter_r: float
    order_parameter_phase: float
    complex_state: tuple[tuple[float, float], ...]
    real72: tuple[float, ...]
    parent_id: str | None


class QCRUZERPhaseStore:
    """Native PNV/QHTRI phase-state persistence on the canonical QCRUZER surface.

    Runtime path:
        HTRI theta
          -> C^36 Hilbert embedding
          -> R^72 Euler realification
          -> immutable PNV checkpoint
          -> AUX event-driven lineage
          -> CruzerBackend commit
          -> CURRENT

    The stored "superposition" is the computational complex-amplitude
    representation. The code may suggest physical quantum coherence of NAND,
    yet does not state it as an established result.
    """

    SCHEMA = "QCRUZER-PHASE-STATE/0.1"

    def __init__(
        self,
        backend: CruzerBackend | None = None,
        *,
        frequencies_hz: Sequence[float] = (7.83, 7.91, 7.76),
        coupling_k: float = 3.4,
        dt: float = 0.002,
    ):
        self.backend = backend if backend is not None else CruzerBackend()
        if not self.backend.is_qcruzer_surface:
            raise CruzerBackendError("QCRUZER phase store requires a valid live surface")

        self.htri = HTRIKuramotoHilbert(
            dim=36,
            frequencies_hz=frequencies_hz,
            coupling_k=coupling_k,
            dt=dt,
        )
        self.euler = EulerBridge(dim=36)
        self.space = HilbertStateSpace(dim=36)
        self.tether = EventDrivenAUXTether()
        self.theta: np.ndarray | None = None

    def _complex_pairs(self, vector: np.ndarray) -> list[list[float]]:
        return [[float(z.real), float(z.imag)] for z in vector]

    def _phase_payload(self, theta: np.ndarray, state, real72: np.ndarray) -> dict:
        r, phi = self.htri.order_parameter(theta)
        return {
            "schema": self.SCHEMA,
            "theta": [float(x) for x in theta],
            "order_parameter": {"r": float(r), "phase": float(phi)},
            "complex_state_c36": self._complex_pairs(state.vector),
            "real_state_r72": [float(x) for x in real72],
            "euler_bridge": {
                "complex_dimension": 36,
                "real_dimension": 72,
                "identity": "exp(i*theta)=cos(theta)+i*sin(theta)",
            },
            "source_class": "ENDOGENOUS_RUNTIME_DYNAMICS",
            "evidence_class": "COMPUTATIONAL",
        }

    def _make_checkpoint(self, theta: np.ndarray, parent_id: str | None, generation: int):
        state = self.htri.embed(theta, label=f"qcruzer-{generation}")
        real72 = self.euler.realify(state)
        payload = self._phase_payload(theta, state, real72)
        cp = self.space.checkpoint(
            state,
            parent_id=parent_id,
            relation="QCRUZER_PHASE_DESCEND" if parent_id else "QCRUZER_PHASE_GENESIS",
            geometry={
                "complex_dimension": 36,
                "real_dimension": 72,
                "real72": payload["real_state_r72"],
                "order_parameter": payload["order_parameter"],
            },
            metadata={
                "schema": self.SCHEMA,
                "generation": int(generation),
                "theta": payload["theta"],
                "source_class": "ENDOGENOUS_RUNTIME_DYNAMICS",
                "evidence_class": "COMPUTATIONAL",
                "runtime_surface": str(self.backend.root),
            },
        )
        return cp, payload

    def _bootstrap_tether_from_backend(self) -> None:
        recovered = self.backend.recover()
        if recovered is None:
            return
        c = recovered["current"]
        from .aux_tether import AUXBinding
        self.tether._current = AUXBinding(
            object_id=c["object_id"],
            state_hash=c["state_hash"],
            lineage_hash=c["lineage_hash"],
            epoch=c["epoch"],
            receipt_hash=c["receipt_hash"],
        )
        self.tether._objects[c["object_id"]] = recovered["object"]
        self.tether._receipts[c["receipt_hash"]] = recovered["receipt"]

    def initialize(self, initial_theta: Sequence[float]) -> QCRUZERPhaseState:
        if self.backend.get_current() is not None:
            raise CruzerBackendError("QCRUZER CURRENT already exists; use restore()")
        theta = np.asarray(initial_theta, dtype=float)
        if theta.shape != (self.htri.n,):
            raise HilbertError(f"expected theta shape {(self.htri.n,)}")
        cp, _ = self._make_checkpoint(theta, None, 0)
        binding = self.tether.commit(cp)
        receipt = copy.deepcopy(self.tether._receipts[binding.receipt_hash])
        self.backend.commit(cp, receipt, binding.as_dict())
        self.theta = theta.copy()
        return self.current_state()

    def restore(self) -> QCRUZERPhaseState:
        recovered = self.backend.recover()
        if recovered is None:
            raise CruzerBackendError("QCRUZER store is empty")
        cp = recovered["object"]
        theta = np.asarray(cp.get("metadata", {}).get("theta"), dtype=float)
        if theta.shape != (self.htri.n,):
            raise CruzerBackendError("stored theta is invalid")
        real72 = np.asarray(cp.get("geometry", {}).get("real72"), dtype=float)
        if real72.shape != (72,):
            raise CruzerBackendError("stored R^72 state is invalid")
        restored = self.euler.complexify(real72, label="qcruzer-restore")
        state_payload = cp.get("state") or {}
        re = np.asarray(state_payload.get("re"), dtype=float)
        im = np.asarray(state_payload.get("im"), dtype=float)
        if re.shape != (36,) or im.shape != (36,):
            raise CruzerBackendError("stored C^36 state is invalid")
        checkpoint_state = self.space.state(re + 1j * im, label="qcruzer-checkpoint")
        if self.space.fidelity(restored, checkpoint_state) < 1.0 - 1e-12:
            raise CruzerBackendError("C^36 <-> R^72 restore fidelity failed")
        self._bootstrap_tether_from_backend()
        self.theta = theta.copy()
        return self.current_state()

    def step(self, *, phase_delta: float = 0.0) -> QCRUZERPhaseState:
        if self.theta is None:
            self.restore()
        current = self.backend.get_current()
        if current is None:
            raise CruzerBackendError("CURRENT missing")
        theta_next = self.htri.step(self.theta)
        cp, _ = self._make_checkpoint(theta_next, current["object_id"], current["epoch"] + 1)
        if phase_delta != 0.0:
            state = self.htri.embed(theta_next, label=f"qcruzer-phase-{current['epoch']+1}")
            frame = self.euler.rotate(state, float(phase_delta))
            real72 = self.euler.realify(frame.complex_state)
            r, phi = self.htri.order_parameter(theta_next)
            cp = self.space.checkpoint(
                frame.complex_state,
                parent_id=current["object_id"],
                relation="QCRUZER_PHASE_DESCEND",
                geometry={
                    "complex_dimension": 36,
                    "real_dimension": 72,
                    "real72": [float(x) for x in real72],
                    "order_parameter": {"r": float(r), "phase": float(phi)},
                    "global_phase_delta": float(phase_delta),
                },
                metadata={
                    "schema": self.SCHEMA,
                    "generation": current["epoch"] + 1,
                    "theta": [float(x) for x in theta_next],
                    "source_class": "ENDOGENOUS_RUNTIME_DYNAMICS",
                    "evidence_class": "COMPUTATIONAL",
                    "runtime_surface": str(self.backend.root),
                },
            )
        binding = self.tether.commit(cp)
        receipt = copy.deepcopy(self.tether._receipts[binding.receipt_hash])
        self.backend.commit(cp, receipt, binding.as_dict())
        self.theta = theta_next.copy()
        return self.current_state()

    def evolve(self, steps: int, *, phase_increment: float = 0.0) -> list[QCRUZERPhaseState]:
        if steps < 0:
            raise ValueError("steps must be >= 0")
        out = []
        for k in range(steps):
            out.append(self.step(phase_delta=phase_increment * (k + 1)))
        return out

    def current_state(self) -> QCRUZERPhaseState:
        recovered = self.backend.recover()
        if recovered is None:
            raise CruzerBackendError("QCRUZER store is empty")
        cp = recovered["object"]
        current = recovered["current"]
        theta = tuple(float(x) for x in cp["metadata"]["theta"])
        op = cp["geometry"]["order_parameter"]
        real72 = tuple(float(x) for x in cp["geometry"]["real72"])
        raw_state = cp["state"]
        pairs = [(float(r), float(i)) for r, i in zip(raw_state["re"], raw_state["im"])]
        return QCRUZERPhaseState(
            epoch=int(current["epoch"]),
            object_id=current["object_id"],
            theta=theta,
            order_parameter_r=float(op["r"]),
            order_parameter_phase=float(op["phase"]),
            complex_state=tuple(pairs),
            real72=real72,
            parent_id=cp.get("parent_id"),
        )
