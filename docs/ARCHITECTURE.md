# PNV-State-Memory Architecture v0.1

## Persistence primitive

The native persisted unit is a relational state object:

```text
P_n = (Sigma_n, R_n, Phi_n, Gamma_n, L_n, I_n)
```

where:

- `Sigma_n` — system state;
- `R_n` — relation/operator set;
- `Phi_n` — phase state;
- `Gamma_n` — geometric / holonomy descriptor;
- `L_n` — immutable lineage;
- `I_n` — integrity commitment.

## Canonical path

```text
QHTRI / PhaseNav runtime
        |
        v
  PNV SNAPSHOT
        |
        v
RELATIONAL CHECKPOINT
        |
        v
NATIVE PERSISTENCE OBJECT
        |
        +--> RESTORE / RECONSTRUCT
        |
        +--> OPTIONAL BINARY MEDIA ADAPTER
```

The logical model does not require inode semantics. A physical backend may still serialize objects into bytes for NAND, SSD, files, network transport, or other media.

## Addressing

Initial experimental addressing binds phase-state class and lineage commitment rather than relying only on mutable block positions.

Target form:

```text
ADDRESS = DOMAIN || PHASE_CLASS || LINEAGE_COMMITMENT || OBJECT_ID
```

Collision handling must be explicit and fail closed.

## Checkpoint semantics

A checkpoint is immutable. Updating a state creates a new descendant object:

```text
P_0 -> P_1 -> P_2 -> ...
```

The previous object remains addressable by lineage.

## QCRUZER profile

QCRUZER is the first experimental profile for wave/state persistence. It currently evaluates:

- collective Kuramoto/QHTRI state recording;
- wave snapshots;
- sparse checkpointing;
- FFT-free state descriptors;
- reconstruction quality;
- synchronization versus state-description complexity;
- tamper rejection.

## Runtime boundary

Operational 36D PhaseNav tooling is expected to traverse the live `/dev/shm/ciel_noema` surface. Persistent repository artifacts are specifications, evidence, provenance, and recovery inputs rather than runtime substitutes.
