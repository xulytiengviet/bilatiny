"""Build Needle-compatible JSONL for the CVNSS and action-calling BILATiny profiles."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Union

from .codec import codec


def _tool(name: str, description: str, properties: Dict, required: List[str]) -> Dict:
    return {
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


CVNSS_TOOL_SCHEMAS = [
    _tool("encode_cvnss", "Convert Vietnamese Quốc ngữ text to canonical CVNSS4.0.", {"text": {"type": "string"}}, ["text"]),
    _tool("decode_cvnss", "Convert CVNSS4.0 text to deterministic canonical Vietnamese.", {"text": {"type": "string"}}, ["text"]),
    _tool("inspect_cvnss", "Inspect one CVNSS4.0 word for ambiguity and collisions.", {"word": {"type": "string"}}, ["word"]),
    _tool("candidates_cvnss", "Return all valid Vietnamese candidates for one CVNSS4.0 word.", {"word": {"type": "string"}}, ["word"]),
    _tool("resolve_ambiguity", "Select a valid Vietnamese candidate using surrounding context.", {"word": {"type": "string"}, "context": {"type": "string"}, "candidate": {"type": "string"}}, ["word", "context", "candidate"]),
    _tool("audit_cvnss", "Return the embedded CVNSS4.0 audit summary.", {}, []),
]
# Backward-compatible alias.
TOOL_SCHEMAS = CVNSS_TOOL_SCHEMAS


ACTION_TOOL_SCHEMAS = [
    _tool(
        "set_light",
        "Set a room light state or brightness.",
        {
            "room": {"type": "string"},
            "state": {"type": "string", "enum": ["on", "off"]},
            "brightness": {"type": "integer", "minimum": 0, "maximum": 100},
        },
        ["room"],
    ),
    _tool(
        "move_robot",
        "Move a robot in a direction for a distance in metres.",
        {
            "direction": {"type": "string", "enum": ["forward", "backward", "left", "right"]},
            "distance_m": {"type": "number", "minimum": 0},
        },
        ["direction", "distance_m"],
    ),
    _tool("navigate_to", "Navigate a robot to a named location.", {"location": {"type": "string"}}, ["location"]),
    _tool("capture_image", "Capture an image using the device camera.", {}, []),
    _tool("call_contact", "Start a phone call to a named contact.", {"contact": {"type": "string"}}, ["contact"]),
    _tool(
        "set_alarm",
        "Set a local alarm.",
        {"time": {"type": "string"}, "day": {"type": "string"}},
        ["time"],
    ),
    _tool(
        "set_seat_climate",
        "Set seat climate state.",
        {"seat": {"type": "string"}, "state": {"type": "string", "enum": ["on", "off"]}},
        ["seat", "state"],
    ),
    _tool(
        "set_cabin_temperature",
        "Set vehicle cabin temperature in degrees Celsius.",
        {"temperature_c": {"type": "number"}},
        ["temperature_c"],
    ),
    _tool(
        "schedule_action",
        "Schedule a named device mode at a local clock time.",
        {"device": {"type": "string"}, "mode": {"type": "string"}, "time": {"type": "string"}},
        ["device", "mode", "time"],
    ),
]


ACTION_SEED_ROWS = [
    {
        "query": "Giảm đèn phòng ngủ còn 20%.",
        "answers": [{"name": "set_light", "arguments": {"room": "bedroom", "brightness": 20}}],
        "reasoning": "Phòng ngủ là room; 20% là brightness 20.",
    },
    {
        "query": "Tắt đèn phòng khách.",
        "answers": [{"name": "set_light", "arguments": {"room": "living_room", "state": "off"}}],
        "reasoning": "Phòng khách ánh xạ tới living_room và yêu cầu là tắt.",
    },
    {
        "query": "Cho robot tiến về phía trước 2 mét.",
        "answers": [{"name": "move_robot", "arguments": {"direction": "forward", "distance_m": 2}}],
        "reasoning": "Tiến về phía trước là forward và khoảng cách được nêu là 2 mét.",
    },
    {
        "query": "Đi tới cửa chính rồi chụp ảnh.",
        "answers": [
            {"name": "navigate_to", "arguments": {"location": "front_door"}},
            {"name": "capture_image", "arguments": {}},
        ],
        "reasoning": "Yêu cầu gồm hai hành động theo thứ tự: đi tới cửa chính rồi chụp ảnh.",
    },
    {
        "query": "Gọi cho Nguyễn Văn A.",
        "answers": [{"name": "call_contact", "arguments": {"contact": "Nguyễn Văn A"}}],
        "reasoning": "Tên liên hệ xuất hiện trực tiếp trong yêu cầu.",
    },
    {
        "query": "Đặt báo thức 6 giờ sáng mai.",
        "answers": [{"name": "set_alarm", "arguments": {"time": "06:00", "day": "tomorrow"}}],
        "reasoning": "6 giờ sáng là 06:00 và ngày được chỉ định là ngày mai.",
    },
    {
        "query": "Bật điều hòa ghế lái và đặt nhiệt độ 23 độ.",
        "answers": [
            {"name": "set_seat_climate", "arguments": {"seat": "driver", "state": "on"}},
            {"name": "set_cabin_temperature", "arguments": {"temperature_c": 23}},
        ],
        "reasoning": "Yêu cầu gồm bật điều hòa ghế lái và đặt nhiệt độ cabin 23°C.",
    },
    {
        "query": "Giảm điều hòa phòng khách xuống chế độ Eco sau 23:00.",
        "answers": [{"name": "schedule_action", "arguments": {"device": "living_room_ac", "mode": "eco", "time": "23:00"}}],
        "reasoning": "Thiết bị là điều hòa phòng khách, chế độ eco và thời điểm 23:00 đều có trong yêu cầu.",
    },
    {
        "query": "Hãy giải thích lịch sử máy tính lượng tử.",
        "answers": [],
        "reasoning": "Danh mục công cụ chỉ dành cho hành động thiết bị; yêu cầu này cần một mô hình tri thức chứ không cần function call.",
    },
]


def words(text: str) -> List[str]:
    out: List[str] = []
    buf: List[str] = []
    for ch in text:
        if ch.isalpha():
            buf.append(ch)
        elif buf:
            out.append("".join(buf))
            buf = []
    if buf:
        out.append("".join(buf))
    return out


def make_examples(sentence: str) -> Iterator[Dict]:
    sentence = sentence.strip()
    if not sentence:
        return
    cvss = codec.from_cqn(sentence)["cvss"]
    yield {
        "query": "Chuyển sang CVNSS4.0: %s" % sentence,
        "tools": CVNSS_TOOL_SCHEMAS,
        "answers": [{"name": "encode_cvnss", "arguments": {"text": sentence}}],
        "reasoning": "Yêu cầu là chuyển Chữ Quốc ngữ sang CVNSS4.0; dùng bộ mã hóa xác định.",
    }
    yield {
        "query": "Giải mã CVNSS4.0 này về Chữ Quốc ngữ: %s" % cvss,
        "tools": CVNSS_TOOL_SCHEMAS,
        "answers": [{"name": "decode_cvnss", "arguments": {"text": cvss}}],
        "reasoning": "Yêu cầu là giải mã CVNSS4.0; dùng bộ giải mã xác định trước khi xử lý nhập nhằng ngữ cảnh.",
    }
    for original, code in zip(words(sentence), words(cvss)):
        info = codec.inspect_word(code, "cvss")
        if info.ambiguous and original in info.candidates:
            yield {
                "query": "Trong ngữ cảnh CVNSS4.0 '%s', từ '%s' nên được hiểu là từ nào?" % (cvss, code),
                "tools": CVNSS_TOOL_SCHEMAS,
                "answers": [{"name": "resolve_ambiguity", "arguments": {"word": code, "context": cvss, "candidate": original}}],
                "reasoning": "Từ có nhiều ánh xạ ngược; chọn ứng viên khớp với câu gốc và ngữ cảnh xung quanh.",
            }


def _write_rows(rows: List[Dict], out_path: Union[str, Path], seed: int) -> Dict[str, int]:
    random.Random(seed).shuffle(rows)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"examples": len(rows)}


def build_jsonl(
    lines: Iterable[str],
    out_path: Union[str, Path],
    seed: int = 0,
    include_negative: bool = True,
) -> Dict[str, int]:
    lines = list(lines)
    rows: List[Dict] = []
    for line in lines:
        rows.extend(make_examples(line) or [])
    if include_negative:
        rows.extend([
            {"query": "Thời tiết hôm nay thế nào?", "tools": CVNSS_TOOL_SCHEMAS, "answers": [], "reasoning": "Không có công cụ thời tiết trong danh mục CVNSS4.0."},
            {"query": "Mở đèn phòng khách.", "tools": CVNSS_TOOL_SCHEMAS, "answers": [], "reasoning": "Đây là lệnh thiết bị, không phải nhiệm vụ của profile CVNSS4.0."},
        ])
    stats = _write_rows(rows, out_path, seed)
    stats["sentences"] = sum(1 for item in lines if str(item).strip())
    return stats


def build_action_seed_jsonl(out_path: Union[str, Path], seed: int = 0) -> Dict[str, int]:
    """Write a small, auditable seed set for the general action-calling profile."""
    rows = []
    for item in ACTION_SEED_ROWS:
        row = dict(item)
        row["tools"] = ACTION_TOOL_SCHEMAS
        rows.append(row)
    stats = _write_rows(rows, out_path, seed)
    stats["tool_schemas"] = len(ACTION_TOOL_SCHEMAS)
    return stats
