from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping, Sequence

from .analog_state import AnalogStateError, observed_scalar, semantic_commitment, semantic_normal_form

DOMAIN = "QHTRI_M0_M11_ANALOG_EXECUTION_V0_3"
DIM = 36
LAYER_SET = tuple(f"M{i}" for i in range(12))
KERNEL_FAMILIES = (
    "KCHI_TORUS_CHARACTER_FIELD",
    "K2_GAIN_MODULATION",
    "K3_RECEIPT_OBSERVER",
)
REDUCER_PRIMITIVES = ("PHASE_CENTROID",)


class M0M11AnalogExecutionV03Error(AnalogStateError):
    pass


def _hex32(value: str, name: str) -> str:
    text = str(value).lower()
    if len(text) != 64:
        raise M0M11AnalogExecutionV03Error(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise M0M11AnalogExecutionV03Error(f"{name} must be hexadecimal") from exc
    return text


def _decimal(value: Any, name: str) -> str:
    try:
        d = Decimal(str(value))
    except Exception as exc:
        raise M0M11AnalogExecutionV03Error(f"{name} must be decimal-compatible") from exc
    if not d.is_finite():
        raise M0M11AnalogExecutionV03Error(f"{name} must be finite")
    return format(d, "f")


def build_m0_m11_execution_state_v03(
    *,
    crystal_id: str,
    boot_epoch: int,
    phase_index_before: int,
    phase_index_after: int,
    phase_before_semantic_commitment: str,
    operator_profile_commitment: str,
    character_field_commitment: str,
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
    observation_generation: str = "QHTRI-M0-M11/0.3",
) -> dict[str, Any]:
    crystal = _hex32(crystal_id, "crystal_id")
    before = _hex32(phase_before_semantic_commitment, "phase_before_semantic_commitment")
    operator = _hex32(operator_profile_commitment, "operator_profile_commitment")
    field = _hex32(character_field_commitment, "character_field_commitment")
    after = _hex32(phase_after_semantic_commitment, "phase_after_semantic_commitment")
    hyper = _hex32(hypercrystal_semantic_commitment, "hypercrystal_semantic_commitment")
    receipt = _hex32(gate_receipt_id, "gate_receipt_id")

    if isinstance(boot_epoch, bool) or not isinstance(boot_epoch, int) or boot_epoch < 0:
        raise M0M11AnalogExecutionV03Error("boot_epoch must be non-negative integer")
    if isinstance(phase_index_before, bool) or not isinstance(phase_index_before, int) or phase_index_before < 0:
        raise M0M11AnalogExecutionV03Error("phase_index_before must be non-negative integer")
    if isinstance(phase_index_after, bool) or not isinstance(phase_index_after, int) or phase_index_after < phase_index_before:
        raise M0M11AnalogExecutionV03Error("phase_index_after must not regress")
    if set(layer_status) != set(LAYER_SET):
        raise M0M11AnalogExecutionV03Error("layer_status must contain exactly M0-M11")

    status = {layer: str(layer_status[layer]) for layer in LAYER_SET}
    observables = {
        "dt_used": observed_scalar(
            "qhtri_dt_used", "s", _decimal(dt_used, "dt_used"), "0",
            source_receipt=receipt, observation_generation=observation_generation,
        ),
        "stability_bound": observed_scalar(
            "qhtri_character_stability_bound", "1/s", _decimal(stability_bound, "stability_bound"), "0",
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
                "relation": "EXECUTES_OPERATOR_PROFILE",
                "source": before,
                "target": operator,
            },
            {
                "relation": "OPERATOR_COMPILES_CHARACTER_FIELD",
                "source": operator,
                "target": field,
            },
            {
                "relation": "CHARACTER_FIELD_PRODUCES_PHASE_DESCENDANT",
                "source": field,
                "target": after,
            },
            {
                "relation": "OPERATOR_BOUND_TO_HYPERCRYSTAL_PARENT",
                "source": operator,
                "target": hyper,
            },
            {
                "relation": "RECEIPTED_BY_M10",
                "source": after,
                "target": receipt,
            },
            {
                "relation": "M10_RECEIPT_BINDS_CHARACTER_FIELD",
                "source": receipt,
                "target": field,
            },
        ],
        "geometry": {
            "space": "T^36",
            "dual_lattice": "Z^36",
            "dimension": DIM,
            "operator_fields": 12,
            "force_kernel_families": 3,
            "kernel_families": list(KERNEL_FAMILIES),
            "reducer_primitives": list(REDUCER_PRIMITIVES),
            "whole_semantic_lanes": True,
            "coordinate_position_mapping": False,
            "execution_model": "SUMMED_TORUS_CHARACTER_FIELD",
        },
        "temporal_state": {
            "boot_epoch": boot_epoch,
            "phase_index_before": phase_index_before,
            "phase_index_after": phase_index_after,
        },
        "semantic_evidence": {
            "gate_receipt_id": receipt,
            "operator_profile_commitment": operator,
            "character_field_commitment": field,
            "evidence_refs": sorted(str(v) for v in evidence_refs),
            "authority_grant": False,
            "execution_admitted": False,
            "m8_protected": True,
            "m10_append_only": True,
            "gcd_reduction": False,
        },
    }
    semantic_normal_form(state)
    return state


def validate_m0_m11_execution_state_v03(state: Mapping[str, Any]) -> bool:
    normal = semantic_normal_form(state)
    if normal.get("domain") != DOMAIN:
        raise M0M11AnalogExecutionV03Error("wrong semantic domain")

    geometry = normal["geometry"]
    if geometry.get("space") != "T^36" or geometry.get("dual_lattice") != "Z^36":
        raise M0M11AnalogExecutionV03Error("invalid character execution geometry")
    if int(geometry.get("dimension")) != DIM or int(geometry.get("operator_fields")) != 12:
        raise M0M11AnalogExecutionV03Error("invalid M0-M11 geometry")
    if int(geometry.get("force_kernel_families")) != 3:
        raise M0M11AnalogExecutionV03Error("invalid torus-character factorization")
    if tuple(geometry.get("kernel_families", ())) != KERNEL_FAMILIES:
        raise M0M11AnalogExecutionV03Error("exact three-kernel family set required")
    if tuple(geometry.get("reducer_primitives", ())) != REDUCER_PRIMITIVES:
        raise M0M11AnalogExecutionV03Error("PHASE_CENTROID reducer lineage required")
    if geometry.get("whole_semantic_lanes") is not True:
        raise M0M11AnalogExecutionV03Error("whole semantic lanes required")
    if geometry.get("coordinate_position_mapping") is not False:
        raise M0M11AnalogExecutionV03Error("coordinate-position mapping forbidden")
    if geometry.get("execution_model") != "SUMMED_TORUS_CHARACTER_FIELD":
        raise M0M11AnalogExecutionV03Error("wrong execution model")

    evidence = normal["semantic_evidence"]
    _hex32(str(evidence.get("operator_profile_commitment", "")), "operator_profile_commitment")
    _hex32(str(evidence.get("character_field_commitment", "")), "character_field_commitment")
    _hex32(str(evidence.get("gate_receipt_id", "")), "gate_receipt_id")
    if evidence.get("m8_protected") is not True or evidence.get("m10_append_only") is not True:
        raise M0M11AnalogExecutionV03Error("M8/M10 invariants violated")
    if evidence.get("gcd_reduction") is not False:
        raise M0M11AnalogExecutionV03Error("gcd reduction forbidden")
    if evidence.get("authority_grant") is not False or evidence.get("execution_admitted") is not False:
        raise M0M11AnalogExecutionV03Error("authority boundary violated")

    statuses = normal["observables"].get("layer_status")
    if not isinstance(statuses, Mapping) or set(statuses) != set(LAYER_SET):
        raise M0M11AnalogExecutionV03Error("exact M0-M11 layer status required")

    temporal = normal["temporal_state"]
    if int(temporal["phase_index_after"]) < int(temporal["phase_index_before"]):
        raise M0M11AnalogExecutionV03Error("phase index regression")

    relations = normal["relations"]
    names = {str(r.get("relation")) for r in relations}
    required = {
        "EXECUTES_OPERATOR_PROFILE",
        "OPERATOR_COMPILES_CHARACTER_FIELD",
        "CHARACTER_FIELD_PRODUCES_PHASE_DESCENDANT",
        "OPERATOR_BOUND_TO_HYPERCRYSTAL_PARENT",
        "RECEIPTED_BY_M10",
        "M10_RECEIPT_BINDS_CHARACTER_FIELD",
    }
    if names != required:
        raise M0M11AnalogExecutionV03Error("incomplete character-field lineage relation set")
    return True


def execution_semantic_commitment_v03(state: Mapping[str, Any]) -> str:
    validate_m0_m11_execution_state_v03(state)
    return semantic_commitment(state)
