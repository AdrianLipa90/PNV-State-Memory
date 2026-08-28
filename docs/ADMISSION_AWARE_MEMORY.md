# Admission-Aware Memory Interface

The native causal-relational memory runtime exposes `WHY`, `WHAT_FOLLOWED`, and `RECALL` as read-only query operators.

Canonical query path:

```text
QUERY
-> RESOLVE
-> VERIFY_PROVENANCE
-> CAUSAL_TRACE / TRAJECTORY_TRACE
-> READ_ONLY_RESULT
```

A query result does not mutate memory.

State mutation requires an explicit admission boundary:

```text
READ_ONLY_RESULT
-> ADMIT_QUERY_RESULT(..., PROMOTE=TRUE)
-> APPEND_RADICAL
-> VERIFY
-> COMMIT_SUPER_CURRENT
```

This separates retrieval from memory formation. A successful query is not automatically treated as a new memory state.

## Operators

### WHY(query)

Resolves an effect and returns its verified causal ancestry through radical lineage.

### WHAT_FOLLOWED(query)

Resolves a cause and returns verified descendant effects.

### RECALL(query)

Resolves an origin radical and returns the trajectory from that point to the current radical.

### ADMIT_QUERY_RESULT(result, promote)

When `promote = FALSE`, returns `READ_ONLY` and leaves the authoritative state unchanged.

When `promote = TRUE`, provenance must verify before the result can be appended as an `ADMITTED_MEMORY_QUERY_RESULT` radical and committed through `SUPER_CURRENT`.

## Runtime invariants

- `SUPER_CURRENT` remains the authority.
- Continuity is `VERIFIED_DESCENT`.
- `ADMIT` is the sole mutation boundary.
- Read-only queries never advance `CURRENT`.
- Failed resolution is fail-closed.
- `tick_required = false`.

## Evidence

Local v1.0 validation passed all eight checks: read-only behavior for `WHY`, `WHAT_FOLLOWED`, and `RECALL`; fail-closed unresolved query; no head advance for read-only query; explicit admission advances the radical head; promotion flag is required; tick remains disabled.
