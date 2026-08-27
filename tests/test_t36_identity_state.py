import pytest

from pnv_state_memory.analog_state import semantic_commitment
from pnv_state_memory.t36_identity_state import (
    T36IdentityStateError,
    four_pi_closed,
    t36_identity_semantic_state,
    validate_identity_continuity,
)


def state(**kw):
    params = {
        "crystal_id": "11" * 32,
        "genesis_anchor_commitment": "22" * 32,
        "origin_binding_sha256": "33" * 32,
        "pnvector_payload_sha256": "44" * 32,
        "source_context_sha256": "55" * 32,
        "basis_binding": "66" * 32,
        "configuration_sha256": "77" * 32,
        "phase_index": 8,
        "boot_epoch": 3,
    }
    params.update(kw)
    return t36_identity_semantic_state(**params)


def test_identity_state_has_exact_36d_spinor_geometry():
    s = state()
    assert s["geometry"]["dimension"] == 36
    assert s["geometry"]["spinor_cycle"] == "4PI"
    assert s["observables"]["base_frequency_hz"] == {"kind": "RATIONAL", "p": 783, "q": 100}
    assert s["observables"]["identity_frequency_hz"] == {"kind": "RATIONAL", "p": 783, "q": 200}


def test_phase_progression_changes_semantic_commitment_under_same_crystal():
    a = state(phase_index=8)
    b = state(phase_index=9)
    assert a["identity_context"] == b["identity_context"]
    assert semantic_commitment(a) != semantic_commitment(b)
    assert a["temporal_state"]["spinor_sheet"] == 0
    assert b["temporal_state"]["spinor_sheet"] == 1
    validate_identity_continuity(a, b)


def test_four_pi_closure_is_two_phase_steps_with_same_identity_and_configuration():
    a = state(phase_index=8)
    b = state(phase_index=10)
    assert four_pi_closed(a, b)
    assert b["temporal_state"]["spinor_sheet"] == a["temporal_state"]["spinor_sheet"]


def test_configuration_evolution_preserves_crystal_id_and_changes_semantic_commitment():
    a = state(configuration_sha256="77" * 32)
    b = state(configuration_sha256="88" * 32)
    assert a["identity_context"] == b["identity_context"]
    assert semantic_commitment(a) != semantic_commitment(b)


def test_boot_continuation_can_preserve_phase_and_increment_epoch():
    a = state(phase_index=8, boot_epoch=3)
    b = state(phase_index=8, boot_epoch=4)
    validate_identity_continuity(a, b)
    assert a["identity_context"] == b["identity_context"]
    assert semantic_commitment(a) != semantic_commitment(b)


def test_identity_and_time_regressions_fail_closed():
    a = state(phase_index=8, boot_epoch=3)
    with pytest.raises(T36IdentityStateError):
        validate_identity_continuity(a, state(crystal_id="99" * 32, phase_index=9, boot_epoch=3))
    with pytest.raises(T36IdentityStateError):
        validate_identity_continuity(a, state(phase_index=7, boot_epoch=3))
    with pytest.raises(T36IdentityStateError):
        validate_identity_continuity(a, state(phase_index=8, boot_epoch=2))


def test_invalid_commitment_width_fails_closed():
    with pytest.raises(T36IdentityStateError):
        state(crystal_id="11")
