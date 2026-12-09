import pytest
from bilatiny.viori import Origami, DNA, dna, ascii_key, Limits, FactorModel
from bilatiny import codec

CORPUS=["Sáng nay tôi đang đi học tiếng Việt."]*10+["Tôi học tập.","Tôi bán sách.","Tôi mua sữa."]

def test_dna():
    d=dna("sáng")
    assert d.code=="sagj" and d.root==("s","ang") and d.tone==2
    assert d.surface=="sáng" and d.consonant_coda=="ng"
    assert ascii_key("đường")=="duong"

def test_restore_and_generate():
    p=Origami.fold(CORPUS)
    r=p.restore("Sang nay toi dang di hoc tieng Viet.")
    assert r["text"]=="Sáng nay tôi đang đi học tiếng Việt."
    assert r["cvss"]==codec.from_cqn(r["text"])["cvss"]
    assert p.generate("Sáng nay",6)["text"]=="Sáng nay tôi đang đi học tiếng việt"
    assert p.restore("zzzz")["status"]=="abstain"
    assert p.restore("Tôi học tập.")["text"]=="Tôi học tập."

def test_limits_and_exact_lookup():
    p=Origami.fold(["ma má mai"],Limits(max_candidates=2))
    assert set(p.unfold("ma"))=={"ma","má"}
    with pytest.raises(ValueError): Origami.fold(["ma má"],Limits(max_vocab=1))
    p=Origami.fold(["ma má mà"],Limits(max_candidates=2))
    assert p.restore("ma")["status"]=="abstain"
    with pytest.raises(ValueError): p.generate("",129)

def test_pack_and_model():
    p=Origami.fold(CORPUS)
    p.model=FactorModel.train(p,dim=4,steps=60,seed=42)
    q=Origami.from_dict(p.to_dict())
    assert q.stats()==p.stats()
    assert q.restore("toi hoc tap")==p.restore("toi hoc tap")
    assert p.model.to_dict()==FactorModel.train(p,dim=4,steps=60,seed=42).to_dict()
    bad=p.to_dict();bad["codec"]="bad"
    with pytest.raises(ValueError): Origami.from_dict(bad)
