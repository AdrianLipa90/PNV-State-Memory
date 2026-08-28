import copy
import unittest

from pnv_state_memory.m0_m11_analog_execution import (
    M0M11AnalogExecutionError,
    build_m0_m11_execution_state,
    execution_semantic_commitment,
    validate_m0_m11_execution_state,
)


def statuses():
    return {f"M{i}": "ACTIVE" for i in range(12)}


def state(**overrides):
    data = dict(
        crystal_id="11" * 32,
        boot_epoch=2,
        phase_index_before=100,
        phase_index_after=101,
        phase_before_semantic_commitment="22" * 32,
        phase_after_semantic_commitment="33" * 32,
        hypercrystal_semantic_commitment="44" * 32,
        gate_receipt_id="55" * 32,
        layer_status=statuses(),
        dt_used="0.001",
        stability_bound="12.5",
        closure="0.72",
        affect_multiplier="1.1",
        m4_admission="0.8",
        no_go="0",
        evidence_refs=["z", "a"],
    )
    data.update(overrides)
    return build_m0_m11_execution_state(**data)


class M0M11AnalogExecutionTests(unittest.TestCase):
    def test_state_is_valid_and_deterministic(self):
        a = state()
        b = state(evidence_refs=["a", "z"])
        self.assertTrue(validate_m0_m11_execution_state(a))
        self.assertEqual(execution_semantic_commitment(a), execution_semantic_commitment(b))

    def test_state_is_whole_lane_t36_not_coordinate_mapping(self):
        s = state()
        self.assertEqual(s["geometry"]["dimension"], 36)
        self.assertEqual(s["geometry"]["operator_fields"], 12)
        self.assertTrue(s["geometry"]["whole_semantic_lanes"])
        self.assertFalse(s["geometry"]["coordinate_position_mapping"])

    def test_exact_m0_m11_status_set_required(self):
        bad = statuses()
        bad.pop("M7")
        with self.assertRaisesRegex(M0M11AnalogExecutionError, "exactly M0-M11"):
            state(layer_status=bad)

    def test_phase_index_regression_rejected(self):
        with self.assertRaisesRegex(M0M11AnalogExecutionError, "must not regress"):
            state(phase_index_before=10, phase_index_after=9)

    def test_tamper_of_protected_invariants_is_detected(self):
        s = state()
        s["semantic_evidence"]["m8_protected"] = False
        with self.assertRaisesRegex(M0M11AnalogExecutionError, "M8/M10"):
            validate_m0_m11_execution_state(s)


if __name__ == "__main__":
    unittest.main()
