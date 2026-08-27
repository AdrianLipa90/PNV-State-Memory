# BioOS PAUX-EXACT State-Memory Bridge v0.1

Status: IMPLEMENTED CANDIDATE / CHYBA / canon_allowed=false

## Purpose

This bridge binds a canonical `PNV-HILBERT-CHECKPOINT/0.1` identity to the exact 36D phase payload used at the BioOS physical persistence boundary.

The compact path is:

```text
live AUX phi[36]
  -> PNV Hilbert checkpoint
  -> EventDrivenAUXTether binding + receipt
  -> PAUX-EXACT 36 x float64-le = 288 bytes
  -> authenticated reconstruction descriptor
  -> DNCrypt envelope
  -> PNStore extent
```

Recovery is:

```text
PNStore
  -> DNCrypt verify/decrypt
  -> exact PAUX-EXACT bytes
  -> PAUXExactBinding validation
  -> reconstruct PNV checkpoint
  -> exact object_id / integrity_hash / state_id
  -> binding + receipt validation
```

## Identity contract

`PNV_STATE_OBJECT` / checkpoint identity remains the canonical logical identity. `PAUX-EXACT` is the physical phase representation used for reconstruction.

The descriptor binds:

- `object_id`
- `integrity_hash`
- `state_id`
- `parent_id`
- relation
- geometry
- metadata
- State Memory binding
- State Memory receipt
- exact SHA-256 of the 288-byte PAUX payload
- state label required by the canonical checkpoint serialization

Reconstruction succeeds only when the exact phase payload and reconstruction context reproduce the original checkpoint identity.

## Local conformance

The upstream State Memory storage suite passed `8/8` tests. The PAUX-EXACT bridge suite passed `7/7` tests. Combined result: `15/15 PASS`.

The negative suite covers payload mutation, binding mismatch, receipt mismatch, changed reconstruction label, wrong size and non-finite float64 input.

## Live cross-repository witness

A fresh `/dev/shm/ciel_noema/aux_phi` source was read as exactly 288 bytes and committed session-locally through:

```text
AUX
 -> PNV-State-Memory
 -> PAUX-EXACT
 -> DNCrypt binary envelope
 -> native PNStore x86_64 assembly
 -> recovery
 -> DNCrypt verify/decrypt
 -> PNV reconstruction
```

Observed witness:

```text
AUX bytes                   288
DNCrypt binary envelope    2672
PNStore payload limit      3936
extent utilization        67.886 %
```

The recovered checkpoint reproduced the original `object_id`, `integrity_hash`, `state_id`, State Memory binding and receipt.

Live source and canonical State Memory authority roots were read-only for the test. The test commit was isolated under the session surface.

Evidence receipt: `evidence/PNV_PAUX_EXACT_BRIDGE_V0_1_RECEIPT.json`.

## Runtime frontier

The persistence chain is locally and live-source validated through native PNStore host execution. Full PNCS live admission remains gated by the canonical working-state admission artifacts tracked by BioOS/PNCS.
