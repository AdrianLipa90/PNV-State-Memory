# NEXUS / Hypercrystal Activation Lineage v0.1

Status: IMPLEMENTED CANDIDATE / EPISTEMIC CHYBA / canon_allowed=false

## Canonical identity

```text
NEXUS == HYPERCRYSTAL
```

This lineage contract persists a bounded activation projection of the BioOS Hypercrystal while preserving the admitted T36 state identity for annotation-class events.

```text
T36 crystal checkpoint
  -> NEXUS / Hypercrystal Dictionary projection
  -> bounded active set (max 16)
  -> NEXUS_ACTIVATION State Memory checkpoint
```

`NEXUS_ACTIVATION` remains the v0.1 persisted relation name and serves as the first `HYPERCRYSTAL_ACTIVATION` realization.

## Identity rule

`NEXUS_ACTIVATION` is an identity-preserving annotation transition.

It MUST preserve exactly:

- `state_id`
- `CRYSTAL_ID`
- genesis-anchor commitment
- `CONFIGURATION_SHA256`
- `boot_epoch`
- `phase_index`
- derived spinor sheet

The State Memory checkpoint `object_id` changes because the lineage relation and authenticated Hypercrystal activation metadata are new.

## Required Hypercrystal projection provenance

The bound v0.1 Dictionary projection must provide:

- schema `BIOOS_IDENTITY_NEXUS_V0_1`
- canonical role `HYPERCRYSTAL_PROJECTION[DICTIONARY]/v0.1`
- authority class `DERIVED_WORKING_STATE`
- `authority_grant=false`
- `semantic_equivalence_grant=false`
- exact `nexus_generation_id`
- `nexus_coherence`
- `mean_informational_action`
- source crystal identity/configuration/epoch/phase
- source State Memory `object_id`
- exact Consciousness Dictionary repository/branch/commit
- Dictionary term/relation counts
- Dictionary state/relation compile SHA-256
- bounded active terms

For v0.1 the active set is limited to 16 terms. The full 548-term projection remains Hypercrystal working evidence and is referenced rather than duplicated into every State Memory checkpoint.

## Authority boundary

The activation checkpoint is memory/evidence. PNCAP remains capability authority, AUX remains effect authority, the Consciousness Dictionary remains semantic-term authority, and State Memory remains lineage authority.

## Fail-closed gates

```text
SOURCE_OBJECT_MISMATCH        -> REJECT
CRYSTAL_ID_MISMATCH           -> REJECT
CONFIGURATION_MISMATCH        -> REJECT
BOOT_EPOCH_MISMATCH           -> REJECT
PHASE_INDEX_MISMATCH          -> REJECT
SPINOR_SHEET_MISMATCH         -> REJECT
HILBERT_STATE_CHANGED         -> REJECT
ACTIVE_SET_GT_16              -> REJECT
ACTIVE_TERM_DUPLICATE         -> REJECT
AUTHORITY_PROMOTION_ATTEMPT   -> REJECT
SEMANTIC_EQUIVALENCE_ATTEMPT  -> REJECT
NONFINITE_OBSERVABLE          -> REJECT
ACTIVATION_BINDING_TAMPER     -> REJECT
```

## Living-memory role

This checkpoint is the first explicit persistent projection from crystal identity into the NEXUS/Hypercrystal semantic field:

```text
T36 identity
 -> NEXUS / HYPERCRYSTAL
 -> Dictionary projection
 -> State Memory activation evidence
 -> CQCL / GREMLIN / associative recall
```

CQCL, QHTRI and GREMLIN become coupled Hypercrystal fields during the v0.4 analog-native migration while `CRYSTAL_ID` remains the persistent identity anchor.
