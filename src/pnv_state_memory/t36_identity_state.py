from __future__ import annotations

from typing import Any, Mapping

from .analog_state import AnalogStateError, exact_rational, semantic_normal_form

SEMANTIC_DOMAIN_NAME = "T36_IDENTITY_CRYSTAL"
DIM = 36


class T36IdentityStateError(AnalogStateError):
    pass


def _hex32(value: str, name: str) -> str:
    text = str(value).lower()
    if len(text) != 64:
        raise T36IdentityStateError(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise T36IdentityStateError(f"{name} must be hexadecimal") from exc
    return text


def t36_identity_semantic_state(
    *,
    crystal_id: str,
    genesis_anchor_commitment: str,
    origin_binding_sha256: str,
    pnvector_payload_sha256: str,
    source_context_sha256: str,
    basis_binding: str,
    configuration_sha256: str,
    phase_index: int,
    boot_epoch: int,
    semantic_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if isinstance(phase_index, bool) or not isinstance(phase_index, int) or phase_index < 0:
        raise T36IdentityStateError("phase_index must be a non-negative integer")
    if isinstance(boot_epoch, bool) or not isinstance(boot_epoch, int) or boot_epoch < 0:
        raise T36IdentityStateError("boot_epoch must be a non-negative integer")

    crystal = _hex32(crystal_id, "crystal_id")
    genesis = _hex32(genesis_anchor_commitment, "genesis_anchor_commitment")
    origin = _hex32(origin_binding_sha256, "origin_binding_sha256")
    pnvh = _hex32(pnvector_payload_sha256, "pnvector_payload_sha256")
    source = _hex32(source_context_sha256, "source_context_sha256")
    basis = _hex32(basis_binding, "basis_binding")
    config = _hex32(configuration_sha256, "configuration_sha256")

    evidence = {
        "origin_binding_sha256": origin,
        "pnvector_payload_sha256": pnvh,
        "source_context_sha256": source,
        "basis_binding": basis,
        "configuration_sha256": config,
    }
    if semantic_evidence:
        evidence.update(dict(semantic_evidence))

    state = {
        "domain": SEMANTIC_DOMAIN_NAME,
        "identity_context": {
            "crystal_id": crystal,
            "genesis_anchor_commitment": genesis,
        },
        "observables": {
            "base_frequency_hz": exact_rational(783, 100),
            "identity_frequency_hz": exact_rational(783, 200),
        },
        "relations": [
            {
                "relation": "REALIZED_FROM_PNVECTOR",
                "source": crystal,
                "target": pnvh,
            },
            {
                "relation": "BOUND_TO_CONFIGURATION",
                "source": crystal,
                "target": config,
            },
        ],
        "geometry": {
            "dimension": DIM,
            "phase_space": "T^36",
            "spinor_cycle": "4PI",
            "projective_cycle": "2PI",
        },
        "temporal_state": {
            "phase_index": phase_index,
            "boot_epoch": boot_epoch,
            "spinor_sheet": phase_index & 1,
        },
        "semantic_evidence": evidence,
    }
    semantic_normal_form(state)
    return state


def validate_identity_continuity(parent: Mapping[str, Any], child: Mapping[str, Any]) -> None:
    p = semantic_normal_form(parent)
    c = semantic_normal_form(child)
    if p.get("domain") != SEMANTIC_DOMAIN_NAME or c.get("domain") != SEMANTIC_DOMAIN_NAME:
        raise T36IdentityStateError("T36 identity semantic domain required")
    if p["identity_context"] != c["identity_context"]:
        raise T36IdentityStateError("crystal identity context mismatch")
    p_phase = int(p["temporal_state"]["phase_index"])
    c_phase = int(c["temporal_state"]["phase_index"])
    p_boot = int(p["temporal_state"]["boot_epoch"])
    c_boot = int(c["temporal_state"]["boot_epoch"])
    if c_phase < p_phase:
        raise T36IdentityStateError("phase_index regression")
    if c_boot < p_boot:
        raise T36IdentityStateError("boot_epoch regression")


def four_pi_closed(parent: Mapping[str, Any], descendant: Mapping[str, Any]) -> bool:
    p = semantic_normal_form(parent)
    d = semantic_normal_form(descendant)
    if p.get("domain") != SEMANTIC_DOMAIN_NAME or d.get("domain") != SEMANTIC_DOMAIN_NAME:
        return False
    if p["identity_context"] != d["identity_context"]:
        return False
    if p["semantic_evidence"].get("configuration_sha256") != d["semantic_evidence"].get("configuration_sha256"):
        return False
    if int(p["temporal_state"]["boot_epoch"]) != int(d["temporal_state"]["boot_epoch"]):
        return False
    return int(d["temporal_state"]["phase_index"]) == int(p["temporal_state"]["phase_index"]) + 2
