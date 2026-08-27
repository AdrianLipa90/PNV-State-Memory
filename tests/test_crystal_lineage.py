import copy
import hashlib
import math
import numpy as np
import pytest

from pnv_state_memory.hilbert import HilbertStateSpace
from pnv_state_memory.aux_tether import EventDrivenAUXTether
from pnv_state_memory.paux_exact import bind_phase_checkpoint, reconstruct_phase_checkpoint
from pnv_state_memory.crystal_lineage import (
    BOOT_CONTINUATION,
    BOOT_GAP,
    CRYSTAL_CHECKPOINT,
    CRYSTAL_GENESIS,
    CrystalContext,
    CrystalLineageError,
    checkpoint_with_crystal,
    context_from_checkpoint,
    validate_crystal_transition,
)


def state(space: HilbertStateSpace, phase: float = 0.0):
    phi = np.linspace(phase, phase + 1.0, 36)
    return space.state(np.exp(1j * phi) / math.sqrt(36.0), label="phase36")


def ctx(*, boot=0, phase=0, cfg="11" * 32, crystal="22" * 32, anchor="33" * 32):
    return CrystalContext(
        crystal_id=crystal,
        configuration_sha256=cfg,
        genesis_anchor_commitment=anchor,
        boot_epoch=boot,
        phase_index=phase,
    )


def test_genesis_then_checkpoint_preserves_identity():
    h = HilbertStateSpace(36)
    g = checkpoint_with_crystal(h, state(h), ctx(), relation=CRYSTAL_GENESIS)
    c = checkpoint_with_crystal(
        h, state(h, 0.1), ctx(phase=2), relation=CRYSTAL_CHECKPOINT, parent_id=g["object_id"]
    )
    assert validate_crystal_transition(None, g)
    assert validate_crystal_transition(g, c)
    assert context_from_checkpoint(c).crystal_id == context_from_checkpoint(g).crystal_id


def test_boot_gap_increments_epoch_without_hidden_phase():
    h = HilbertStateSpace(36)
    g = checkpoint_with_crystal(h, state(h), ctx(boot=4, phase=19), relation=CRYSTAL_GENESIS)
    gap = checkpoint_with_crystal(
        h, state(h), ctx(boot=5, phase=19), relation=BOOT_GAP, parent_id=g["object_id"]
    )
    assert validate_crystal_transition(g, gap)


def test_boot_continuation_may_rebind_configuration_but_not_state_or_phase():
    h = HilbertStateSpace(36)
    g = checkpoint_with_crystal(h, state(h), ctx(boot=4, phase=19), relation=CRYSTAL_GENESIS)
    gap = checkpoint_with_crystal(
        h, state(h), ctx(boot=5, phase=19), relation=BOOT_GAP, parent_id=g["object_id"]
    )
    cont = checkpoint_with_crystal(
        h,
        state(h),
        ctx(boot=5, phase=19, cfg="44" * 32),
        relation=BOOT_CONTINUATION,
        parent_id=gap["object_id"],
    )
    assert validate_crystal_transition(g, gap)
    assert validate_crystal_transition(gap, cont)
    assert context_from_checkpoint(cont).configuration_sha256 == "44" * 32


def test_boot_gap_rejects_hidden_phase_advance():
    h = HilbertStateSpace(36)
    g = checkpoint_with_crystal(h, state(h), ctx(boot=1, phase=9), relation=CRYSTAL_GENESIS)
    gap = checkpoint_with_crystal(
        h, state(h), ctx(boot=2, phase=10), relation=BOOT_GAP, parent_id=g["object_id"]
    )
    with pytest.raises(CrystalLineageError, match="hidden phase"):
        validate_crystal_transition(g, gap)


def test_crystal_switch_fails_closed():
    h = HilbertStateSpace(36)
    g = checkpoint_with_crystal(h, state(h), ctx(), relation=CRYSTAL_GENESIS)
    c = checkpoint_with_crystal(
        h,
        state(h, 0.1),
        ctx(phase=2, crystal="aa" * 32),
        relation=CRYSTAL_CHECKPOINT,
        parent_id=g["object_id"],
    )
    with pytest.raises(CrystalLineageError, match="CRYSTAL_ID"):
        validate_crystal_transition(g, c)


def test_same_boot_configuration_change_requires_continuation():
    h = HilbertStateSpace(36)
    g = checkpoint_with_crystal(h, state(h), ctx(), relation=CRYSTAL_GENESIS)
    c = checkpoint_with_crystal(
        h,
        state(h, 0.1),
        ctx(phase=2, cfg="44" * 32),
        relation=CRYSTAL_CHECKPOINT,
        parent_id=g["object_id"],
    )
    with pytest.raises(CrystalLineageError, match="BOOT_CONTINUATION"):
        validate_crystal_transition(g, c)


def test_spinor_sheet_is_derived_from_phase_index():
    assert ctx(phase=10).spinor_sheet == 0
    assert ctx(phase=11).spinor_sheet == 1


def test_crystal_context_survives_paux_exact_roundtrip():
    phi = np.linspace(-0.7, 1.9, 36, dtype="<f8")
    raw = phi.tobytes()
    h = HilbertStateSpace(36)
    s = h.state(np.exp(1j * phi) / math.sqrt(36.0), label="phase36")
    crystal = ctx(boot=3, phase=18)
    checkpoint = checkpoint_with_crystal(
        h,
        s,
        crystal,
        relation=CRYSTAL_GENESIS,
        metadata={"aux_sha256": hashlib.sha256(raw).hexdigest()},
    )
    tether = EventDrivenAUXTether()
    binding = tether.commit(checkpoint)
    receipt = copy.deepcopy(tether._receipts[binding.receipt_hash])
    descriptor = bind_phase_checkpoint(
        raw,
        checkpoint,
        binding.as_dict(),
        receipt,
        state_label="phase36",
    )
    restored = reconstruct_phase_checkpoint(raw, descriptor)
    assert restored == checkpoint
    assert context_from_checkpoint(restored) == crystal
