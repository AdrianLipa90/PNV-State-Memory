from __future__ import annotations

from pathlib import Path
import json
import os

from .storage import ShmBackend, StorageError


class CruzerBackendError(StorageError):
    pass


class CruzerBackend(ShmBackend):
    """QCRUZER persistent-state backend exposed only through /dev/shm.

    The physical device may be bind-mounted by the host into LIVE_ROOT.
    Runtime code never follows the original device path directly.
    """

    LIVE_ROOT = Path("/dev/shm/ciel_noema/qcruzer")
    MARKER = ".qcruzer_surface.json"

    def __init__(self, root: str | Path | None = None, *, require_marker: bool = True):
        path = self.LIVE_ROOT if root is None else Path(root)
        resolved = path.resolve()
        live_base = Path("/dev/shm/ciel_noema").resolve()
        try:
            under_live = resolved.is_relative_to(live_base)
        except AttributeError:
            under_live = str(resolved).startswith(str(live_base) + os.sep)

        if not under_live:
            raise CruzerBackendError("CruzerBackend must operate under /dev/shm/ciel_noema")

        super().__init__(path)

        if require_marker and not self.marker_path.exists():
            raise CruzerBackendError("QCRUZER live surface marker missing")

    @property
    def marker_path(self) -> Path:
        return self.root / self.MARKER

    def read_marker(self) -> dict:
        if not self.marker_path.exists():
            raise CruzerBackendError("QCRUZER live surface marker missing")
        try:
            return json.loads(self.marker_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise CruzerBackendError(f"invalid QCRUZER marker: {exc}") from exc

    @property
    def is_qcruzer_surface(self) -> bool:
        try:
            marker = self.read_marker()
        except CruzerBackendError:
            return False
        return (
            marker.get("schema") == "QCRUZER-LIVE-SURFACE/0.1"
            and marker.get("live_root") == str(self.root)
            and self.is_live_surface
        )

    def verify_authority(self) -> bool:
        if not self.is_qcruzer_surface:
            return False
        current = self.get_current()
        return current is None or self.verify_current()
