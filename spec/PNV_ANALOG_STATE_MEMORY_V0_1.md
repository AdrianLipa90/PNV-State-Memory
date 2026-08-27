# PNV Analog State Memory v0.1

Status: ARCHITECTURE CANDIDATE / EPISTEMIC CHYBA / canon_allowed=false
Release target: PNV-State-Memory analog-native convergence

## Purpose

This contract moves PNV-State-Memory to an encoding-independent logical state model while preserving the existing immutable checkpoint, lineage, crystal continuity and evidence rules.

The canonical object is a semantic/relational state. Concrete encodings become realization bindings attached to that object.

```text
PN_ANALOG_STATE
 -> semantic commitment
 -> State Memory checkpoint identity
 -> lineage transition
 -> optional realization binding
```

## Core object

```text
PNV_ANALOG_STATE_OBJECT = {
  semantic_schema,
  semantic_commitment,
  identity_context,
  observables,
  relations,
  geometry,
  temporal_state,
  semantic_evidence,
  lineage_parent,
  checkpoint_evidence,
  realization_bindings[]
}
```

`semantic_evidence` participates in the semantic normal form where provenance is part of an observation's meaning. `checkpoint_evidence` records later receipts, audits and annotations while preserving the semantic commitment. `realization_bindings` record materialization and also remain outside the semantic commitment.

## Identity hierarchy

```text
SEMANTIC_COMMITMENT
 -> logical state identity
 -> checkpoint object identity
 -> realization identities
```

A new checkpoint annotation may produce a new checkpoint `object_id` while preserving the same semantic state commitment. This is the same distinction already used by `NEXUS_ACTIVATION`, where checkpoint evidence changes while physical crystal state remains continuous.

## Crystal continuity

The existing crystal relations remain authoritative:

```text
CRYSTAL_GENESIS
CRYSTAL_CHECKPOINT
BOOT_GAP
BOOT_CONTINUATION
NEXUS_ACTIVATION
```

T36 semantic state binds:

```text
CRYSTAL_ID
CONFIGURATION_SHA256
boot_epoch
phase_index
spinor_sheet
phase field / observation provenance
```

`T36I` becomes a realization binding for this semantic identity state.

## Realization binding

A checkpoint may reference zero or more realizations:

```text
REALIZATION_BINDING = {
  adapter_id,
  fidelity_class,
  realization_id,
  destination,
  source_semantic_commitment,
  evidence_ref
}
```

Examples:

```text
IEEE754_F64_LE_36
T36I_BINARY_V0_1
PNVH_BINARY_V0_1
PAUX_EXACT_V0_1
PAUX_C_V0_1
PAUX_R_V0_1
DNCRYPT_BINARY_ENVELOPE_V0_1
PNSTORE_MEDIA_V0_1
```

## Checkpoint semantics

Meaningful state evolution changes the semantic commitment and creates a descendant state checkpoint.

Additional checkpoint evidence about an unchanged semantic state creates an identity-preserving annotation checkpoint with the same semantic commitment and state identity context.

This provides two explicit transition classes:

```text
STATE_EVOLUTION
EVIDENCE_ANNOTATION
```

## Analog-native memory flow

```text
live semantic state
 -> canonical semantic normal form
 -> semantic commitment
 -> State Memory checkpoint
 -> associative/NEXUS/CQCL operations
 -> destination-selected realization when required
```

## Persistence flow

```text
checkpoint
 -> PAUX[MEMORY][A]
 -> selected realization profile
 -> optional DNCrypt
 -> PNStore
```

Recovery reverses the selected realization chain and recomputes the semantic commitment before lineage admission.

## Migration from current PNV_STATE_OBJECT

The current `PNV_STATE_OBJECT` remains a valid v0.1 reference object. Migration proceeds additively:

```text
existing checkpoint
 -> derive semantic normal form
 -> bind semantic commitment
 -> attach existing byte/state carrier as realization evidence
```

Existing object IDs and receipts remain provenance anchors for historical generations.

## First implementation gates

```text
canonical analog-state Python/reference implementation
semantic commitment determinism
map/relation ordering invariance
rational normalization tests
phase-domain normalization tests
checkpoint annotation preserves semantic commitment
state evolution changes semantic commitment
PAUX-EXACT binding roundtrip
T36 crystal lineage regression
NEXUS activation regression
```
