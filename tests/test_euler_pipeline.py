import math
import numpy as np
import pytest

from pnv_state_memory.euler_pipeline import HTRIEulerPersistencePipeline
from pnv_state_memory.hilbert import HilbertError


def test_single_step_commutes():
    P = HTRIEulerPersistencePipeline(atol=1e-12)
    r = P.one_step([0.0, 0.8, -0.55], phase_delta=math.pi/3)
    assert r.equivalence_error_l2 < 1e-12
    assert r.fidelity == pytest.approx(1.0, abs=1e-12)


def test_full_0_to_4pi_schedule_commutes():
    P = HTRIEulerPersistencePipeline(atol=1e-12)
    phases = np.linspace(0.0, 4*np.pi, 128, endpoint=False)
    records = P.run(
        steps=len(phases),
        initial_theta=[0.0, 0.8, -0.55],
        phase_schedule=phases,
    )
    s = P.summary(records)
    assert s["max_route_error_l2"] < 1e-12
    assert s["min_route_fidelity"] == pytest.approx(1.0, abs=1e-12)
    assert s["lineage_valid"]


def test_lineage_parent_chain():
    P = HTRIEulerPersistencePipeline()
    records = P.run(
        steps=8,
        initial_theta=[0.0, 0.8, -0.55],
        phase_schedule=np.linspace(0.0, np.pi, 8),
    )
    assert records[0].checkpoint["parent_id"] is None
    for a, b in zip(records, records[1:]):
        assert b.checkpoint["parent_id"] == a.checkpoint["object_id"]


def test_checkpoint_records_real_and_complex_dimensions():
    P = HTRIEulerPersistencePipeline()
    r = P.one_step([0.0, 0.8, -0.55], phase_delta=0.25)
    g = r.checkpoint["geometry"]
    assert g["complex_dimension"] == 36
    assert g["real_dimension"] == 72


def test_4pi_closure_global_phase_identity():
    P = HTRIEulerPersistencePipeline()
    a = P.one_step([0.0, 0.8, -0.55], phase_delta=0.0)
    b = P.one_step([0.0, 0.8, -0.55], phase_delta=4*np.pi)
    assert P.euler.space.fidelity(a.complex_state_after, b.complex_state_after) == pytest.approx(1.0, abs=1e-12)
    assert P.euler.space.fubini_study_distance(a.complex_state_after, b.complex_state_after) == pytest.approx(0.0, abs=1e-7)


def test_invalid_schedule_fails_closed():
    P = HTRIEulerPersistencePipeline()
    with pytest.raises(HilbertError):
        P.run(
            steps=4,
            initial_theta=[0.0, 0.8, -0.55],
            phase_schedule=[0.0, 1.0],
        )
