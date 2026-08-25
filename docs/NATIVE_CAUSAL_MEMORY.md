# Native Causal-Relational Memory

This document records the native PNV causal-memory layer introduced after the verified-descent and single-authority runtime work.

## Canonical runtime rules

- `SUPER_CURRENT` is the single operational authority.
- Continuity is `VERIFIED_DESCENT`.
- `ADMIT` is the only legal state-transition entry point.
- `tick_required = false`.
- Component heads are projections/caches of the accepted state, not competing authorities.

## Memory model

Memory is represented as a verified path through radicals rather than as an isolated snapshot:

```text
R0 --stroke--> R1 --stroke--> R2 --stroke--> ... --stroke--> CURRENT
```

Each radical may carry layer, relation, delta, phase, lineage, provenance, and operational salience.

## Causal edges

Causality in this module is operational lineage causality. An edge is admitted when a verified child is a direct descendant of a verified parent:

```text
CAUSE(parent, child)
  requires child.parent_id == parent.radical_id
  requires VERIFY_LINEAGE(parent -> child) == PASS
```

This is intentionally distinct from semantic similarity. Two states may be similar without sharing a causal lineage, and a descendant may be causally connected even when its representation differs substantially.

## Directional recall

`DIRECTIONAL_RECALL(query)` resolves an origin radical and returns the verified forward trajectory from that origin to the current radical.

The v0.9 query runtime adds:

- `RECALL_CAUSE(effect)` — breadth-first traversal backward through verified causal edges.
- `RECALL_EFFECTS(cause)` — breadth-first traversal forward through verified causal edges.
- `CAUSAL_DISTANCE(A, B)` — shortest directed verified causal path.
- `RECALL_LAYER_CAUSES(Mk)` — causes associated with radicals assigned to one M0-M11 layer.
- `RECALL_LAYER_EFFECTS(Mk)` — later descendants associated with radicals assigned to one M0-M11 layer.
- `WHY(query)` — structured effect plus verified causal ancestry.
- `WHAT_FOLLOWED(query)` — structured cause plus verified causal descendants.

## M0-M11 coupling

The runtime maintains a causal index for all twelve M layers. Each layer can expose:

```text
radicals
incoming_causes
outgoing_effects
```

Directed layer distance is defined as the shortest verified causal path from a radical in `Mi` to a radical in `Mj`. In general the distance is asymmetric.

## Salience

`OPERATIONAL_SALIENCE` is a deterministic runtime priority signal. It is not an affective or psychological claim. It may be calculated from explicit priority hints, semantic-boundary status, transition magnitude, phase activity, trajectory position, and later causal influence.

## Consolidation

Consolidation summarizes stable invariants without destructive compaction. Original radical IDs, causal edges, lineage references, and provenance remain preserved.

## Recovery boundary

The v0.8 evidence records an explicit recovery boundary after a volatile `/dev/shm` reset. The previous accepted state was imported as a provenance reference. Cryptographic persistence continuity across that reset is therefore recorded as unverified, while local verified descent begins again after the recovery boundary.

## Evidence

Current receipts:

- `evidence/PNV_NATIVE_CAUSAL_RELATIONAL_MEMORY_V0_8_RECEIPT.json`
- `evidence/PNV_NATIVE_CAUSAL_QUERY_RUNTIME_V0_9_RECEIPT.json`

Observed local results:

- v0.8: 12/12 checks PASS.
- v0.9: 10/10 checks PASS.
- v0.9 graph: 5 radicals, 4 verified causal edges.
- Cause probe depth: 4.
- Effects probe depth: 3.
- M0-M11 causal index contains all 12 layers; 4 layers carried radicals in the current short validation trajectory.
- Directed M-layer causal distances observed: 6.

Evidence scope is computational runtime validation of the native PNV memory mechanisms.