"""PAUX exact reconstruction of selected Pip occurrence checkpoints.

Immutable synthetic phase samples and exact causal coordinates only.
No live AUX, socket, new storage format or new state-memory implementation.
"""
from dataclasses import replace
import math
import numpy as np
import pytest
from pnv_state_memory import (
    HilbertStateSpace, EventDrivenAUXTether,
    PAUXExactError, bind_phase_checkpoint, reconstruct_phase_checkpoint,
)

# Same phase, same semantic content; distinct causal occurrences.
INDICES = (0, 1, 2**53+1, 2**63+1, 10**100, 10**100+1)


def test_selected_checkpoint_lineage_exact_causal_coordinates():
    phi = np.linspace(-1.25, 2.75, 36, dtype="<f8")
    raw = phi.tobytes()
    assert len(raw) == 288
    h = HilbertStateSpace(36)
    state = h.state(np.exp(1j*phi)/math.sqrt(36.0), label="phase36")
    tether = EventDrivenAUXTether()
    parent = None
    objects = set()
    for epoch, n in enumerate(INDICES):
        # The existing metadata extension slot is used here as a test mapping;
        # not a new persistence schema. Causal index != checkpoint epoch.
        row = {"index": n, "parent": n-1 if n else None,
               "incoming_link": n if n else None,
               "spinor_i_sign": (-1)**(n%2), "theta_pi_units": 2*n,
               "tau_effective": {"numerator": n, "denominator": 2},
               "object_ref": "same-content-fixture"}
        cp = h.checkpoint(state, parent_id=parent, relation="IDENTITY",
                          metadata={"pip_causal": row, "source": "IMMUTABLE_TEST"})
        binding = tether.commit(cp)
        receipt = tether._receipts[binding.receipt_hash]
        desc = bind_phase_checkpoint(raw, cp, binding.as_dict(), receipt,
                                     state_label="phase36")
        restored = reconstruct_phase_checkpoint(raw, desc)
        assert restored == cp
        assert restored["metadata"]["pip_causal"] == row
        assert type(restored["metadata"]["pip_causal"]["index"]) is int
        assert restored["parent_id"] == parent
        assert restored["state_id"] == state.state_id()
        assert cp["object_id"] not in objects
        assert binding.epoch == epoch
        assert tether.verify_freshness(restored)
        assert tether.restore_current() == cp
        if parent is not None:
            assert tether.continuity(parent, cp["object_id"])
        objects.add(cp["object_id"])
        parent = cp["object_id"]
        # The immutable descriptor's causal metadata is bound to the object ID.
        corrupted = replace(desc, metadata={**desc.metadata, "pip_causal": {**row, "index": n+1}})
        with pytest.raises(PAUXExactError, match="reconstructed object_id mismatch"):
            reconstruct_phase_checkpoint(raw, corrupted)
    assert len(objects) == len(INDICES)
