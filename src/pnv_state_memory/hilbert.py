from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence
import hashlib
import json
import math
import numpy as np

ArrayLike = Sequence[complex] | np.ndarray


class HilbertError(ValueError):
    pass


@dataclass(frozen=True)
class HilbertState:
    vector: np.ndarray
    label: str = ""

    def __post_init__(self):
        v = np.asarray(self.vector, dtype=np.complex128)
        if v.ndim != 1 or v.size == 0:
            raise HilbertError("state vector must be a non-empty 1D complex vector")
        if not np.all(np.isfinite(v.real)) or not np.all(np.isfinite(v.imag)):
            raise HilbertError("state vector contains non-finite values")
        n = np.linalg.norm(v)
        if n <= 0:
            raise HilbertError("zero vector cannot represent a projective Hilbert state")
        v = v / n
        v.setflags(write=False)
        object.__setattr__(self, "vector", v)

    @property
    def dim(self) -> int:
        return int(self.vector.size)

    def amplitudes(self) -> np.ndarray:
        return np.abs(self.vector)

    def phases(self) -> np.ndarray:
        return np.angle(self.vector)

    def probabilities(self) -> np.ndarray:
        return np.abs(self.vector) ** 2

    def canonical_bytes(self) -> bytes:
        payload = {
            "schema": "PNV-HILBERT-STATE/0.1",
            "label": self.label,
            "dim": self.dim,
            "re": [float(x) for x in self.vector.real],
            "im": [float(x) for x in self.vector.imag],
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def state_id(self) -> str:
        return hashlib.blake2b(
            b"PNV_HILBERT_STATE\x00" + self.canonical_bytes(), digest_size=32
        ).hexdigest()


class HilbertStateSpace:
    """Finite-dimensional complex Hilbert workspace for PhaseNav state trajectories.

    This is a computational state-space implementation. It provides Hilbert-space
    algebra and projective geometry without making a physical quantum-state claim.
    """

    def __init__(self, dim: int = 36, atol: float = 1e-10):
        if not isinstance(dim, int) or dim <= 0:
            raise HilbertError("dim must be a positive integer")
        self.dim = dim
        self.atol = float(atol)

    def state(self, vector: ArrayLike, label: str = "") -> HilbertState:
        s = HilbertState(np.asarray(vector, dtype=np.complex128), label=label)
        if s.dim != self.dim:
            raise HilbertError(f"expected dimension {self.dim}, got {s.dim}")
        return s

    def basis(self, index: int, label: str = "") -> HilbertState:
        if not 0 <= index < self.dim:
            raise HilbertError("basis index out of range")
        v = np.zeros(self.dim, dtype=np.complex128)
        v[index] = 1.0
        return self.state(v, label or f"e{index}")

    @staticmethod
    def inner(a: HilbertState, b: HilbertState) -> complex:
        HilbertStateSpace._same_dim(a, b)
        return complex(np.vdot(a.vector, b.vector))

    @staticmethod
    def fidelity(a: HilbertState, b: HilbertState) -> float:
        return float(abs(HilbertStateSpace.inner(a, b)) ** 2)

    @staticmethod
    def fubini_study_distance(a: HilbertState, b: HilbertState) -> float:
        overlap = min(1.0, max(0.0, abs(HilbertStateSpace.inner(a, b))))
        return float(math.acos(overlap))

    def projector(self, s: HilbertState) -> np.ndarray:
        self._require_dim(s)
        return np.outer(s.vector, np.conjugate(s.vector))

    def project(self, state: HilbertState, onto: HilbertState) -> np.ndarray:
        self._require_dim(state)
        self._require_dim(onto)
        return self.inner(onto, state) * onto.vector

    def is_unitary(self, operator: np.ndarray) -> bool:
        u = np.asarray(operator, dtype=np.complex128)
        if u.shape != (self.dim, self.dim):
            return False
        eye = np.eye(self.dim, dtype=np.complex128)
        return bool(np.allclose(u.conj().T @ u, eye, atol=self.atol, rtol=0.0))

    def apply(self, operator: np.ndarray, state: HilbertState, *,
              require_unitary: bool = True, label: str = "") -> HilbertState:
        self._require_dim(state)
        u = np.asarray(operator, dtype=np.complex128)
        if u.shape != (self.dim, self.dim):
            raise HilbertError(f"operator must have shape {(self.dim, self.dim)}")
        if require_unitary and not self.is_unitary(u):
            raise HilbertError("operator is not unitary")
        return self.state(u @ state.vector, label=label)

    def phase_gate(self, phases: Sequence[float]) -> np.ndarray:
        p = np.asarray(phases, dtype=float)
        if p.shape != (self.dim,):
            raise HilbertError(f"expected {self.dim} phase values")
        return np.diag(np.exp(1j * p)).astype(np.complex128)

    def plane_rotation(self, i: int, j: int, theta: float, phase: float = 0.0) -> np.ndarray:
        if i == j or not (0 <= i < self.dim and 0 <= j < self.dim):
            raise HilbertError("invalid rotation plane")
        u = np.eye(self.dim, dtype=np.complex128)
        c, s = math.cos(theta), math.sin(theta)
        e = np.exp(1j * phase)
        u[i, i] = c
        u[j, j] = c
        u[i, j] = -np.conjugate(e) * s
        u[j, i] = e * s
        return u

    def run(self, initial: HilbertState, operators: Iterable[np.ndarray],
            labels: Sequence[str] | None = None) -> list[HilbertState]:
        self._require_dim(initial)
        ops = list(operators)
        if labels is not None and len(labels) != len(ops):
            raise HilbertError("labels length must match operators")
        path = [initial]
        current = initial
        for k, op in enumerate(ops):
            label = labels[k] if labels is not None else f"step-{k+1}"
            current = self.apply(op, current, require_unitary=True, label=label)
            path.append(current)
        return path

    @staticmethod
    def pancharatnam_berry_phase(path: Sequence[HilbertState], *,
                                 close_loop: bool = True,
                                 eps: float = 1e-15) -> float:
        """Gauge-invariant discrete geometric phase from overlaps."""
        if len(path) < 2:
            raise HilbertError("path must contain at least two states")
        for a, b in zip(path, path[1:]):
            HilbertStateSpace._same_dim(a, b)
        seq = list(path)
        if close_loop:
            seq = seq + [seq[0]]
        product = 1.0 + 0.0j
        for a, b in zip(seq, seq[1:]):
            z = HilbertStateSpace.inner(a, b)
            if abs(z) <= eps:
                raise HilbertError("geometric phase undefined across orthogonal neighbors")
            product *= z / abs(z)
        return float(np.angle(product))

    @staticmethod
    def path_length_fs(path: Sequence[HilbertState]) -> float:
        if len(path) < 2:
            return 0.0
        return float(sum(
            HilbertStateSpace.fubini_study_distance(a, b)
            for a, b in zip(path, path[1:])
        ))

    def checkpoint(self, state: HilbertState, *,
                   parent_id: str | None = None,
                   relation: str = "IDENTITY",
                   geometry: dict | None = None,
                   metadata: dict | None = None) -> dict:
        self._require_dim(state)
        core = {
            "schema": "PNV-HILBERT-CHECKPOINT/0.1",
            "state_id": state.state_id(),
            "dimension": self.dim,
            "state": {
                "re": [float(x) for x in state.vector.real],
                "im": [float(x) for x in state.vector.imag],
            },
            "relation": relation,
            "parent_id": parent_id,
            "phase": [float(x) for x in state.phases()],
            "geometry": geometry or {},
            "metadata": metadata or {},
        }
        encoded = json.dumps(core, sort_keys=True, separators=(",", ":")).encode()
        object_id = hashlib.blake2b(
            b"PNV_HILBERT_CHECKPOINT\x00" + encoded, digest_size=32
        ).hexdigest()
        integrity = hashlib.blake2b(
            b"PNV_HILBERT_INTEGRITY\x00" + bytes.fromhex(object_id) + encoded,
            digest_size=32,
        ).hexdigest()
        return {**core, "object_id": object_id, "integrity_hash": integrity}

    @staticmethod
    def _same_dim(a: HilbertState, b: HilbertState) -> None:
        if a.dim != b.dim:
            raise HilbertError("state dimensions differ")

    def _require_dim(self, s: HilbertState) -> None:
        if s.dim != self.dim:
            raise HilbertError(f"expected dimension {self.dim}, got {s.dim}")
