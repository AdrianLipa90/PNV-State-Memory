from fractions import Fraction

import pytest

from pnv_state_memory.liminal_file_v01 import (
    LiminalFileError,
    consolidation_checkpoint,
    content_commitment,
    file_id,
    liminal_segment,
    recover_committed_chain,
    verify_liminal_segment,
)

ZERO32 = "00" * 32
ONE32 = "11" * 32
TWO32 = "22" * 32


def _segment(parent=ONE32, start=Fraction(0), end=Fraction(2), layers=("M2", "M7", "M10")):
    return liminal_segment(
        parent_object_id=parent,
        tau_start=start,
        tau_end=end,
        active_layers=layers,
        carrier_commitment=ZERO32,
        t36_witness_commitment=TWO32,
        evidence={"source": "test"},
    )


def test_segment_roundtrip_verifies():
    s = _segment()
    verify_liminal_segment(s)
    assert s["tau_start"] == {"p": 0, "q": 1}
    assert s["tau_end"] == {"p": 2, "q": 1}


def test_M8_requires_explicit_identity_authority():
    with pytest.raises(LiminalFileError, match="M8 requires explicit identity authority"):
        _segment(layers=("M7", "M8", "M10"))
    s = liminal_segment(
        parent_object_id=ONE32,
        tau_start=Fraction(0),
        tau_end=Fraction(1),
        active_layers=("M7", "M8", "M10"),
        carrier_commitment=ZERO32,
        t36_witness_commitment=TWO32,
        explicit_identity_authority=True,
    )
    verify_liminal_segment(s)


def test_file_identity_content_and_checkpoint_identity_are_distinct():
    fid = file_id(b"genesis-A")
    c0 = content_commitment(b"alpha")
    c1 = content_commitment(b"alpha-beta")
    s = _segment()
    cp = consolidation_checkpoint(
        parent_object_id=ONE32,
        segment=s,
        file_id_value=fid,
        cumulative_content_commitment=c0,
        generation=0,
    )
    assert fid != c0 != cp["object_id"]
    assert c0 != c1
    assert file_id(b"genesis-A") == fid


def test_torn_liminal_tail_is_not_admitted():
    fid = file_id(b"genesis-A")
    s0 = _segment(parent=ONE32, start=Fraction(0), end=Fraction(2))
    cp0 = consolidation_checkpoint(
        parent_object_id=ONE32,
        segment=s0,
        file_id_value=fid,
        cumulative_content_commitment=content_commitment(b"A"),
        generation=0,
    )
    s1 = _segment(parent=cp0["object_id"], start=Fraction(2), end=Fraction(5))
    result = recover_committed_chain(genesis_object_id=ONE32, records=((s0, cp0), (s1, None)))
    assert result["status"] == "PASS"
    assert result["admitted_generations"] == 1
    assert result["head_object_id"] == cp0["object_id"]


def test_parent_mismatch_fails_closed():
    s = _segment(parent=TWO32)
    with pytest.raises(LiminalFileError, match="lineage parent mismatch"):
        recover_committed_chain(genesis_object_id=ONE32, records=((s, None),))


def test_segment_tamper_fails_closed():
    s = _segment()
    s["tau_end"] = {"p": 3, "q": 1}
    with pytest.raises(LiminalFileError, match="commitment mismatch"):
        verify_liminal_segment(s)
