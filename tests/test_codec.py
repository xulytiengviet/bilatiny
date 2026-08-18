from bilatiny.codec import codec

def test_reference_audit():
    a = codec.audit()
    assert a["baseRows"] == 758
    assert a["totalPatchEntries"] == 336
    assert a["ambiguityGroups"] == 56
    assert a["explicitCanonicalPolicies"] == 56
    assert a["criticalCollisionGroups"] == 5
    assert a["silentReverseOverwrite"] == 0

def test_reference_self_test():
    assert codec.self_test()["ok"] is True

def test_known_roundtrip():
    text = "tôi yêu tiếng Việt"
    code = codec.from_cqn(text)["cvss"]
    assert code == "toiy iwy tizb Vidf"
    assert codec.from_cvss(code)["cqn"] == text
