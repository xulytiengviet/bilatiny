from time import perf_counter
from bilatiny.codec import codec

text = "Tôi yêu tiếng Việt và muốn chạy bộ mã này ngay trên thiết bị nhỏ. " * 1000
start = perf_counter(); enc = codec.from_cqn(text)["cvss"]; t1 = perf_counter()
dec = codec.from_cvss(enc)["cqn"]; t2 = perf_counter()
print({"chars": len(text), "encode_ms": (t1-start)*1000, "decode_ms": (t2-t1)*1000, "roundtrip_equal": dec == text})
