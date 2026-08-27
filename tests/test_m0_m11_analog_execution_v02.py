import unittest

from pnv_state_memory.m0_m11_analog_execution_v02 import (
    M0M11AnalogExecutionV02Error,
    build_m0_m11_execution_state_v02,
    execution_semantic_commitment_v02,
    validate_m0_m11_execution_state_v02,
)


def statuses():
    return {f"M{i}": "ACTIVE" for i in range(12)}


def build(**overrides):
    data = dict(
        crystal_id="11" * 32,
        boot_epoch=2,
        phase_index_before=100,
        phase_index_after=100,
        phase_before_semantic_commitment="22" * 32,
        operator_profile_commitment="33" * 32,
        phase_after_semantic_commitment="44" * 32,
        hypercrystal_semantic_commitment="55" * 32,
        gate_receipt_id="66" * 32,
        layer_status=statuses(),
        dt_used="0.001",
        stability_bound="12.5",
        closure="0.72",
        affect_multiplier="1.1",
        m4_admission="0.8",
        no_go="0",
        evidence_refs=["b", "a"],
    )
    data.update(overrides)
    return build_m0_m11_execution_state_v02(**data)


class M0M11AnalogExecutionV02Tests(unittest.TestCase):
    def test_operator_identity_is_in_lineage(self):
        s = build()
        self.assertTrue(validate_m0_m11_execution_state_v02(s))
        self.assertEqual(s["semantic_evidence"]["operator_profile_commitment"], "33" * 32)
        names = {r["relation"] for r in s["relations"]}
        self.assertEqual(names, {
            "EXECUTES_OPERATOR_PROFILE",
            "OPERATOR_PRODUCES_PHASE_DESCENDANT",
            "OPERATOR_BOUND_TO_HYPERCRYSTAL_PARENT",
            "RECEIPTED_BY_M10",
        })

    def test_four_kernel_factorization_is_recorded(self):
        s = build()
        self.assertEqual(s["geometry"]["operator_fields"], 12)
        self.assertEqual(s["geometry"]["operator_kernel_families"], 4)
        self.assertTrue(s["geometry"]["whole_semantic_lanes"])

    def test_operator_change_changes_semantic_commitment(self):
        a = build(operator_profile_commitment="33" * 32)
        b = build(operator_profile_commitment="77" * 32)
        self.assertNotEqual(execution_semantic_commitment_v02(a), execution_semantic_commitment_v02(b))

    def test_phase_clock_may_remain_same_during_integrator_step(self):
        s = build(phase_index_before=200, phase_index_after=200)
        self.assertTrue(validate_m0_m11_execution_state_v02(s))

    def test_phase_index_regression_rejected(self):
        with self.assertRaisesRegex(M0M11AnalogExecutionV02Error, "must not regress"):
            build(phase_index_before=10, phase_index_after=9)


if __name__ == "__main__":
    unittest.main()
