from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping, Sequence

from .analog_state import (
    AnalogStateError,
    observed_scalar,
    semantic_commitment,
    semantic_normal_form,
)

DOMAIN = "QHTRI_M0_M11_ANALOG_EXECUTION"
DIM = 36
LAYER_SET = tuple(f"M{i}" for i in range(12))


class M0M11AnalogExecutionError(AnalogStateError):
    pass


def _hex32(value: str, name: str) -> str:
    text = str(value).lower()
    if len(text) != 64:
        raise M0M11AnalogExecutionError(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise M0M11AnalogExecutionError(f"{name} must be hexadecimal") from exc
    return text


def _decimal(value: Any, name: str) -> str:
    try:
        d = Decimal(str(value))
    except Exception as exc:
        raise M0M11AnalogExecutionError(f"{name} must be decimal-compatible") from exc
    if not d.is_finite():
        raise M0M11AnalogExecutionError(f"{name} must be finite")
    return format(d, "f")


def build_m0_m11_execution_state(
    *,
    crystal_id: str,
    boot_epoch: int,
    phase_index_before: int,
    phase_index_after: int,
    phase_before_semantic_commitment: str,
    phase_after_semantic_commitment: str,
    hypercrystal_semantic_commitment: str,
    gate_receipt_id: str,
    layer_status: Mapping[str, str],
    dt_used: Any,
    stability_bound: Any,
    closure: Any,
    affect_multiplier: Any,
    m4_admission: Any,
    no_go: Any,
    evidence_refs: Sequence[str] = (),
    observation_generation: str = "QHTRI-M0-M11/0.1",
) -> dict[str, Any]:
    crystal = _hex32(crystal_id, "crystal_id")
    before = _hex32(phase_before_semantic_commitment, "phase_before_semantic_commitment")
    after = _hex32(phase_after_semantic_commitment, "phase_after_semantic_commitment")
    hyper = _hex32(hypercrystal_semantic_commitment, "hypercrystal_semantic_commitment")
    receipt = _hex32(gate_receipt_id, "gate_receipt_id")

    if isinstance(boot_epoch, bool) or not isinstance(boot_epoch, int) or boot_epoch < 0:
        raise M0M11AnalogExecutionError("boot_epoch must be non-negative integer")
    if isinstance(phase_index_before, bool) or not isinstance(phase_index_before, int) or phase_index_before < 0:
        raise M0M11AnalogExecutionError("phase_index_before must be non-negative integer")
    if isinstance(phase_index_after, bool) or not isinstance(phase_index_after, int) or phase_index_after < phase_index_before:
        raise M0M11AnalogExecutionError("phase_index_after must not regress")

    keys = set(layer_status)
    expected = set(LAYER_SET)
    if keys != expected:
        raise M0M11AnalogExecutionError("layer_status must contain exactly M0-M11")

    status = {layer: str(layer_status[layer]) for layer in LAYER_SET}

    observables = {
        "dt_used": observed_scalar(
            "qhtri_dt_used", "s", _decimal(dt_used, "dt_used"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "stability_bound": observed_scalar(
            "qhtri_stability_bound", "1/s", _decimal(stability_bound, "stability_bound"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "closure": observed_scalar(
            "m11_closure", "1", _decimal(closure, "closure"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "affect_multiplier": observed_scalar(
            "m5_affect_multiplier", "1", _decimal(affect_multiplier, "affect_multiplier"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "m4_admission": observed_scalar(
            "m4_admission", "1", _decimal(m4_admission, "m4_admission"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "no_go": observed_scalar(
            "m11_no_go", "1", _decimal(no_go, "no_go"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "layer_status": status,
    }

    state = {
        "domain": DOMAIN,
        "identity_context": {
            "crystal_id": crystal,
            "hypercrystal_semantic_commitment": hyper,
        },
        "observables": observables,
        "relations": [
            {
                "relation": "EXECUTES_OVER_PHASE",
                "source": before,
                "target": hyper,
            },
            {
                "relation": "PRODUCES_PHASE_DESCENDANT",
                "source": before,
                "target": after,
            },
            {
                "relation": "RECEIPTED_BY_M10",
                "source": after,
                "target": receipt,
            },
        ],
        "geometry": {
            "space": "T^36",
            "dimension": DIM,
            "operator_fields": 12,
            "whole_semantic_lanes": True,
            "coordinate_position_mapping": False,
            "execution_model": "SUMMED_QHTRI_VECTOR_FIELD",
        },
        "temporal_state": {
            "boot_epoch": boot_epoch,
            "phase_index_before": phase_index_before,
            "phase_index_after": phase_index_after,
        },
        "semantic_evidence": {
            "gate_receipt_id": receipt,
            "evidence_refs": sorted(str(v) for v in evidence_refs),
            "authority_grant": False,
            "execution_admitted": False,
            "m8_protected": True,
            "m10_append_only": True,
        },
    }
    semantic_normal_form(state)
    return state


def validate_m0_m11_execution_state(state: Mapping[str, Any]) -> bool:
    normal = semantic_normal_form(state)
    if normal.get("domain") != DOMAIN:
        raise M0M11AnalogExecutionError("wrong semantic domain")
    geometry = normal["geometry"]
    if geometry.get("space") != "T^36" or int(geometry.get("dimension")) != DIM:
        raise M0M11AnalogExecutionError("invalid execution geometry")
    if geometry.get("whole_semantic_lanes") is not True:
        raise M0M11AnalogExecutionError("whole semantic lanes required")
    if geometry.get("coordinate_position_mapping") is not False:
        raise M0M11AnalogExecutionError("coordinate-position mapping forbidden")
    evidence = normal["semantic_evidence"]
    if evidence.get("m8_protected") is not True or evidence.get("m10_append_only") is not True:
        raise M0M11AnalogExecutionError("M8/M10 invariants violated")
    if evidence.get("authority_grant") is not False or evidence.get("execution_admitted") is not False:
        raise M0M11AnalogExecutionError("authority boundary violated")
    statuses = normal["observables"].get("layer_status")
    if not isinstance(statuses, Mapping) or set(statuses) != set(LAYER_SET):
        raise M0M11AnalogExecutionError("exact M0-M11 layer status required")
    temporal = normal["temporal_state"]
    if int(temporal["phase_index_after"]) < int(temporal["phase_index_before"]):
        raise M0M11AnalogExecutionError("phase index regression")
    return True


def execution_semantic_commitment(state: Mapping[str, Any]) -> str:
    validate_m0_m11_execution_state(state)
    return semantic_commitment(state)
