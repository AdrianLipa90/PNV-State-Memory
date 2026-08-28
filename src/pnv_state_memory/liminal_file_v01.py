from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from typing import Any, Mapping, Sequence

from .analog_state import AnalogStateError

SEGMENT_SCHEMA = "PNLF-LIMINAL-SEGMENT/0.1"
CHECKPOINT_SCHEMA = "PNV-LIMINAL-CHECKPOINT/0.1"
SEGMENT_DOMAIN = b"PNLF-LIMINAL-SEGMENT/v0.1\x00"
CHECKPOINT_DOMAIN = b"PNV-LIMINAL-CHECKPOINT/v0.1\x00"
FILE_DOMAIN = b"PNLF-FILE-ID/v0.1\x00"
CONTENT_DOMAIN = b"PNLF-CONTENT/v0.1\x00"


class LiminalFileError(AnalogStateError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _hex32(value: str, name: str) -> str:
    text = str(value).lower()
    if len(text) != 64:
        raise LiminalFileError(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise LiminalFileError(f"{name} must be hexadecimal") from exc
    return text


def rational(value: Fraction | int) -> dict[str, int]:
    f = value if isinstance(value, Fraction) else Fraction(value, 1)
    return {"p": f.numerator, "q": f.denominator}


def as_fraction(value: Mapping[str, Any]) -> Fraction:
    try:
        return Fraction(int(value["p"]), int(value["q"]))
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise LiminalFileError("invalid rational tau coordinate") from exc


def file_id(genesis_anchor: bytes | bytearray | memoryview) -> str:
    return hashlib.blake2b(FILE_DOMAIN + bytes(genesis_anchor), digest_size=32).hexdigest()


def content_commitment(payload: bytes | bytearray | memoryview) -> str:
    return hashlib.blake2b(CONTENT_DOMAIN + bytes(payload), digest_size=32).hexdigest()


def liminal_segment(
    *,
    parent_object_id: str,
    tau_start: Fraction,
    tau_end: Fraction,
    active_layers: Sequence[str],
    carrier_commitment: str,
    t36_witness_commitment: str,
    evidence: Mapping[str, Any] | None = None,
    explicit_identity_authority: bool = False,
) -> dict[str, Any]:
    parent = _hex32(parent_object_id, "parent_object_id")
    carrier = _hex32(carrier_commitment, "carrier_commitment")
    witness = _hex32(t36_witness_commitment, "t36_witness_commitment")
    if tau_end <= tau_start:
        raise LiminalFileError("tau_end must be greater than tau_start")
    layers = tuple(sorted({str(x) for x in active_layers}))
    if not layers:
        raise LiminalFileError("at least one active Liminal Memory layer is required")
    if "M8" in layers and not explicit_identity_authority:
        raise LiminalFileError("M8 requires explicit identity authority")
    core = {
        "schema": SEGMENT_SCHEMA,
        "parent_object_id": parent,
        "tau_start": rational(tau_start),
        "tau_end": rational(tau_end),
        "active_layers": list(layers),
        "carrier_commitment": carrier,
        "t36_witness_commitment": witness,
        "evidence": dict(evidence or {}),
    }
    core["segment_commitment"] = hashlib.blake2b(SEGMENT_DOMAIN + _canonical(core), digest_size=32).hexdigest()
    return core


def verify_liminal_segment(segment: Mapping[str, Any]) -> None:
    required = {
        "schema",
        "parent_object_id",
        "tau_start",
        "tau_end",
        "active_layers",
        "carrier_commitment",
        "t36_witness_commitment",
        "evidence",
        "segment_commitment",
    }
    missing = required.difference(segment)
    if missing:
        raise LiminalFileError(f"missing liminal segment fields: {sorted(missing)}")
    if segment["schema"] != SEGMENT_SCHEMA:
        raise LiminalFileError("liminal segment schema mismatch")
    payload = {k: segment[k] for k in required if k != "segment_commitment"}
    expected = hashlib.blake2b(SEGMENT_DOMAIN + _canonical(payload), digest_size=32).hexdigest()
    if expected != segment["segment_commitment"]:
        raise LiminalFileError("liminal segment commitment mismatch")
    if as_fraction(segment["tau_end"]) <= as_fraction(segment["tau_start"]):
        raise LiminalFileError("invalid liminal tau interval")


def consolidation_checkpoint(
    *,
    parent_object_id: str,
    segment: Mapping[str, Any],
    file_id_value: str,
    cumulative_content_commitment: str,
    generation: int,
    evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    verify_liminal_segment(segment)
    if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
        raise LiminalFileError("generation must be a non-negative integer")
    parent = _hex32(parent_object_id, "parent_object_id")
    fid = _hex32(file_id_value, "file_id")
    content = _hex32(cumulative_content_commitment, "cumulative_content_commitment")
    if segment["parent_object_id"] != parent:
        raise LiminalFileError("segment parent and checkpoint parent must match")
    core = {
        "schema": CHECKPOINT_SCHEMA,
        "parent_object_id": parent,
        "file_id": fid,
        "generation": generation,
        "segment_commitment": segment["segment_commitment"],
        "tau_end": segment["tau_end"],
        "cumulative_content_commitment": content,
        "evidence": dict(evidence or {}),
    }
    core["object_id"] = hashlib.blake2b(CHECKPOINT_DOMAIN + _canonical(core), digest_size=32).hexdigest()
    return core


def verify_checkpoint(checkpoint: Mapping[str, Any], *, segment: Mapping[str, Any] | None = None) -> None:
    required = {
        "schema",
        "parent_object_id",
        "file_id",
        "generation",
        "segment_commitment",
        "tau_end",
        "cumulative_content_commitment",
        "evidence",
        "object_id",
    }
    missing = required.difference(checkpoint)
    if missing:
        raise LiminalFileError(f"missing checkpoint fields: {sorted(missing)}")
    if checkpoint["schema"] != CHECKPOINT_SCHEMA:
        raise LiminalFileError("checkpoint schema mismatch")
    _hex32(str(checkpoint["parent_object_id"]), "parent_object_id")
    _hex32(str(checkpoint["file_id"]), "file_id")
    _hex32(str(checkpoint["segment_commitment"]), "segment_commitment")
    _hex32(str(checkpoint["cumulative_content_commitment"]), "cumulative_content_commitment")
    _hex32(str(checkpoint["object_id"]), "object_id")
    generation = checkpoint["generation"]
    if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
        raise LiminalFileError("generation must be a non-negative integer")
    as_fraction(checkpoint["tau_end"])
    raw = {k: checkpoint[k] for k in required if k != "object_id"}
    expected = hashlib.blake2b(CHECKPOINT_DOMAIN + _canonical(raw), digest_size=32).hexdigest()
    if expected != checkpoint["object_id"]:
        raise LiminalFileError("checkpoint object identity mismatch")
    if segment is not None:
        verify_liminal_segment(segment)
        if checkpoint["parent_object_id"] != segment["parent_object_id"]:
            raise LiminalFileError("checkpoint parent mismatch")
        if checkpoint["segment_commitment"] != segment["segment_commitment"]:
            raise LiminalFileError("checkpoint segment commitment mismatch")
        if checkpoint["tau_end"] != segment["tau_end"]:
            raise LiminalFileError("checkpoint tau endpoint mismatch")


def checkpoint_bytes(checkpoint: Mapping[str, Any]) -> bytes:
    verify_checkpoint(checkpoint)
    return _canonical(dict(checkpoint))


def checkpoint_from_bytes(raw: bytes | bytearray | memoryview) -> dict[str, Any]:
    try:
        value = json.loads(bytes(raw).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LiminalFileError("invalid checkpoint serialization") from exc
    if not isinstance(value, dict):
        raise LiminalFileError("checkpoint serialization must decode to an object")
    verify_checkpoint(value)
    return value


def recover_committed_chain(
    *,
    genesis_object_id: str,
    records: Sequence[tuple[Mapping[str, Any], Mapping[str, Any] | None]],
) -> dict[str, Any]:
    parent = _hex32(genesis_object_id, "genesis_object_id")
    admitted: list[dict[str, Any]] = []
    for segment, checkpoint in records:
        verify_liminal_segment(segment)
        if segment["parent_object_id"] != parent:
            raise LiminalFileError("liminal lineage parent mismatch")
        if checkpoint is None:
            break
        verify_checkpoint(checkpoint, segment=segment)
        if checkpoint["parent_object_id"] != parent:
            raise LiminalFileError("checkpoint parent mismatch")
        admitted.append(dict(checkpoint))
        parent = str(checkpoint["object_id"])
    return {
        "status": "PASS",
        "head_object_id": parent,
        "admitted_generations": len(admitted),
        "checkpoints": admitted,
    }
