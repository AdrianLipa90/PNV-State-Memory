import json
from pathlib import Path
import shutil
import numpy as np
import pytest

from pnv_state_memory.cruzer_backend import CruzerBackend
from pnv_state_memory.qcruzer_phase_store import QCRUZERPhaseStore


def prepare_root(name):
    root = Path("/dev/shm/ciel_noema") / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    marker = {
        "schema":"QCRUZER-LIVE-SURFACE/0.1",
        "live_root":str(root),
        "source_bound":None,
        "bind_active":False,
        "runtime_rule":"ALL_QCRUZER_IO_THROUGH_DEV_SHM",
    }
    (root/".qcruzer_surface.json").write_text(json.dumps(marker), encoding="utf-8")
    return root


def test_initialize_persists_c36_and_r72():
    root = prepare_root("qcruzer_phase_store_init_test")
    S = QCRUZERPhaseStore(CruzerBackend(root))
    state = S.initialize([0.0, 0.8, -0.55])
    assert state.epoch == 0
    assert len(state.complex_state) == 36
    assert len(state.real72) == 72


def test_restore_exact_projective_state():
    root = prepare_root("qcruzer_phase_store_restore_test")
    b = CruzerBackend(root)
    S = QCRUZERPhaseStore(b)
    a = S.initialize([0.0, 0.8, -0.55])
    S2 = QCRUZERPhaseStore(CruzerBackend(root))
    r = S2.restore()
    assert r.object_id == a.object_id
    assert r.epoch == a.epoch
    assert np.allclose(r.real72, a.real72, atol=1e-12)


def test_event_driven_descend_advances_current():
    root = prepare_root("qcruzer_phase_store_descend_test")
    S = QCRUZERPhaseStore(CruzerBackend(root))
    a = S.initialize([0.0, 0.8, -0.55])
    b = S.step()
    c = S.step()
    assert [a.epoch, b.epoch, c.epoch] == [0,1,2]
    assert c.parent_id == b.object_id


def test_htri_dynamics_changes_theta():
    root = prepare_root("qcruzer_phase_store_htri_test")
    S = QCRUZERPhaseStore(CruzerBackend(root))
    a = S.initialize([0.0, 0.8, -0.55])
    b = S.step()
    assert not np.allclose(a.theta, b.theta, atol=1e-15)


def test_euler_phase_preserves_norm_representation():
    root = prepare_root("qcruzer_phase_store_euler_test")
    S = QCRUZERPhaseStore(CruzerBackend(root))
    S.initialize([0.0, 0.8, -0.55])
    b = S.step(phase_delta=np.pi/3)
    r = np.asarray(b.real72)
    assert np.linalg.norm(r) == pytest.approx(1.0, abs=1e-12)


def test_64_generation_live_run():
    root = prepare_root("qcruzer_phase_store_64_test")
    S = QCRUZERPhaseStore(CruzerBackend(root))
    S.initialize([0.0, 0.8, -0.55])
    states = S.evolve(63, phase_increment=np.pi/180)
    assert states[-1].epoch == 63
    assert S.backend.verify_current()
