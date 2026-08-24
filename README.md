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
- later hardware adapters.

## Core direction

The storage model is intentionally not inode-first and not byte-semantics-first. Binary serialization may exist at the physical media boundary, while the logical persistence unit remains a relational PNV state.

See:

- `docs/ARCHITECTURE.md`
- `docs/EVIDENCE_POLICY.md`
- `docs/ROADMAP.md`
- `spec/PNV_STATE_MEMORY_V0_1.pnv`

## Status

**v0.1 — experimental architecture bootstrap**
