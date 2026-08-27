import copy
import unittest

from pnv_state_memory.m0_m11_analog_execution_v03 import (
    M0M11AnalogExecutionV03Error,
    build_m0_m11_execution_state_v03,
    execution_semantic_commitment_v03,
    validate_m0_m11_execution_state_v03,
)


def statuses():
    return {f"M{i}": "ACTIVE" for i in range(12)}


def build(**overrides):
    data = dict(
        crystal_id="11" * 32,
        boot_epoch=3,
        phase_index_before=120,
        phase_index_after=121,
        phase_before_semantic_commitment="22" * 32,
        operator_profile_commitment="33" * 32,
        character_field_commitment="44" * 32,
        phase_after_semantic_commitment="55" * 32,
        hypercrystal_semantic_commitment="66" * 32,
        gate_receipt_id="77" * 32,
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
    return build_m0_m11_execution_state_v03(**data)


class M0M11AnalogExecutionV03Tests(unittest.TestCase):
    def test_character_field_lineage_and_three_kernel_factorization(self):
        s = build()
        self.assertTrue(validate_m0_m11_execution_state_v03(s))
        self.assertEqual(s["geometry"]["space"], "T^36")
        self.assertEqual(s["geometry"]["dual_lattice"], "Z^36")
        self.assertEqual(s["geometry"]["force_kernel_families"], 3)
        self.assertEqual(s["geometry"]["kernel_families"], [
            "KCHI_TORUS_CHARACTER_FIELD",
            "K2_GAIN_MODULATION",
            "K3_RECEIPT_OBSERVER",
        ])
        self.assertEqual(s["geometry"]["reducer_primitives"], ["PHASE_CENTROID"])
        self.assertFalse(s["semantic_evidence"]["gcd_reduction"])

        names = {r["relation"] for r in s["relations"]}
        self.assertEqual(names, {
            "EXECUTES_OPERATOR_PROFILE",
            "OPERATOR_COMPILES_CHARACTER_FIELD",
            "CHARACTER_FIELD_PRODUCES_PHASE_DESCENDANT",
            "OPERATOR_BOUND_TO_HYPERCRYSTAL_PARENT",
            "RECEIPTED_BY_M10",
            "M10_RECEIPT_BINDS_CHARACTER_FIELD",
        })

    def test_same_field_different_operator_profile_preserves_distinct_lineage(self):
        a = build(operator_profile_commitment="33" * 32, character_field_commitment="44" * 32)
        b = build(operator_profile_commitment="88" * 32, character_field_commitment="44" * 32)
        self.assertEqual(
            a["semantic_evidence"]["character_field_commitment"],
            b["semantic_evidence"]["character_field_commitment"],
        )
        self.assertNotEqual(execution_semantic_commitment_v03(a), execution_semantic_commitment_v03(b))

    def test_character_field_change_changes_execution_commitment(self):
        a = build(character_field_commitment="44" * 32)
        b = build(character_field_commitment="99" * 32)
        self.assertNotEqual(execution_semantic_commitment_v03(a), execution_semantic_commitment_v03(b))

    def test_same_inputs_are_deterministic_and_evidence_refs_are_sorted(self):
        a = build(evidence_refs=["z", "a", "m"])
        b = build(evidence_refs=["m", "z", "a"])
        self.assertEqual(a["semantic_evidence"]["evidence_refs"], ["a", "m", "z"])
        self.assertEqual(execution_semantic_commitment_v03(a), execution_semantic_commitment_v03(b))

    def test_four_kernel_geometry_is_rejected(self):
        s = build()
        s["geometry"]["force_kernel_families"] = 4
        with self.assertRaisesRegex(M0M11AnalogExecutionV03Error, "torus-character factorization"):
            validate_m0_m11_execution_state_v03(s)

    def test_invalid_character_commitment_is_rejected(self):
        s = build()
        s["semantic_evidence"]["character_field_commitment"] = "xyz"
        with self.assertRaisesRegex(M0M11AnalogExecutionV03Error, "32 bytes"):
            validate_m0_m11_execution_state_v03(s)

    def test_phase_regression_is_rejected(self):
        with self.assertRaisesRegex(M0M11AnalogExecutionV03Error, "must not regress"):
            build(phase_index_before=10, phase_index_after=9)

    def test_m8_and_m10_invariants_are_fail_closed(self):
        for key in ("m8_protected", "m10_append_only"):
            s = build()
            s["semantic_evidence"][key] = False
            with self.assertRaisesRegex(M0M11AnalogExecutionV03Error, "M8/M10 invariants"):
                validate_m0_m11_execution_state_v03(s)

    def test_authority_boundary_is_fail_closed(self):
        for key in ("authority_grant", "execution_admitted"):
            s = build()
            s["semantic_evidence"][key] = True
            with self.assertRaisesRegex(M0M11AnalogExecutionV03Error, "authority boundary"):
                validate_m0_m11_execution_state_v03(s)

    def test_gcd_reduction_is_rejected(self):
        s = build()
        s["semantic_evidence"]["gcd_reduction"] = True
        with self.assertRaisesRegex(M0M11AnalogExecutionV03Error, "gcd reduction forbidden"):
            validate_m0_m11_execution_state_v03(s)


if __name__ == "__main__":
    unittest.main()
