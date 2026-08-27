from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Any, Mapping

import numpy as np

from .hilbert import HilbertStateSpace


class PAUXExactError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


@dataclass(frozen=True)
class PAUXExactBinding:
    state_label: str
    object_id: str
    integrity_hash: str
    state_id: str
    parent_id: str | None
    relation: str
    geometry: Mapping[str, Any]
    metadata: Mapping[str, Any]
    binding: Mapping[str, Any]
    receipt: Mapping[str, Any]
    aux_sha256: str
    dim: int = 36
    dtype: str = "float64-le"
    profile: str = "PAUX-EXACT"

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "schema": "PNV-STATE-MEMORY-PAUX-EXACT-BINDING/0.1",
            "profile": self.profile,
            "dtype": self.dtype,
            "dim": self.dim,
            "state_label": self.state_label,
            "object_id": self.object_id,
            "integrity_hash": self.integrity_hash,
            "state_id": self.state_id,
            "parent_id": self.parent_id,
            "relation": self.relation,
            "geometry": dict(self.geometry),
            "metadata": dict(self.metadata),
            "binding": dict(self.binding),
            "receipt": dict(self.receipt),
            "aux_sha256": self.aux_sha256,
        }

    def canonical_bytes(self) -> bytes:
        return _canonical(self.payload)


def _phase36(raw: bytes) -> np.ndarray:
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise PAUXExactError("PAUX-EXACT payload must be bytes-like")
    data = bytes(raw)
    if len(data) != 36 * 8:
        raise PAUXExactError("PAUX-EXACT requires exactly 288 bytes")
    phi = np.frombuffer(data, dtype="<f8").copy()
    if phi.shape != (36,) or not np.isfinite(phi).all():
        raise PAUXExactError("PAUX-EXACT phase vector must be finite float64-le[36]")
    return phi


def bind_phase_checkpoint(
    aux_raw: bytes,
    checkpoint: Mapping[str, Any],
    binding: Mapping[str, Any],
    receipt: Mapping[str, Any],
    *,
    state_label: str,
) -> PAUXExactBinding:
    phi = _phase36(aux_raw)
    if checkpoint.get("dimension") != 36:
        raise PAUXExactError("checkpoint dimension must be 36")
    if binding.get("object_id") != checkpoint.get("object_id"):
        raise PAUXExactError("binding object_id mismatch")
    if receipt.get("object_id") != checkpoint.get("object_id"):
        raise PAUXExactError("receipt object_id mismatch")
    if receipt.get("receipt_hash") != binding.get("receipt_hash"):
        raise PAUXExactError("receipt/binding hash mismatch")

    h = HilbertStateSpace(36)
    state = h.state(np.exp(1j * phi) / math.sqrt(36.0), label=state_label)
    reconstructed = h.checkpoint(
        state,
        parent_id=checkpoint.get("parent_id"),
        relation=str(checkpoint.get("relation", "")),
        geometry=dict(checkpoint.get("geometry") or {}),
        metadata=dict(checkpoint.get("metadata") or {}),
    )
    for field in ("object_id", "integrity_hash", "state_id"):
        if reconstructed.get(field) != checkpoint.get(field):
            raise PAUXExactError(f"checkpoint is not exactly reconstructible from PAUX-EXACT: {field}")

    aux_sha = hashlib.sha256(bytes(aux_raw)).hexdigest()
    metadata_aux_sha = (checkpoint.get("metadata") or {}).get("aux_sha256")
    if metadata_aux_sha is not None and metadata_aux_sha != aux_sha:
        raise PAUXExactError("checkpoint metadata aux_sha256 mismatch")

    return PAUXExactBinding(
        state_label=state_label,
        object_id=str(checkpoint["object_id"]),
        integrity_hash=str(checkpoint["integrity_hash"]),
        state_id=str(checkpoint["state_id"]),
        parent_id=checkpoint.get("parent_id"),
        relation=str(checkpoint.get("relation", "")),
        geometry=dict(checkpoint.get("geometry") or {}),
        metadata=dict(checkpoint.get("metadata") or {}),
        binding=dict(binding),
        receipt=dict(receipt),
        aux_sha256=aux_sha,
    )


def reconstruct_phase_checkpoint(aux_raw: bytes, descriptor: PAUXExactBinding) -> dict[str, Any]:
    if not isinstance(descriptor, PAUXExactBinding):
        raise PAUXExactError("PAUXExactBinding required")
    phi = _phase36(aux_raw)
    aux_sha = hashlib.sha256(bytes(aux_raw)).hexdigest()
    if aux_sha != descriptor.aux_sha256:
        raise PAUXExactError("PAUX-EXACT payload SHA mismatch")

    h = HilbertStateSpace(36)
    state = h.state(np.exp(1j * phi) / math.sqrt(36.0), label=descriptor.state_label)
    checkpoint = h.checkpoint(
        state,
        parent_id=descriptor.parent_id,
        relation=descriptor.relation,
        geometry=dict(descriptor.geometry),
        metadata=dict(descriptor.metadata),
    )
    if checkpoint["object_id"] != descriptor.object_id:
        raise PAUXExactError("reconstructed object_id mismatch")
    if checkpoint["integrity_hash"] != descriptor.integrity_hash:
        raise PAUXExactError("reconstructed integrity_hash mismatch")
    if checkpoint["state_id"] != descriptor.state_id:
        raise PAUXExactError("reconstructed state_id mismatch")
    if descriptor.binding.get("object_id") != descriptor.object_id:
        raise PAUXExactError("descriptor binding object_id mismatch")
    if descriptor.receipt.get("object_id") != descriptor.object_id:
        raise PAUXExactError("descriptor receipt object_id mismatch")
    if descriptor.receipt.get("receipt_hash") != descriptor.binding.get("receipt_hash"):
        raise PAUXExactError("descriptor receipt/binding hash mismatch")
    return checkpoint
