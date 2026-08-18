"""Build Needle-compatible JSONL from Vietnamese text for BILATiny."""
from __future__ import annotations
import json, random
from pathlib import Path
from typing import Dict, Iterable, Iterator, List
from .codec import codec

def _tool(name: str, description: str, properties: Dict, required: List[str]) -> Dict:
    return {"name": name, "description": description, "parameters": {"type": "object", "properties": properties, "required": required}}

TOOL_SCHEMAS = [
    _tool("encode_cvnss", "Convert Vietnamese Quốc ngữ text to canonical CVNSS4.0.", {"text": {"type": "string"}}, ["text"]),
    _tool("decode_cvnss", "Convert CVNSS4.0 text to deterministic canonical Vietnamese.", {"text": {"type": "string"}}, ["text"]),
    _tool("inspect_cvnss", "Inspect one CVNSS4.0 word for ambiguity and collisions.", {"word": {"type": "string"}}, ["word"]),
    _tool("candidates_cvnss", "Return all valid Vietnamese candidates for one CVNSS4.0 word.", {"word": {"type": "string"}}, ["word"]),
    _tool("resolve_ambiguity", "Select a valid Vietnamese candidate using surrounding context.", {"word": {"type": "string"}, "context": {"type": "string"}, "candidate": {"type": "string"}}, ["word", "context", "candidate"]),
    _tool("audit_cvnss", "Return the embedded CVNSS4.0 audit summary.", {}, []),
]

def words(text: str) -> List[str]:
    out, buf = [], []
    for ch in text:
        if ch.isalpha(): buf.append(ch)
        elif buf: out.append("".join(buf)); buf = []
    if buf: out.append("".join(buf))
    return out

def make_examples(sentence: str) -> Iterator[Dict]:
    sentence = sentence.strip()
    if not sentence: return
    cvss = codec.from_cqn(sentence)["cvss"]
    yield {"query": f"Chuyển sang CVNSS4.0: {sentence}", "tools": TOOL_SCHEMAS, "answers": [{"name": "encode_cvnss", "arguments": {"text": sentence}}], "reasoning": "Yêu cầu là chuyển Chữ Quốc ngữ sang CVNSS4.0; dùng bộ mã hóa xác định."}
    yield {"query": f"Giải mã CVNSS4.0 này về Chữ Quốc ngữ: {cvss}", "tools": TOOL_SCHEMAS, "answers": [{"name": "decode_cvnss", "arguments": {"text": cvss}}], "reasoning": "Yêu cầu là giải mã CVNSS4.0; dùng bộ giải mã xác định trước khi xử lý nhập nhằng ngữ cảnh."}
    for original, code in zip(words(sentence), words(cvss)):
        info = codec.inspect_word(code, "cvss")
        if info.ambiguous and original in info.candidates:
            yield {"query": f"Trong ngữ cảnh CVNSS4.0 '{cvss}', từ '{code}' nên được hiểu là từ nào?", "tools": TOOL_SCHEMAS, "answers": [{"name": "resolve_ambiguity", "arguments": {"word": code, "context": cvss, "candidate": original}}], "reasoning": "Từ có nhiều ánh xạ ngược; chọn ứng viên khớp với câu gốc và ngữ cảnh xung quanh."}

def build_jsonl(lines: Iterable[str], out_path: str | Path, seed: int = 0, include_negative: bool = True) -> Dict[str, int]:
    lines = list(lines)
    rows: List[Dict] = []
    for line in lines: rows.extend(make_examples(line) or [])
    if include_negative:
        rows.extend([
            {"query": "Thời tiết hôm nay thế nào?", "tools": TOOL_SCHEMAS, "answers": [], "reasoning": "Không có công cụ thời tiết trong danh mục CVNSS4.0."},
            {"query": "Mở đèn phòng khách.", "tools": TOOL_SCHEMAS, "answers": [], "reasoning": "Không có công cụ điều khiển nhà thông minh trong danh mục CVNSS4.0."},
        ])
    random.Random(seed).shuffle(rows)
    out = Path(out_path); out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for row in rows: f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"sentences": sum(1 for x in lines if str(x).strip()), "examples": len(rows)}
