# PNV State Memory — QHTRI Character Lineage v0.3

Status: IMPLEMENTED CANDIDATE LINEAGE / authority_grant=false / execution_admitted=false

## Purpose

Version 0.3 records the semantic lineage introduced by the QHTRI torus-character Gate IR while preserving the v0.2 record format unchanged.

The execution lineage is:

```text
phase_before_semantic_commitment
  -> operator_profile_commitment
  -> character_field_commitment
  -> phase_after_semantic_commitment
  -> M10 gate_receipt_id
```

The operator profile remains bound to the Hypercrystal parent. M10 also binds the character-field commitment carried by the execution.

## Geometry

```text
space                  T^36
dual_lattice           Z^36
dimension              36
operator_fields        12
force_kernel_families  3
execution_model        SUMMED_TORUS_CHARACTER_FIELD
```

The three execution families are:

```text
KCHI_TORUS_CHARACTER_FIELD
K2_GAIN_MODULATION
K3_RECEIPT_OBSERVER
```

`PHASE_CENTROID` is recorded separately as a reducer primitive. Its M3/M7 use prepares character-field parameters and does not create another force family.

## Two commitments

`character_field_commitment` identifies the compiled mathematical character field.

`operator_profile_commitment` identifies the complete semantic/operator profile, including provenance and layer-level meaning.

Two executions may therefore share one mathematical character field while retaining different semantic lineage. State Memory v0.3 keeps both commitments and its own semantic commitment changes if either lineage-bearing identity changes.

## Exact lattice identity

The integer character mode remains exact. GCD reduction is recorded as disabled:

```text
gcd_reduction = false
```

This preserves harmonic order in the dual lattice `Z^36`.

## Authority boundary

The state record preserves:

```text
authority_grant    false
execution_admitted false
m8_protected       true
m10_append_only    true
```

A State Memory record is a lineage/provenance artifact. Promotion or runtime admission remains an explicit external authority action.
