import copy
import hashlib
import math
import numpy as np
import pytest

from pnv_state_memory.hilbert import HilbertStateSpace
from pnv_state_memory.aux_tether import EventDrivenAUXTether
from pnv_state_memory.paux_exact import PAUXExactError, bind_phase_checkpoint, reconstruct_phase_checkpoint


def fixture():
    phi=np.linspace(-1.25,2.75,36,dtype='<f8')
    raw=phi.tobytes()
    H=HilbertStateSpace(36)
    metadata={'aux_sha256':hashlib.sha256(raw).hexdigest(),'source':'TEST'}
    cp=H.checkpoint(H.state(np.exp(1j*phi)/math.sqrt(36.0),label='phase36'),parent_id=None,relation='LIVE_AUX_SNAPSHOT',metadata=metadata)
    tether=EventDrivenAUXTether(); b=tether.commit(cp); receipt=copy.deepcopy(tether._receipts[b.receipt_hash])
    return raw,cp,b.as_dict(),receipt


def test_exact_roundtrip_reconstructs_same_object():
    raw,cp,b,r=fixture(); d=bind_phase_checkpoint(raw,cp,b,r,state_label='phase36'); out=reconstruct_phase_checkpoint(raw,d)
    assert out==cp


def test_descriptor_is_canonical_and_binds_identity():
    raw,cp,b,r=fixture(); d=bind_phase_checkpoint(raw,cp,b,r,state_label='phase36')
    assert d.object_id==cp['object_id']; assert d.binding['object_id']==cp['object_id']; assert d.receipt['object_id']==cp['object_id']; assert d.canonical_bytes()==d.canonical_bytes()


def test_payload_tamper_fails_closed():
    raw,cp,b,r=fixture(); d=bind_phase_checkpoint(raw,cp,b,r,state_label='phase36'); bad=bytearray(raw); bad[0]^=1
    with pytest.raises(PAUXExactError,match='SHA mismatch'): reconstruct_phase_checkpoint(bad,d)


def test_wrong_state_label_cannot_bind_same_checkpoint():
    raw,cp,b,r=fixture()
    with pytest.raises(PAUXExactError,match='object_id'): bind_phase_checkpoint(raw,cp,b,r,state_label='other')


def test_wrong_binding_fails_closed():
    raw,cp,b,r=fixture(); bad=dict(b); bad['object_id']='00'*32
    with pytest.raises(PAUXExactError,match='binding object_id'): bind_phase_checkpoint(raw,cp,bad,r,state_label='phase36')


def test_wrong_receipt_fails_closed():
    raw,cp,b,r=fixture(); bad=dict(r); bad['receipt_hash']='00'*32
    with pytest.raises(PAUXExactError,match='receipt/binding hash'): bind_phase_checkpoint(raw,cp,b,bad,state_label='phase36')


def test_nonfinite_and_wrong_size_fail_closed():
    raw,cp,b,r=fixture()
    with pytest.raises(PAUXExactError,match='288'): bind_phase_checkpoint(raw[:-8],cp,b,r,state_label='phase36')
    arr=np.zeros(36,dtype='<f8'); arr[3]=np.nan
    with pytest.raises(PAUXExactError,match='finite'): bind_phase_checkpoint(arr.tobytes(),cp,b,r,state_label='phase36')
