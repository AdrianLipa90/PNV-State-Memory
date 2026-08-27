from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import hashlib
import math
import struct
from typing import Any, Mapping, Sequence

from .analog_state import (
    AnalogStateError,
    observed_scalar,
    realization_binding,
    semantic_commitment,
    semantic_normal_form,
)

DIM = 36
FRAME_BYTES = DIM * 8
SEMANTIC_DOMAIN_NAME = "T36_PHASE_FIELD"
ADAPTER_ID = "IEEE754_F64_LE_36"
FIDELITY_CLASS = "EXACT_SAMPLE"
REALIZATION_DOMAIN = b"PN-T36-F64LE36/v0.1\x00"


class T36PhaseAdapterError(AnalogStateError):
    pass


def _hex32(value: str, name: str) -> str:
    text = str(value).lower()
    if len(text) != 64:
        raise T36PhaseAdapterError(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise T36PhaseAdapterError(f"{name} must be hexadecimal") from exc
    return text


def _finite_f64x36(raw: bytes | bytearray | memoryview) -> tuple[float, ...]:
    data = bytes(raw)
    if len(data) != FRAME_BYTES:
        raise T36PhaseAdapterError(f"T36 float64 realization must be exactly {FRAME_BYTES} bytes")
    values = struct.unpack("<36d", data)
    if not all(math.isfinite(v) for v in values):
        raise T36PhaseAdapterError("T36 float64 realization requires finite values")
    return values


def _f64_decimal_text(value: float) -> str:
    # repr(float) is the shortest decimal that round-trips to the same finite
    # IEEE-754 value. Decimal keeps the semantic observation independent from
    # the host's later binary layout.
    if value == 0.0:
        return "0"
    return format(Decimal(repr(value)), "f")


def _observed_phase(
    value: float,
    *,
    index: int,
    source_receipt: str,
    observation_generation: str,
) -> dict[str, Any]:
    obs = observed_scalar(
        quantity=f"phi[{index}]",
        unit="rad",
        estimate=_f64_decimal_text(value),
        uncertainty="0",
        source_receipt=source_receipt,
        observation_generation=observation_generation,
    )
    return {
        "kind": "PERIODIC_OBSERVATION",
        "cycle": "2PI",
        "orientation": 1,
        "coordinate": obs,
    }


def t36_phase_semantic_state(
    values: Sequence[float],
    *,
    source_receipt: str,
    observation_generation: str,
    identity_context: Mapping[str, Any],
    tick: int | None = None,
    clock_binding: Mapping[str, Any] | None = None,
    semantic_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if len(values) != DIM:
        raise T36PhaseAdapterError("T36 phase field requires exactly 36 coordinates")
    if any(not isinstance(v, float) or not math.isfinite(v) for v in values):
        raise T36PhaseAdapterError("T36 phase coordinates must be finite float observations at adapter ingress")
    if tick is not None and (isinstance(tick, bool) or not isinstance(tick, int) or tick < 0):
        raise T36PhaseAdapterError("tick must be a non-negative integer")
    receipt = _hex32(source_receipt, "source_receipt")
    temporal: dict[str, Any] = {}
    if tick is not None:
        temporal["tick"] = tick
    if clock_binding is not None:
        temporal["clock_binding"] = dict(clock_binding)
    evidence = {
        "source_receipt": receipt,
        "observation_generation": str(observation_generation),
        "adapter_ingress": ADAPTER_ID,
    }
    if semantic_evidence:
        evidence.update(dict(semantic_evidence))
    state = {
        "domain": SEMANTIC_DOMAIN_NAME,
        "identity_context": dict(identity_context),
        "observables": {
            "phi": [
                _observed_phase(
                    float(v),
                    index=i,
                    source_receipt=receipt,
                    observation_generation=str(observation_generation),
                )
                for i, v in enumerate(values)
            ]
        },
        "relations": [],
        "geometry": {
            "dimension": DIM,
            "phase_domain": "T^36",
            "coordinate_cycle": "2PI",
            "orientation": 1,
        },
        "temporal_state": temporal,
        "semantic_evidence": evidence,
    }
    # Force canonical validation at construction time.
    semantic_normal_form(state)
    return state


@dataclass(frozen=True)
class T36PhaseRealization:
    semantic_state: Mapping[str, Any]
    semantic_commitment: str
    realization_id: str
    raw_sha256: str
    raw_bytes: bytes
    binding: Mapping[str, Any]


def decode_f64_le_36(
    raw: bytes | bytearray | memoryview,
    *,
    source_receipt: str,
    observation_generation: str,
    identity_context: Mapping[str, Any],
    tick: int | None = None,
    clock_binding: Mapping[str, Any] | None = None,
    destination: str = "LIVE_T36_SAMPLE",
    semantic_evidence: Mapping[str, Any] | None = None,
) -> T36PhaseRealization:
    data = bytes(raw)
    values = _finite_f64x36(data)
    state = t36_phase_semantic_state(
        values,
        source_receipt=source_receipt,
        observation_generation=observation_generation,
        identity_context=identity_context,
        tick=tick,
        clock_binding=clock_binding,
        semantic_evidence=semantic_evidence,
    )
    commitment = semantic_commitment(state)
    raw_sha = hashlib.sha256(data).hexdigest()
    realization_id = hashlib.sha256(REALIZATION_DOMAIN + data).hexdigest()
    binding = realization_binding(
        adapter_id=ADAPTER_ID,
        fidelity_class=FIDELITY_CLASS,
        realization_id=realization_id,
        destination=destination,
        source_semantic_commitment=commitment,
        evidence_ref=f"sha256:{raw_sha}",
    )
    return T36PhaseRealization(
        semantic_state=state,
        semantic_commitment=commitment,
        realization_id=realization_id,
        raw_sha256=raw_sha,
        raw_bytes=data,
        binding=binding,
    )


def verify_exact_sample(realization: T36PhaseRealization) -> None:
    values = _finite_f64x36(realization.raw_bytes)
    state = t36_phase_semantic_state(
        values,
        source_receipt=str(realization.semantic_state["semantic_evidence"]["source_receipt"]),
        observation_generation=str(realization.semantic_state["semantic_evidence"]["observation_generation"]),
        identity_context=realization.semantic_state["identity_context"],
        tick=realization.semantic_state["temporal_state"].get("tick"),
        clock_binding=realization.semantic_state["temporal_state"].get("clock_binding"),
        semantic_evidence={
            k: v
            for k, v in realization.semantic_state["semantic_evidence"].items()
            if k not in {"source_receipt", "observation_generation", "adapter_ingress"}
        },
    )
    if semantic_commitment(state) != realization.semantic_commitment:
        raise T36PhaseAdapterError("semantic commitment mismatch")
    if hashlib.sha256(realization.raw_bytes).hexdigest() != realization.raw_sha256:
        raise T36PhaseAdapterError("raw sample SHA mismatch")
    expected_id = hashlib.sha256(REALIZATION_DOMAIN + realization.raw_bytes).hexdigest()
    if expected_id != realization.realization_id:
        raise T36PhaseAdapterError("realization identity mismatch")
    if realization.binding.get("source_semantic_commitment") != realization.semantic_commitment:
        raise T36PhaseAdapterError("binding semantic commitment mismatch")
    if realization.binding.get("realization_id") != realization.realization_id:
        raise T36PhaseAdapterError("binding realization identity mismatch")


def canonical_materialize_f64_le_36(state: Mapping[str, Any]) -> bytes:
    """Materialize one deterministic IEEE-754 realization from semantic observations.

    This function is destination materialization. Exact source-sample recovery uses
    the attached realization bytes and verify_exact_sample().
    """
    normal = semantic_normal_form(state)
    if normal.get("domain") != SEMANTIC_DOMAIN_NAME:
        raise T36PhaseAdapterError("semantic domain mismatch")
    phi = normal.get("observables", {}).get("phi")
    if not isinstance(phi, list) or len(phi) != DIM:
        raise T36PhaseAdapterError("semantic T36 phase field requires 36 observations")
    values: list[float] = []
    for i, item in enumerate(phi):
        if not isinstance(item, Mapping) or item.get("kind") != "PERIODIC_OBSERVATION":
            raise T36PhaseAdapterError(f"phi[{i}] periodic observation required")
        coord = item.get("coordinate")
        if not isinstance(coord, Mapping) or coord.get("kind") != "OBSERVED_SCALAR":
            raise T36PhaseAdapterError(f"phi[{i}] observed scalar required")
        try:
            value = float(str(coord["estimate"]))
        except (ValueError, TypeError) as exc:
            raise T36PhaseAdapterError(f"phi[{i}] estimate cannot be materialized") from exc
        if not math.isfinite(value):
            raise T36PhaseAdapterError(f"phi[{i}] materialization must be finite")
        values.append(value)
    return struct.pack("<36d", *values)
