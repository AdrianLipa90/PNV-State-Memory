import copy

import pytest

from pnv_state_memory.analog_state import (
    AnalogStateError,
    checkpoint_record,
    exact_rational,
    observed_scalar,
    phase_rational_turns,
    realization_binding,
    semantic_commitment,
    semantic_normal_form,
    validate_annotation,
)


ZERO32 = "00" * 32
ONE32 = "11" * 32


def base_state():
    return {
        "domain": "T36_IDENTITY",
        "identity_context": {
            "crystal_id": ONE32,
            "configuration": ZERO32,
        },
        "observables": {
            "f0_hz": exact_rational(783, 100),
            "phase0": phase_rational_turns(1, 4),
        },
        "relations": [
            {"type": "BINDS", "source": "crystal", "target": "phase0"},
            {"type": "DERIVES_FROM", "source": "phase0", "target": "f0"},
        ],
        "geometry": {"dimension": 36, "phase_domain": "T36"},
        "temporal_state": {"boot_epoch": 2, "phase_index": 7},
        "semantic_evidence": {"source_receipt": ONE32},
    }


def test_rational_normalization_is_exact():
    assert exact_rational(2, 4) == exact_rational(1, 2)
    assert exact_rational(-2, -4) == exact_rational(1, 2)


def test_map_and_relation_order_do_not_change_commitment():
    a = base_state()
    b = copy.deepcopy(a)
    b["relations"] = list(reversed(b["relations"]))
    b["observables"] = {"phase0": b["observables"]["phase0"], "f0_hz": b["observables"]["f0_hz"]}
    assert semantic_commitment(a) == semantic_commitment(b)


def test_native_semantic_float_requires_explicit_observation_model():
    s = base_state()
    s["observables"]["raw"] = 0.125
    with pytest.raises(AnalogStateError, match="explicit numeric provenance"):
        semantic_commitment(s)


def test_observed_scalar_is_explicit_and_deterministic():
    x = observed_scalar(
        "phase",
        "rad",
        "0.125000",
        "0.0010",
        source_receipt=ONE32,
        observation_generation="g7",
    )
    y = observed_scalar(
        "phase",
        "rad",
        "0.125",
        "0.001",
        source_receipt=ONE32,
        observation_generation="g7",
    )
    assert x == y


def test_realization_annotation_preserves_semantic_commitment():
    s = base_state()
    parent = checkpoint_record(
        s,
        parent_object_id=None,
        transition_class="STATE_EVOLUTION",
        checkpoint_evidence={"event": "GENESIS"},
    )
    binding = realization_binding(
        adapter_id="T36I_BINARY_V0_1",
        fidelity_class="EXACT_SEMANTIC",
        realization_id="t36i:abc",
        destination="PNROM",
        source_semantic_commitment=parent["semantic_commitment"],
        evidence_ref="receipt:t36i",
    )
    child = checkpoint_record(
        s,
        parent_object_id=parent["object_id"],
        transition_class="EVIDENCE_ANNOTATION",
        checkpoint_evidence={"event": "REALIZATION_BOUND"},
        realization_bindings=[binding],
    )
    assert child["semantic_commitment"] == parent["semantic_commitment"]
    assert child["object_id"] != parent["object_id"]
    validate_annotation(parent, child)


def test_state_evolution_changes_semantic_commitment():
    a = base_state()
    b = copy.deepcopy(a)
    b["temporal_state"]["phase_index"] = 8
    assert semantic_commitment(a) != semantic_commitment(b)


def test_checkpoint_evidence_changes_checkpoint_identity_only():
    s = base_state()
    a = checkpoint_record(s, parent_object_id=None, transition_class="STATE_EVOLUTION", checkpoint_evidence={"audit": 1})
    b = checkpoint_record(s, parent_object_id=None, transition_class="STATE_EVOLUTION", checkpoint_evidence={"audit": 2})
    assert a["semantic_commitment"] == b["semantic_commitment"]
    assert a["object_id"] != b["object_id"]


def test_semantic_normal_form_excludes_realization_layer():
    s = base_state()
    normal = semantic_normal_form(s)
    assert "realization_bindings" not in normal
    assert normal["schema"] == "PN-ANALOG-STATE/0.1"
