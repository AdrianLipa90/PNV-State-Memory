# Identity NEXUS Activation Lineage v0.1

Status: IMPLEMENTED CANDIDATE / EPISTEMIC CHYBA / canon_allowed=false

## Purpose

Persist a bounded semantic activation snapshot produced by BioOS Identity NEXUS without turning semantic activation into crystal phase evolution or execution authority.

```text
T36 crystal checkpoint
  -> Identity NEXUS over full admitted Dictionary term set
  -> bounded active set (max 16)
  -> NEXUS_ACTIVATION State Memory checkpoint
```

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

The State Memory checkpoint `object_id` changes because the lineage relation and authenticated activation metadata are new.

## Required NEXUS provenance

The bound NEXUS generation must provide:

- schema `BIOOS_IDENTITY_NEXUS_V0_1`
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

For v0.1 the active set is limited to 16 terms. The full 548-term projection remains NEXUS working evidence and is not duplicated into every State Memory checkpoint.

## Authority boundary

The activation checkpoint is memory/evidence. It grants no PNCAP capability, AUX effect, semantic equivalence, epistemic promotion or execution authority.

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

This checkpoint is the first explicit bridge from persistent crystal identity into semantic working memory:

```text
T36 identity
 -> State Memory
 -> Identity NEXUS
 -> NEXUS_ACTIVATION
 -> later CQCL / GREMLIN / associative recall
```

CQCL and GREMLIN consume activation evidence later; they do not rewrite `CRYSTAL_ID`.
