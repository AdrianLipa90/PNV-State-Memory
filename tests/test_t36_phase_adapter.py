import struct

import pytest

from pnv_state_memory.analog_state import checkpoint_record
from pnv_state_memory.t36_phase_adapter import (
    T36PhaseAdapterError,
    canonical_materialize_f64_le_36,
    decode_f64_le_36,
    verify_exact_sample,
)


RECEIPT = "11" * 32
IDENTITY = {"crystal_id": "22" * 32, "boot_epoch": 3}


def raw(values):
    return struct.pack("<36d", *values)


def decode(values, **kw):
    return decode_f64_le_36(
        raw(values),
        source_receipt=kw.pop("source_receipt", RECEIPT),
        observation_generation=kw.pop("observation_generation", "g17"),
        identity_context=kw.pop("identity_context", IDENTITY),
        tick=kw.pop("tick", 17),
        clock_binding=kw.pop("clock_binding", {"f0": {"kind": "RATIONAL", "p": 783, "q": 100}}),
        **kw,
    )


def test_exact_sample_verifies_and_is_288_bytes():
    values = [0.125 * i for i in range(36)]
    r = decode(values)
    assert len(r.raw_bytes) == 288
    assert r.binding["adapter_id"] == "IEEE754_F64_LE_36"
    assert r.binding["fidelity_class"] == "EXACT_SAMPLE"
    verify_exact_sample(r)


def test_semantic_identity_is_independent_from_ieee_signed_zero():
    plus = [0.0] + [0.25 * i for i in range(1, 36)]
    minus = [-0.0] + [0.25 * i for i in range(1, 36)]
    a = decode(plus)
    b = decode(minus)
    assert a.semantic_commitment == b.semantic_commitment
    assert a.realization_id != b.realization_id
    assert a.raw_sha256 != b.raw_sha256


def test_canonical_materialization_recovers_normal_finite_sample():
    values = [(-1.0 + i / 17.0) for i in range(36)]
    r = decode(values)
    assert canonical_materialize_f64_le_36(r.semantic_state) == r.raw_bytes


def test_signed_zero_materializes_canonically_while_exact_sample_remains_attached():
    values = [-0.0] + [0.5] * 35
    r = decode(values)
    materialized = canonical_materialize_f64_le_36(r.semantic_state)
    assert materialized != r.raw_bytes
    assert struct.unpack("<d", materialized[:8])[0] == 0.0
    verify_exact_sample(r)


def test_map_order_does_not_change_semantic_commitment():
    values = [0.01 * i for i in range(36)]
    a = decode(values, identity_context={"crystal_id": "22" * 32, "boot_epoch": 3})
    b = decode(values, identity_context={"boot_epoch": 3, "crystal_id": "22" * 32})
    assert a.semantic_commitment == b.semantic_commitment
    assert a.realization_id == b.realization_id


def test_tick_and_source_evidence_are_semantic():
    values = [0.01 * i for i in range(36)]
    a = decode(values, tick=17)
    b = decode(values, tick=18)
    c = decode(values, source_receipt="33" * 32)
    assert a.semantic_commitment != b.semantic_commitment
    assert a.semantic_commitment != c.semantic_commitment
    assert a.realization_id == b.realization_id == c.realization_id


def test_realization_binding_can_annotate_same_semantic_state():
    values = [0.03 * i for i in range(36)]
    r = decode(values)
    parent = checkpoint_record(
        r.semantic_state,
        parent_object_id=None,
        transition_class="STATE_EVOLUTION",
        checkpoint_evidence={"event": "T36_SAMPLE"},
    )
    child = checkpoint_record(
        r.semantic_state,
        parent_object_id=parent["object_id"],
        transition_class="EVIDENCE_ANNOTATION",
        checkpoint_evidence={"event": "REALIZATION_BOUND"},
        realization_bindings=[r.binding],
    )
    assert parent["semantic_commitment"] == child["semantic_commitment"]
    assert parent["object_id"] != child["object_id"]


def test_tampered_exact_sample_fails_verification():
    values = [0.02 * i for i in range(36)]
    r = decode(values)
    bad = type(r)(
        semantic_state=r.semantic_state,
        semantic_commitment=r.semantic_commitment,
        realization_id=r.realization_id,
        raw_sha256=r.raw_sha256,
        raw_bytes=bytes([r.raw_bytes[0] ^ 1]) + r.raw_bytes[1:],
        binding=r.binding,
    )
    with pytest.raises(T36PhaseAdapterError):
        verify_exact_sample(bad)


def test_wrong_size_and_nonfinite_fail_closed():
    with pytest.raises(T36PhaseAdapterError):
        decode_f64_le_36(
            b"\x00" * 280,
            source_receipt=RECEIPT,
            observation_generation="g17",
            identity_context=IDENTITY,
        )
    values = [0.0] * 36
    values[7] = float("nan")
    with pytest.raises(T36PhaseAdapterError):
        decode(values)
