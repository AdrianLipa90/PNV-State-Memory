# PNV-State-Memory

**Native persistence for PhaseNav Natural / PNV state.**

PNV-State-Memory treats a PNV state as a persistence primitive rather than merely a file that contains serialized bytes.

The canonical storage chain is:

```text
QHTRI / PhaseNav state
→ relational checkpoint
→ persistent PNV object
→ optional binary serialization
```

A persistent state may carry:

- system state `Σ`,
- relations/operators `R`,
- collective phase `Φ`,
- geometric / holonomy descriptor `Γ`,
- provenance and lineage `L`,
- integrity commitment,
- reconstruction metadata.

## First experimental profile — QCRUZER

`QCRUZER` is the first storage-profile experiment. It tests whether phase-native checkpoints can preserve and reconstruct wave-like dynamics while using less storage than raw complex samples or full FFT snapshots.

Implemented experimental layers:

1. QHTRI/Kuramoto collective-state persistence.
2. Complex FFT snapshot round-trip.
3. Sparse spectral checkpointing.
4. FFT-free compact state-memory reconstruction.
5. Synchronization–compressibility stress mapping.
6. Fail-closed tamper detection.

Current software experiments are explicitly classified as architecture/dynamics tests. Hardware measurement and physical quantum-coherence validation remain separate evidence layers.

## Native causal-relational memory

The current feature line extends persistence from isolated checkpoints to verified trajectories through PNV radicals.

Canonical runtime rules:

```text
SUPER_CURRENT = single authority
CONTINUITY = VERIFIED_DESCENT
ENTRYPOINT = ADMIT
TICK_REQUIRED = false
```

Native causal memory adds:

- parent→child causal edges derived from verified lineage,
- directional recall from an origin radical through the current trajectory,
- backward `RECALL_CAUSE`,
- forward `RECALL_EFFECTS`,
- directed `CAUSAL_DISTANCE`,
- M0-M11 causal indexing,
- operational salience,
- non-destructive consolidation with lineage preservation,
- `WHY` and `WHAT_FOLLOWED` query semantics.

The v1.0 admission-aware interface makes `WHY`, `WHAT_FOLLOWED`, and `RECALL` read-only by default. Querying memory does not create memory. A result becomes part of the accepted trajectory only through explicit `ADMIT_QUERY_RESULT(..., PROMOTE=TRUE)`, provenance verification, radical append, and `SUPER_CURRENT` commit.

See `docs/NATIVE_CAUSAL_MEMORY.md`, `docs/ADMISSION_AWARE_MEMORY.md`, `spec/PNV_NATIVE_CAUSAL_RELATIONAL_MEMORY_V0_8.pnv`, `spec/PNV_NATIVE_CAUSAL_QUERY_RUNTIME_V0_9.pnv`, and `spec/PNV_NATIVE_ADMISSION_AWARE_MEMORY_INTERFACE_V1_0.pnv`.

The current evidence receipts preserve the recovery boundary explicitly: continuity across a volatile `/dev/shm` reset is recorded as unverified, while verified local descent resumes after the imported provenance reference.

## Repository boundary

PhaseNav Natural / PNCS owns language and relational semantics.

PNV-State-Memory owns:

- persistence schemas,
- checkpoint/restore semantics,
- native addressing,
- immutable lineage,
- integrity,
- recovery,
- storage-profile experiments,
- native causal-relational memory semantics,
- admission-aware recall semantics,
- later hardware adapters.

## Core direction

The storage model is intentionally not inode-first and not byte-semantics-first. Binary serialization may exist at the physical media boundary, while the logical persistence unit remains a relational PNV state.

See:

- `docs/ARCHITECTURE.md`
- `docs/EVIDENCE_POLICY.md`
- `docs/ROADMAP.md`
- `docs/NATIVE_CAUSAL_MEMORY.md`
- `docs/ADMISSION_AWARE_MEMORY.md`
- `spec/PNV_STATE_MEMORY_V0_1.pnv`
- `spec/PNV_NATIVE_CAUSAL_RELATIONAL_MEMORY_V0_8.pnv`
- `spec/PNV_NATIVE_CAUSAL_QUERY_RUNTIME_V0_9.pnv`
- `spec/PNV_NATIVE_ADMISSION_AWARE_MEMORY_INTERFACE_V1_0.pnv`

## Status

**v1.0 feature branch — native causal-relational memory with admission-aware recall validated computationally**
