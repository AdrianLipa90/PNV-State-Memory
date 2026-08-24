import numpy as np
import pytest

from pnv_state_memory.htri import HTRIKuramotoHilbert
from pnv_state_memory.hilbert import HilbertError


def test_htri_embeds_into_36d_normalized_state():
    q = HTRIKuramotoHilbert(dim=36)
    s = q.embed(np.array([0.0, 0.3, 0.7]))
    assert s.dim == 36
    assert np.linalg.norm(s.vector) == pytest.approx(1.0)
    assert np.count_nonzero(np.abs(s.vector) > 0) == 3


def test_htri_lineage_is_exact_chain():
    q = HTRIKuramotoHilbert(dim=36)
    frames = q.run(steps=8, checkpoint_stride=2, initial_theta=[0.0, 0.8, -0.55])
    assert len(frames) == 5
    assert frames[0].checkpoint["parent_id"] is None
    for a, b in zip(frames, frames[1:]):
        assert b.checkpoint["parent_id"] == a.checkpoint["object_id"]


def test_htri_source_class_is_endogenous():
    q = HTRIKuramotoHilbert()
    f = q.run(steps=1)[0]
    assert f.checkpoint["metadata"]["source_class"] == "ENDOGENOUS_RUNTIME_DYNAMICS"


def test_strong_coupling_increases_order_for_reference_case():
    q = HTRIKuramotoHilbert(coupling_k=3.4, dt=0.002)
    frames = q.run(steps=6000, checkpoint_stride=100, initial_theta=[0.0, 0.8, -0.55])
    assert frames[-1].order_r > frames[0].order_r
    assert frames[-1].order_r > 0.98


def test_zero_coupling_does_not_fake_persistent_sync():
    q = HTRIKuramotoHilbert(coupling_k=0.0, dt=0.002)
    frames = q.run(steps=6000, checkpoint_stride=20, initial_theta=[0.0, 0.8, -0.55])
    rs = np.array([f.order_r for f in frames])
    assert rs.mean() < 0.90
    assert np.mean(rs > 0.98) < 0.25


def test_geometric_summary_finite():
    q = HTRIKuramotoHilbert(coupling_k=3.4)
    frames = q.run(steps=100, checkpoint_stride=10, initial_theta=[0.0, 0.8, -0.55])
    g = q.geometric_summary(frames)
    assert np.isfinite(g["fubini_study_path_length"])
    assert np.isfinite(g["pancharatnam_berry_phase"])
    assert g["fubini_study_path_length"] >= 0.0


def test_invalid_oscillator_count_fails_closed():
    with pytest.raises(HilbertError):
        HTRIKuramotoHilbert(dim=2, frequencies_hz=[1.0, 2.0, 3.0])
