import hashlib, json
from bilatiny.data._packed import load_rules

def test_packed_rule_payload_checksum():
    canonical = json.dumps(load_rules(), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha256(canonical).hexdigest() == "a7d747e5b8bb8c4098ebef90d1ea1097f5ff5d6abd0c9d7376ef170671078534"
