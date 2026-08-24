import json
from pathlib import Path
import pytest

from pnv_state_memory.cruzer_backend import CruzerBackend, CruzerBackendError


def make_marker(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    marker = {
        "schema": "QCRUZER-LIVE-SURFACE/0.1",
        "live_root": str(root),
        "source_bound": None,
        "bind_active": False,
        "runtime_rule": "ALL_QCRUZER_IO_THROUGH_DEV_SHM",
    }
    (root / ".qcruzer_surface.json").write_text(json.dumps(marker), encoding="utf-8")


def test_cruzer_requires_dev_shm(tmp_path):
    with pytest.raises(CruzerBackendError):
        CruzerBackend(tmp_path / "qcruzer", require_marker=False)


def test_cruzer_marker_required():
    root = Path("/dev/shm/ciel_noema/qcruzer_backend_marker_required_test")
    if root.exists():
        import shutil
        shutil.rmtree(root)
    root.mkdir(parents=True)
    with pytest.raises(CruzerBackendError):
        CruzerBackend(root)


def test_cruzer_surface_accepts_canonical_marker():
    root = Path("/dev/shm/ciel_noema/qcruzer_backend_test")
    if root.exists():
        import shutil
        shutil.rmtree(root)
    make_marker(root)
    b = CruzerBackend(root)
    assert b.is_live_surface
    assert b.is_qcruzer_surface
    assert b.verify_authority()


def test_marker_runtime_rule():
    root = Path("/dev/shm/ciel_noema/qcruzer_backend_rule_test")
    if root.exists():
        import shutil
        shutil.rmtree(root)
    make_marker(root)
    b = CruzerBackend(root)
    assert b.read_marker()["runtime_rule"] == "ALL_QCRUZER_IO_THROUGH_DEV_SHM"
