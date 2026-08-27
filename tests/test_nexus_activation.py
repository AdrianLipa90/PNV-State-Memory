import copy
import math

import numpy as np
import pytest

from pnv_state_memory.crystal_lineage import (
    CRYSTAL_GENESIS,
    NEXUS_ACTIVATION,
    CrystalContext,
    checkpoint_with_crystal,
    validate_crystal_transition,
)
from pnv_state_memory.hilbert import HilbertStateSpace
from pnv_state_memory.nexus_activation import (
    NexusActivationError,
    activation_from_checkpoint,
    checkpoint_nexus_activation,
    validate_nexus_activation_checkpoint,
)


def fixture():
    h = HilbertStateSpace(36)
    phi = np.linspace(-0.5, 1.7, 36)
    state = h.state(np.exp(1j * phi) / math.sqrt(36.0), label="phase36")
    ctx = CrystalContext(
        crystal_id="11" * 32,
        configuration_sha256="22" * 32,
        genesis_anchor_commitment="33" * 32,
        boot_epoch=4,
        phase_index=18,
    )
    parent = checkpoint_with_crystal(h, state, ctx, relation=CRYSTAL_GENESIS)
    active = []
    for i in range(16):
        active.append({
            "term_id": f"CLX2-T-{i:03d}",
            "name": f"Term {i}",
            "phase_index": i + 1,
            "coherence": 0.95 - i * 0.001,
            "phase": 0.01 * i,
            "informational_action": 0.001 + i * 1e-5,
            "angular_distance": 0.2 + i * 0.001,
            "semantic_equivalence": False,
            "authority_grant": False,
        })
    nexus = {
        "schema": "BIOOS_IDENTITY_NEXUS_V0_1",
        "status": "ACTIVE_DERIVED_WORKING_STATE",
        "authority_class": "DERIVED_WORKING_STATE",
        "authority_grant": False,
        "semantic_equivalence_grant": False,
        "nexus_generation_id": "44" * 32,
        "nexus_coherence": 0.91,
        "mean_informational_action": 0.00087,
        "crystal": {
            "crystal_id": ctx.crystal_id,
            "configuration_sha256": ctx.configuration_sha256,
            "boot_epoch": ctx.boot_epoch,
            "phase_index": ctx.phase_index,
            "spinor_sheet": ctx.spinor_sheet,
            "source_object_id": parent["object_id"],
        },
        "dictionary": {
            "repository": "AdrianLipa90/The-Consciousness-Dictionary",
            "branch": "feat/t36-identity-nexus-projection",
            "commit": "3aa1651da9735d94d2a9cbffec13203eeeedd502",
            "states": 548,
            "relations": 306,
            "state_sha256": "56d758c54f27323ef7edcf5164d224801f182ec83cda04216953cfaeda135501",
            "relation_sha256": "8484cd1314df4b18c21207b7fe234e71007e5c4c59aaf356cffd4abea0d36e8a",
        },
        "active_terms": active,
    }
    return h, state, ctx, parent, nexus


def test_nexus_activation_checkpoint_preserves_exact_identity_state():
    h, state, ctx, parent, nexus = fixture()
    child = checkpoint_nexus_activation(h, state, parent, nexus)
    assert child["relation"] == NEXUS_ACTIVATION
    assert child["parent_id"] == parent["object_id"]
    assert child["state_id"] == parent["state_id"]
    assert child["object_id"] != parent["object_id"]
    assert validate_crystal_transition(parent, child)
    assert validate_nexus_activation_checkpoint(parent, child)
    binding = activation_from_checkpoint(child)
    assert binding["nexus_generation_id"] == nexus["nexus_generation_id"]
    assert len(binding["active_terms"]) == 16


def test_wrong_source_object_fails_closed():
    h, state, _, parent, nexus = fixture()
    nexus["crystal"]["source_object_id"] = "aa" * 32
    with pytest.raises(NexusActivationError, match="source object"):
        checkpoint_nexus_activation(h, state, parent, nexus)


def test_crystal_phase_mismatch_fails_closed():
    h, state, _, parent, nexus = fixture()
    nexus["crystal"]["phase_index"] += 1
    nexus["crystal"]["spinor_sheet"] ^= 1
    with pytest.raises(NexusActivationError, match="epoch/phase"):
        checkpoint_nexus_activation(h, state, parent, nexus)


def test_more_than_16_active_terms_fails_closed():
    h, state, _, parent, nexus = fixture()
    nexus["active_terms"].append(copy.deepcopy(nexus["active_terms"][0]))
    nexus["active_terms"][-1]["term_id"] = "EXTRA"
    with pytest.raises(NexusActivationError, match="exceeds"):
        checkpoint_nexus_activation(h, state, parent, nexus)


def test_authority_promotion_fails_closed():
    h, state, _, parent, nexus = fixture()
    nexus["active_terms"][0]["authority_grant"] = True
    with pytest.raises(NexusActivationError, match="authority"):
        checkpoint_nexus_activation(h, state, parent, nexus)


def test_binding_tamper_is_detected():
    h, state, _, parent, nexus = fixture()
    child = checkpoint_nexus_activation(h, state, parent, nexus)
    child = copy.deepcopy(child)
    child["metadata"]["nexus_activation"]["nexus_coherence"] = 0.1
    with pytest.raises(NexusActivationError, match="binding hash"):
        activation_from_checkpoint(child)


def test_activation_cannot_annotate_different_hilbert_state():
    h, _, _, parent, nexus = fixture()
    phi = np.linspace(0.2, 2.2, 36)
    other = h.state(np.exp(1j * phi) / math.sqrt(36.0), label="phase36")
    with pytest.raises(NexusActivationError, match="exact parent Hilbert state"):
        checkpoint_nexus_activation(h, other, parent, nexus)
