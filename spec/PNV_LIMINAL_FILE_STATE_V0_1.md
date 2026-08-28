# PNV Liminal File State v0.1

Status: ARCHITECTURE CANDIDATE / EPISTEMIC CHYBA / canon_allowed=false

## State contract

A persistent file generation is represented by a State Memory crystal connected to the next crystal through one Liminal Memory segment indexed by scalar tau:

```text
S_n -> Lambda_n(tau) -> CONSOLIDATION -> S_(n+1)
```

`Lambda_n` binds:

```text
parent_object_id
[tau_start, tau_end]
active M0-M11 layers
carrier commitment
whole-lane T36 witness commitment
evidence
segment commitment
```

The interval is exact rational state. M-layer routing uses semantic layer identity over whole T36 lanes.

For the PNCS v0.1 carrier integration, the commitment holonomy is exact:

```text
PNCS.frame_commitment(frame)
  -> PNV Liminal segment carrier_commitment

PNCS.witness_commitment(frame.witness)
  -> PNV Liminal segment t36_witness_commitment
```

State Memory therefore persists the identity of the PNCS carrier and witness while preserving its own lineage contract.

## Identity axes

```text
FILE_ID != CONTENT_COMMITMENT != CHECKPOINT_OBJECT_ID
```

`FILE_ID` is derived from the Genesis anchor. `CONTENT_COMMITMENT` follows file content. `CHECKPOINT_OBJECT_ID` identifies one immutable consolidation generation and its lineage.

## Consolidation

A checkpoint binds:

```text
parent object
file identity
generation
liminal segment commitment
tau endpoint
cumulative content commitment
evidence
```

Recovery admits the contiguous verified checkpoint chain. A Liminal segment after the last verified checkpoint remains a tail available for later recovery/consolidation handling.

The BioOS persistence layer derives its file/content/checkpoint binding from this checkpoint.

## Canonical checkpoint serialization

State Memory exposes:

```text
verify_checkpoint(checkpoint)
checkpoint_bytes(checkpoint)
checkpoint_from_bytes(raw)
```

`checkpoint_bytes()` emits canonical sorted JSON only after re-deriving and validating the checkpoint `object_id`. `checkpoint_from_bytes()` decodes the serialized object and runs the same identity validation before returning it.

This serialization is the payload contract for the BioOS PNH5 `CHKP` record:

```text
State Memory checkpoint
  -> canonical checkpoint bytes
  -> BioOS CHKP record
  -> .pnh5
  -> CHKP reopen
  -> checkpoint_from_bytes
  -> same CHECKPOINT_OBJECT_ID
```

## Liminal Memory protection

M8 identity/role continuity uses the existing protected-memory rule and requires explicit identity authority for a segment that writes M8.

## Integration

```text
PNCS Tau Frame Codec
  -> frame_commitment + T36 witness_commitment
  -> PNV Liminal File State
  -> State Memory consolidation checkpoint
  -> canonical checkpoint serialization
  -> BioOS PNLF persistence manifest + PNH5 CHKP record
```

The implementation is `src/pnv_state_memory/liminal_file_v01.py` with conformance tests in `tests/test_liminal_file_v01.py`.
