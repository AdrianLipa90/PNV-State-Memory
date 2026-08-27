# T36 Crystal Lineage v0.1

Status: IMPLEMENTED CANDIDATE / EPISTEMIC CHYBA / canon_allowed=false

This contract binds PNV-State-Memory checkpoints to one continuing T36 crystal identity while keeping runtime phase progression distinct from persistent checkpoint cadence.

## Crystal context

Every crystal-bound checkpoint carries reserved metadata:

```text
schema                     PNV-T36-CRYSTAL-CONTEXT/0.1
crystal_id                 32-byte hex identity
configuration_sha256       current admitted configuration
Genesis anchor commitment  32-byte hex commitment
boot_epoch                 non-negative integer
phase_index                non-negative integer
spinor_sheet               phase_index & 1
```

`spinor_sheet` is derived and must agree with `phase_index`.

## Relations

```text
CRYSTAL_GENESIS
CRYSTAL_CHECKPOINT
BOOT_GAP
BOOT_CONTINUATION
```

### CRYSTAL_GENESIS

Root only. No parent.

### CRYSTAL_CHECKPOINT

Requires the same:

```text
CRYSTAL_ID
GENESIS_ANCHOR_COMMITMENT
BOOT_EPOCH
CONFIGURATION_SHA256
```

and monotonic:

```text
child.phase_index >= parent.phase_index
```

Configuration changes during one boot epoch are rejected.

### BOOT_GAP

Represents the discontinuity caused by power-off/reboot.

```text
child.boot_epoch = parent.boot_epoch + 1
child.phase_index = parent.phase_index
child.state_id = parent.state_id
child.configuration_sha256 = parent.configuration_sha256
```

No hidden phase evolution is synthesized across the gap.

### BOOT_CONTINUATION

Must descend directly from `BOOT_GAP`.

```text
child.boot_epoch = gap.boot_epoch
child.phase_index = gap.phase_index
child.state_id = gap.state_id
CRYSTAL_ID unchanged
GENESIS_ANCHOR_COMMITMENT unchanged
```

The current configuration may be rebound at this transition under the same crystal identity.

## PAUX binding

Crystal context is ordinary authenticated State Memory metadata and is therefore preserved by the existing `PAUX-EXACT` reconstruction descriptor. No new physical state codec is introduced for identity lineage.

## Local conformance

The combined local suite covering existing storage, PAUX and new crystal lineage passed:

```text
23/23 PASS
```

The suite includes explicit rejection of hidden phase evolution, crystal identity switching, same-boot configuration switching and invalid reboot transitions, plus an exact PAUX reconstruction of the crystal-bound checkpoint.

Exact-branch GitHub Actions workflow: `.github/workflows/t36-crystal-lineage.yml`.

## Evidence boundary

Local behavioral conformance does not constitute device-backed reboot continuity. Persistent recovery through PNStore/device media remains a separate cross-repository gate.
