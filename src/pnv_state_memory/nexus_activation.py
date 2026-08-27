from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Any, Mapping, Sequence

from .crystal_lineage import (
    NEXUS_ACTIVATION,
    CrystalContext,
    checkpoint_with_crystal,
    context_from_checkpoint,
    validate_crystal_transition,
)
from .hilbert import HilbertState, HilbertStateSpace


class NexusActivationError(ValueError):
    pass


SCHEMA = "PNV-NEXUS-ACTIVATION/0.1"
MAX_ACTIVE_TERMS = 16


def _hex(value: str, nbytes: int, name: str) -> str:
    v = str(value).lower()
    if len(v) != 2 * nbytes:
        raise NexusActivationError(f"{name} must encode {nbytes} bytes")
    try:
        bytes.fromhex(v)
    except ValueError as exc:
        raise NexusActivationError(f"{name} must be hex") from exc
    return v


def _finite(value: Any, name: str) -> float:
    x = float(value)
    if not math.isfinite(x):
        raise NexusActivationError(f"{name} must be finite")
    return x


def _canonical(value: Mapping[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _active_terms(rows: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    if len(rows) > MAX_ACTIVE_TERMS:
        raise NexusActivationError("active NEXUS set exceeds v0.1 bound")
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for raw in rows:
        term_id = str(raw["term_id"])
        if not term_id or term_id in seen:
            raise NexusActivationError("active term IDs must be non-empty and unique")
        seen.add(term_id)
        coherence = _finite(raw["coherence"], f"{term_id}.coherence")
        if not 0.0 <= coherence <= 1.0:
            raise NexusActivationError(f"{term_id}.coherence outside [0,1]")
        distance = _finite(raw["angular_distance"], f"{term_id}.angular_distance")
        if distance < 0.0:
            raise NexusActivationError(f"{term_id}.angular_distance must be non-negative")
        if bool(raw.get("authority_grant", False)):
            raise NexusActivationError("NEXUS active term attempted authority grant")
        if bool(raw.get("semantic_equivalence", False)):
            raise NexusActivationError("NEXUS active term attempted semantic equivalence")
        out.append({
            "term_id": term_id,
            "name": str(raw.get("name", term_id)),
            "phase_index": int(raw.get("phase_index", 0)),
            "coherence": coherence,
            "phase": _finite(raw["phase"], f"{term_id}.phase"),
            "informational_action": _finite(raw["informational_action"], f"{term_id}.informational_action"),
            "angular_distance": distance,
            "semantic_equivalence": False,
            "authority_grant": False,
        })
    return tuple(out)


@dataclass(frozen=True, slots=True)
class NexusActivationBinding:
    nexus_generation_id: str
    nexus_coherence: float
    mean_informational_action: float
    crystal_id: str
    configuration_sha256: str
    boot_epoch: int
    phase_index: int
    source_object_id: str
    dictionary_repository: str
    dictionary_branch: str
    dictionary_commit: str
    dictionary_states: int
    dictionary_relations: int
    dictionary_state_sha256: str
    dictionary_relation_sha256: str
    active_terms: tuple[dict[str, Any], ...]

    @classmethod
    def from_nexus_generation(
        cls,
        generation: Mapping[str, Any],
        *,
        expected_parent_object_id: str,
        expected_context: CrystalContext,
    ) -> "NexusActivationBinding":
        if generation.get("schema") != "BIOOS_IDENTITY_NEXUS_V0_1":
            raise NexusActivationError("unsupported Identity NEXUS schema")
        if generation.get("authority_class") != "DERIVED_WORKING_STATE":
            raise NexusActivationError("NEXUS must remain DERIVED_WORKING_STATE")
        if generation.get("authority_grant") is not False or generation.get("semantic_equivalence_grant") is not False:
            raise NexusActivationError("NEXUS attempted authority/semantic promotion")

        crystal = generation["crystal"]
        source_object_id = _hex(crystal.get("source_object_id", ""), 32, "source_object_id")
        if source_object_id != _hex(expected_parent_object_id, 32, "expected_parent_object_id"):
            raise NexusActivationError("NEXUS source object does not match State Memory parent")
        if _hex(crystal["crystal_id"], 32, "crystal_id") != expected_context.crystal_id:
            raise NexusActivationError("NEXUS CRYSTAL_ID mismatch")
        if _hex(crystal["configuration_sha256"], 32, "configuration_sha256") != expected_context.configuration_sha256:
            raise NexusActivationError("NEXUS configuration mismatch")
        if int(crystal["boot_epoch"]) != expected_context.boot_epoch or int(crystal["phase_index"]) != expected_context.phase_index:
            raise NexusActivationError("NEXUS epoch/phase mismatch")
        if int(crystal.get("spinor_sheet", expected_context.spinor_sheet)) != expected_context.spinor_sheet:
            raise NexusActivationError("NEXUS spinor sheet mismatch")

        dictionary = generation["dictionary"]
        states = int(dictionary["states"])
        relations = int(dictionary["relations"])
        if states <= 0 or relations < 0:
            raise NexusActivationError("invalid Dictionary counts")

        coherence = _finite(generation["nexus_coherence"], "nexus_coherence")
        if not 0.0 <= coherence <= 1.0:
            raise NexusActivationError("nexus_coherence outside [0,1]")
        active = _active_terms(generation.get("active_terms", ()))

        return cls(
            nexus_generation_id=_hex(generation["nexus_generation_id"], 32, "nexus_generation_id"),
            nexus_coherence=coherence,
            mean_informational_action=_finite(generation["mean_informational_action"], "mean_informational_action"),
            crystal_id=expected_context.crystal_id,
            configuration_sha256=expected_context.configuration_sha256,
            boot_epoch=expected_context.boot_epoch,
            phase_index=expected_context.phase_index,
            source_object_id=source_object_id,
            dictionary_repository=str(dictionary["repository"]),
            dictionary_branch=str(dictionary["branch"]),
            dictionary_commit=_hex(dictionary["commit"], 20, "dictionary_commit"),
            dictionary_states=states,
            dictionary_relations=relations,
            dictionary_state_sha256=_hex(dictionary["state_sha256"], 32, "dictionary_state_sha256"),
            dictionary_relation_sha256=_hex(dictionary["relation_sha256"], 32, "dictionary_relation_sha256"),
            active_terms=active,
        )

    def as_dict(self) -> dict[str, Any]:
        core = {
            "schema": SCHEMA,
            "authority_class": "DERIVED_WORKING_STATE_BINDING",
            "authority_grant": False,
            "semantic_equivalence_grant": False,
            "nexus_generation_id": self.nexus_generation_id,
            "nexus_coherence": self.nexus_coherence,
            "mean_informational_action": self.mean_informational_action,
            "crystal": {
                "crystal_id": self.crystal_id,
                "configuration_sha256": self.configuration_sha256,
                "boot_epoch": self.boot_epoch,
                "phase_index": self.phase_index,
                "spinor_sheet": self.phase_index & 1,
                "source_object_id": self.source_object_id,
            },
            "dictionary": {
                "repository": self.dictionary_repository,
                "branch": self.dictionary_branch,
                "commit": self.dictionary_commit,
                "states": self.dictionary_states,
                "relations": self.dictionary_relations,
                "state_sha256": self.dictionary_state_sha256,
                "relation_sha256": self.dictionary_relation_sha256,
            },
            "active_terms": list(self.active_terms),
        }
        binding_id = hashlib.sha256(b"PNV-NEXUS-ACTIVATION/v0.1\x00" + _canonical(core)).hexdigest()
        return {**core, "activation_binding_id": binding_id}


def checkpoint_nexus_activation(
    space: HilbertStateSpace,
    state: HilbertState,
    parent_checkpoint: Mapping[str, Any],
    nexus_generation: Mapping[str, Any],
) -> dict[str, Any]:
    context = context_from_checkpoint(parent_checkpoint)
    if state.state_id() != parent_checkpoint.get("state_id"):
        raise NexusActivationError("NEXUS activation must annotate the exact parent Hilbert state")
    binding = NexusActivationBinding.from_nexus_generation(
        nexus_generation,
        expected_parent_object_id=str(parent_checkpoint["object_id"]),
        expected_context=context,
    )
    child = checkpoint_with_crystal(
        space,
        state,
        context,
        relation=NEXUS_ACTIVATION,
        parent_id=str(parent_checkpoint["object_id"]),
        metadata={"nexus_activation": binding.as_dict()},
    )
    validate_nexus_activation_checkpoint(parent_checkpoint, child)
    return child


def activation_from_checkpoint(checkpoint: Mapping[str, Any]) -> Mapping[str, Any]:
    try:
        raw = checkpoint["metadata"]["nexus_activation"]
    except (KeyError, TypeError) as exc:
        raise NexusActivationError("checkpoint has no NEXUS activation binding") from exc
    if raw.get("schema") != SCHEMA:
        raise NexusActivationError("unsupported NEXUS activation binding schema")
    core = dict(raw)
    supplied = _hex(core.pop("activation_binding_id"), 32, "activation_binding_id")
    expected = hashlib.sha256(b"PNV-NEXUS-ACTIVATION/v0.1\x00" + _canonical(core)).hexdigest()
    if supplied != expected:
        raise NexusActivationError("NEXUS activation binding hash mismatch")
    if core.get("authority_grant") is not False or core.get("semantic_equivalence_grant") is not False:
        raise NexusActivationError("NEXUS activation attempted promotion")
    _active_terms(core.get("active_terms", ()))
    return raw


def validate_nexus_activation_checkpoint(parent: Mapping[str, Any], child: Mapping[str, Any]) -> bool:
    if child.get("relation") != NEXUS_ACTIVATION:
        raise NexusActivationError("checkpoint is not NEXUS_ACTIVATION")
    validate_crystal_transition(parent, child)
    binding = activation_from_checkpoint(child)
    context = context_from_checkpoint(child)
    crystal = binding["crystal"]
    if crystal["source_object_id"] != parent.get("object_id"):
        raise NexusActivationError("activation source object mismatch")
    if crystal["crystal_id"] != context.crystal_id or crystal["configuration_sha256"] != context.configuration_sha256:
        raise NexusActivationError("activation crystal binding mismatch")
    if int(crystal["boot_epoch"]) != context.boot_epoch or int(crystal["phase_index"]) != context.phase_index:
        raise NexusActivationError("activation epoch/phase mismatch")
    return True
