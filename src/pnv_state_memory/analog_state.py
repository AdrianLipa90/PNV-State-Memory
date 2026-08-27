from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import json
from typing import Any, Mapping, Sequence


SEMANTIC_SCHEMA = "PN-ANALOG-STATE/0.1"
SEMANTIC_DOMAIN = b"PN-ANALOG-STATE/v0.1\x00"
CHECKPOINT_SCHEMA = "PNV-ANALOG-CHECKPOINT/0.1"
CHECKPOINT_DOMAIN = b"PNV-ANALOG-CHECKPOINT/v0.1\x00"


class AnalogStateError(ValueError):
    pass


def _hex32(value: str, name: str) -> str:
    text = str(value).lower()
    if len(text) != 64:
        raise AnalogStateError(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise AnalogStateError(f"{name} must be hexadecimal") from exc
    return text


def _decimal_text(value: str | int | Decimal) -> str:
    try:
        d = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise AnalogStateError("invalid decimal value") from exc
    if not d.is_finite():
        raise AnalogStateError("decimal value must be finite")
    if d == 0:
        return "0"
    text = format(d.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def exact_rational(p: int, q: int) -> dict[str, Any]:
    if isinstance(p, bool) or isinstance(q, bool):
        raise AnalogStateError("rational numerator/denominator must be integers")
    if not isinstance(p, int) or not isinstance(q, int) or q == 0:
        raise AnalogStateError("rational requires integer p and nonzero q")
    f = Fraction(p, q)
    return {"kind": "RATIONAL", "p": f.numerator, "q": f.denominator}


def symbolic_constant(name: str, *, version: str = "1") -> dict[str, Any]:
    if not name or not isinstance(name, str):
        raise AnalogStateError("symbolic constant name required")
    return {"kind": "SYMBOLIC_CONSTANT", "name": name, "version": str(version)}


def observed_scalar(
    quantity: str,
    unit: str,
    estimate: str | int | Decimal,
    uncertainty: str | int | Decimal,
    *,
    source_receipt: str,
    observation_generation: str,
) -> dict[str, Any]:
    if not quantity or not unit or not observation_generation:
        raise AnalogStateError("quantity, unit and observation_generation are required")
    return {
        "kind": "OBSERVED_SCALAR",
        "quantity": str(quantity),
        "unit": str(unit),
        "estimate": _decimal_text(estimate),
        "uncertainty": _decimal_text(uncertainty),
        "source_receipt": _hex32(source_receipt, "source_receipt"),
        "observation_generation": str(observation_generation),
    }


def phase_rational_turns(
    p: int,
    q: int,
    *,
    cycle: str = "2PI",
    orientation: int = 1,
    source_evidence: str | None = None,
) -> dict[str, Any]:
    if cycle not in {"2PI", "4PI"}:
        raise AnalogStateError("cycle must be 2PI or 4PI in v0.1")
    if orientation not in {-1, 1}:
        raise AnalogStateError("phase orientation must be -1 or 1")
    value: dict[str, Any] = {
        "kind": "PHASE",
        "cycle": cycle,
        "coordinate_turns": exact_rational(p, q),
        "orientation": orientation,
    }
    if source_evidence is not None:
        value["source_evidence"] = _hex32(source_evidence, "source_evidence")
    return value


def _normalize(value: Any) -> Any:
    if isinstance(value, float):
        raise AnalogStateError("native semantic state requires explicit numeric provenance; use rational or observed scalar")
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, Decimal):
        return {"kind": "DECIMAL_EXACT_TEXT", "value": _decimal_text(value)}
    if isinstance(value, Mapping):
        kind = value.get("kind")
        if kind == "RATIONAL":
            return exact_rational(int(value["p"]), int(value["q"]))
        if kind == "OBSERVED_SCALAR":
            return observed_scalar(
                str(value["quantity"]),
                str(value["unit"]),
                value["estimate"],
                value["uncertainty"],
                source_receipt=str(value["source_receipt"]),
                observation_generation=str(value["observation_generation"]),
            )
        if kind == "PHASE":
            coord = value.get("coordinate_turns")
            if not isinstance(coord, Mapping) or coord.get("kind") != "RATIONAL":
                raise AnalogStateError("v0.1 PHASE coordinate_turns must be rational")
            return phase_rational_turns(
                int(coord["p"]),
                int(coord["q"]),
                cycle=str(value["cycle"]),
                orientation=int(value["orientation"]),
                source_evidence=value.get("source_evidence"),
            )
        if kind == "SYMBOLIC_CONSTANT":
            return symbolic_constant(str(value["name"]), version=str(value.get("version", "1")))
        return {str(k): _normalize(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_normalize(v) for v in value]
    raise AnalogStateError(f"unsupported semantic value type: {type(value).__name__}")


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(_normalize(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def semantic_normal_form(state: Mapping[str, Any]) -> dict[str, Any]:
    required = {
        "domain",
        "identity_context",
        "observables",
        "relations",
        "geometry",
        "temporal_state",
        "semantic_evidence",
    }
    missing = required.difference(state)
    if missing:
        raise AnalogStateError(f"missing semantic state fields: {sorted(missing)}")
    relations = state["relations"]
    if not isinstance(relations, Sequence) or isinstance(relations, (str, bytes, bytearray)):
        raise AnalogStateError("relations must be a sequence")
    normalized_relations = [_normalize(v) for v in relations]
    normalized_relations.sort(key=lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return {
        "schema": SEMANTIC_SCHEMA,
        "domain": str(state["domain"]),
        "identity_context": _normalize(state["identity_context"]),
        "observables": _normalize(state["observables"]),
        "relations": normalized_relations,
        "geometry": _normalize(state["geometry"]),
        "temporal_state": _normalize(state["temporal_state"]),
        "semantic_evidence": _normalize(state["semantic_evidence"]),
    }


def semantic_commitment(state: Mapping[str, Any]) -> str:
    normal = semantic_normal_form(state)
    raw = json.dumps(normal, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.blake2b(SEMANTIC_DOMAIN + raw, digest_size=32).hexdigest()


def realization_binding(
    *,
    adapter_id: str,
    fidelity_class: str,
    realization_id: str,
    destination: str,
    source_semantic_commitment: str,
    evidence_ref: str,
) -> dict[str, Any]:
    if not adapter_id or not fidelity_class or not realization_id or not destination:
        raise AnalogStateError("complete realization binding required")
    return {
        "adapter_id": adapter_id,
        "fidelity_class": fidelity_class,
        "realization_id": realization_id,
        "destination": destination,
        "source_semantic_commitment": _hex32(source_semantic_commitment, "source_semantic_commitment"),
        "evidence_ref": str(evidence_ref),
    }


def checkpoint_record(
    state: Mapping[str, Any],
    *,
    parent_object_id: str | None,
    transition_class: str,
    checkpoint_evidence: Mapping[str, Any] | None = None,
    realization_bindings: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    if transition_class not in {"STATE_EVOLUTION", "EVIDENCE_ANNOTATION"}:
        raise AnalogStateError("unsupported transition_class")
    semantic = semantic_normal_form(state)
    commitment = semantic_commitment(state)
    parent = None if parent_object_id is None else _hex32(parent_object_id, "parent_object_id")
    bindings = [_normalize(v) for v in realization_bindings]
    bindings.sort(key=lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    evidence = _normalize(dict(checkpoint_evidence or {}))
    identity_payload = {
        "schema": CHECKPOINT_SCHEMA,
        "semantic_commitment": commitment,
        "parent_object_id": parent,
        "transition_class": transition_class,
        "checkpoint_evidence": evidence,
        "realization_bindings": bindings,
    }
    object_id = hashlib.blake2b(CHECKPOINT_DOMAIN + _canonical_bytes(identity_payload), digest_size=32).hexdigest()
    return {
        **identity_payload,
        "object_id": object_id,
        "semantic_state": semantic,
    }


def validate_annotation(parent: Mapping[str, Any], child: Mapping[str, Any]) -> None:
    if child.get("transition_class") != "EVIDENCE_ANNOTATION":
        raise AnalogStateError("child transition must be EVIDENCE_ANNOTATION")
    if child.get("parent_object_id") != parent.get("object_id"):
        raise AnalogStateError("annotation parent mismatch")
    if child.get("semantic_commitment") != parent.get("semantic_commitment"):
        raise AnalogStateError("annotation semantic commitment mismatch")
