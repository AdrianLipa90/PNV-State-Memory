from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .hilbert import HilbertState, HilbertStateSpace


class CrystalLineageError(ValueError):
    pass


CRYSTAL_GENESIS = "CRYSTAL_GENESIS"
CRYSTAL_CHECKPOINT = "CRYSTAL_CHECKPOINT"
BOOT_GAP = "BOOT_GAP"
BOOT_CONTINUATION = "BOOT_CONTINUATION"
NEXUS_ACTIVATION = "NEXUS_ACTIVATION"
_ALLOWED = {CRYSTAL_GENESIS, CRYSTAL_CHECKPOINT, BOOT_GAP, BOOT_CONTINUATION, NEXUS_ACTIVATION}


def _hex32(value: str, name: str) -> str:
    v = str(value).lower()
    if len(v) != 64:
        raise CrystalLineageError(f"{name} must encode 32 bytes")
    try:
        bytes.fromhex(v)
    except ValueError as exc:
        raise CrystalLineageError(f"{name} must be hex") from exc
    return v


@dataclass(frozen=True, slots=True)
class CrystalContext:
    crystal_id: str
    configuration_sha256: str
    genesis_anchor_commitment: str
    boot_epoch: int
    phase_index: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "crystal_id", _hex32(self.crystal_id, "crystal_id"))
        object.__setattr__(self, "configuration_sha256", _hex32(self.configuration_sha256, "configuration_sha256"))
        object.__setattr__(self, "genesis_anchor_commitment", _hex32(self.genesis_anchor_commitment, "genesis_anchor_commitment"))
        if self.boot_epoch < 0 or self.phase_index < 0:
            raise CrystalLineageError("boot_epoch and phase_index must be non-negative")

    @property
    def spinor_sheet(self) -> int:
        return self.phase_index & 1

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": "PNV-T36-CRYSTAL-CONTEXT/0.1",
            "crystal_id": self.crystal_id,
            "configuration_sha256": self.configuration_sha256,
            "genesis_anchor_commitment": self.genesis_anchor_commitment,
            "boot_epoch": self.boot_epoch,
            "phase_index": self.phase_index,
            "spinor_sheet": self.spinor_sheet,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "CrystalContext":
        if raw.get("schema") != "PNV-T36-CRYSTAL-CONTEXT/0.1":
            raise CrystalLineageError("unsupported T36 crystal context schema")
        ctx = cls(
            crystal_id=str(raw["crystal_id"]),
            configuration_sha256=str(raw["configuration_sha256"]),
            genesis_anchor_commitment=str(raw["genesis_anchor_commitment"]),
            boot_epoch=int(raw["boot_epoch"]),
            phase_index=int(raw["phase_index"]),
        )
        if int(raw.get("spinor_sheet", ctx.spinor_sheet)) != ctx.spinor_sheet:
            raise CrystalLineageError("spinor_sheet does not match phase_index")
        return ctx


def checkpoint_with_crystal(
    space: HilbertStateSpace,
    state: HilbertState,
    context: CrystalContext,
    *,
    relation: str,
    parent_id: str | None = None,
    geometry: Mapping[str, Any] | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if relation not in _ALLOWED:
        raise CrystalLineageError(f"unsupported crystal lineage relation: {relation}")
    if relation == CRYSTAL_GENESIS and parent_id is not None:
        raise CrystalLineageError("CRYSTAL_GENESIS cannot have a parent")
    if relation != CRYSTAL_GENESIS and parent_id is None:
        raise CrystalLineageError(f"{relation} requires parent_id")
    md = dict(metadata or {})
    if "t36_identity" in md:
        raise CrystalLineageError("t36_identity metadata is reserved")
    md["t36_identity"] = context.as_dict()
    return space.checkpoint(
        state,
        parent_id=parent_id,
        relation=relation,
        geometry=dict(geometry or {}),
        metadata=md,
    )


def context_from_checkpoint(checkpoint: Mapping[str, Any]) -> CrystalContext:
    try:
        raw = checkpoint["metadata"]["t36_identity"]
    except (KeyError, TypeError) as exc:
        raise CrystalLineageError("checkpoint has no T36 identity context") from exc
    return CrystalContext.from_dict(raw)


def validate_crystal_transition(parent: Mapping[str, Any] | None, child: Mapping[str, Any]) -> bool:
    relation = str(child.get("relation", ""))
    if relation not in _ALLOWED:
        raise CrystalLineageError("unknown crystal lineage relation")
    cc = context_from_checkpoint(child)

    if relation == CRYSTAL_GENESIS:
        if parent is not None or child.get("parent_id") is not None:
            raise CrystalLineageError("CRYSTAL_GENESIS must be root")
        return True

    if parent is None:
        raise CrystalLineageError(f"{relation} requires parent checkpoint")
    if child.get("parent_id") != parent.get("object_id"):
        raise CrystalLineageError("parent_id does not match parent object_id")

    pc = context_from_checkpoint(parent)
    if cc.crystal_id != pc.crystal_id:
        raise CrystalLineageError("CRYSTAL_ID continuity violation")
    if cc.genesis_anchor_commitment != pc.genesis_anchor_commitment:
        raise CrystalLineageError("genesis anchor commitment continuity violation")

    if relation == NEXUS_ACTIVATION:
        if cc != pc:
            raise CrystalLineageError("NEXUS_ACTIVATION must preserve exact crystal context")
        if child.get("state_id") != parent.get("state_id"):
            raise CrystalLineageError("NEXUS_ACTIVATION must preserve exact Hilbert state")
        return True

    if relation == CRYSTAL_CHECKPOINT:
        if cc.boot_epoch != pc.boot_epoch:
            raise CrystalLineageError("checkpoint cannot change boot_epoch")
        if cc.phase_index < pc.phase_index:
            raise CrystalLineageError("phase_index regression")
        if cc.configuration_sha256 != pc.configuration_sha256:
            raise CrystalLineageError("configuration change requires BOOT_CONTINUATION")
        return True

    if relation == BOOT_GAP:
        if cc.boot_epoch != pc.boot_epoch + 1:
            raise CrystalLineageError("BOOT_GAP must increment boot_epoch exactly once")
        if cc.phase_index != pc.phase_index:
            raise CrystalLineageError("BOOT_GAP cannot synthesize hidden phase evolution")
        if child.get("state_id") != parent.get("state_id"):
            raise CrystalLineageError("BOOT_GAP must preserve recovered state")
        if cc.configuration_sha256 != pc.configuration_sha256:
            raise CrystalLineageError("BOOT_GAP preserves previous configuration binding")
        return True

    # BOOT_CONTINUATION
    if str(parent.get("relation", "")) != BOOT_GAP:
        raise CrystalLineageError("BOOT_CONTINUATION must descend directly from BOOT_GAP")
    if cc.boot_epoch != pc.boot_epoch:
        raise CrystalLineageError("BOOT_CONTINUATION uses BOOT_GAP epoch")
    if cc.phase_index != pc.phase_index:
        raise CrystalLineageError("BOOT_CONTINUATION begins at recovered phase_index")
    if child.get("state_id") != parent.get("state_id"):
        raise CrystalLineageError("BOOT_CONTINUATION must preserve recovered state")
    return True
