# BILATiny v0.3.0 — ViOri + Tiny Action Foundation Model

> **LLM lớn là “bộ não suy nghĩ”; BILATiny là “hệ thần kinh vận động”.**
>
> BILATiny được thiết kế để biến **ý định/ngôn ngữ tự nhiên → function call/API có cấu trúc** trên thiết bị cục bộ, sau đó đưa call qua schema, confidence, permission, policy và confirmation trước khi executor được phép chạm tới phần mềm hay phần cứng.

[![test](https://github.com/xulytiengviet/bilatiny/actions/workflows/test.yml/badge.svg)](https://github.com/xulytiengviet/bilatiny/actions)
![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-Apache--2.0-green)
![Edge](https://img.shields.io/badge/Edge--AI-Action%20Translation-orange)
![CVNSS](https://img.shields.io/badge/CVNSS4.0-Audit--Safe-purple)

## Hai mô-đun đồng nhất

ViOri v0.3.0 xử lý ngôn ngữ tiếng Việt cục bộ; Action Agent giữ vai trò chuyển ý định thành đề xuất tool call có kiểm soát. Hai mô-đun dùng chung CVNSS4.0 nhưng không tự động nối đầu ra sinh văn bản vào executor. [Website dự án](https://xulytiengviet.github.io/bilatiny/) · [ViOri SDK](docs/VIORI.md).

## Action Agent là gì?

Action Agent **không phải chatbot thu nhỏ**. Mô-đun tập trung vào câu hỏi:

> **“Với task này, tôi phải gọi function nào và truyền arguments nào?”**

Large LLM có thể xử lý cognition — hiểu ngữ cảnh, suy luận, lập kế hoạch và hội thoại. BILATiny xử lý action translation — chọn tool, chọn function, trích xuất tham số và sinh structured output.

```text
                    ┌──────────────────────────────┐
User ───────────────►│ Large LLM (optional)         │
                    │ reasoning · planning          │
                    └──────────────┬───────────────┘
                                   │ task / intent
                                   ▼
                    ┌──────────────────────────────┐
                    │ BILATiny                     │
                    │ tool retrieval/selection     │
                    │ argument extraction          │
                    │ structured function_calls    │
                    └──────────────┬───────────────┘
                                   │ proposal only
                                   ▼
                    ┌──────────────────────────────┐
                    │ Safety / Policy Gate         │
                    │ schema · confidence          │
                    │ permission · confirmation    │
                    └──────────────┬───────────────┘
                                   ▼
                    API · MQTT · BLE · GPIO · MCP
                                   ▼
                    Robot · IoT · OS · App · Device
```

Với lệnh đơn giản, large LLM không cần tham gia:

```text
"Tắt đèn phòng khách"
        ↓
BILATiny local
        ↓
set_light(room="living_room", state="off")
        ↓
Policy
        ↓
Home Assistant / MQTT / Zigbee
```

## 🔄 Action loop chuẩn hóa 0.2

```text
Task
 ↓
Needle.complete()       ← model chỉ đề xuất call
 ↓
function_calls
 ↓
Schema validation
 ↓
Confidence gate
 ↓
Permission / Policy
 ↓
Human confirmation? ── no ──► stop/pending
 ↓ yes / not required
Executor
 ↓
API / Device
 ↓
Observation
 └──────────────────────────► planner
                               ↓
                         next call / final
```

**Safety invariant:** generic action runtime **không dùng `Needle.run()`** vì API đó tự thực thi callable. BILATiny đăng ký với Needle **chỉ JSON schema** và giữ handler thật trong `ToolRegistry`; model không có đường trực tiếp tới actuator.

## 🚀 Quick start

```bash
git clone https://github.com/xulytiengviet/bilatiny
cd bilatiny
pip install -e '.[neural]'
```

### Tạo action tool

```python
from bilatiny import PolicyEngine, action_tool
from bilatiny.neural import BilaTinyActionAgent

@action_tool(
    risk="low",
    permission="home:lights",
    parameters={
        "type": "object",
        "properties": {
            "room": {"type": "string"},
            "brightness": {"type": "integer", "minimum": 0, "maximum": 100}
        },
        "required": ["room", "brightness"],
        "additionalProperties": False
    }
)
def set_light(room: str, brightness: int):
    # Thay stub này bằng MQTT / Home Assistant / REST executor của bạn.
    return {"room": room, "brightness": brightness}

agent = BilaTinyActionAgent(
    [set_light],
    policy=PolicyEngine(),
)

result = agent.run(
    "Giảm đèn phòng ngủ còn 20%.",
    granted_permissions={"home:lights"},
)
print(result)
```

BILATiny sẽ không coi câu trả lời tự nhiên kiểu “Được rồi, tôi đã tắt đèn” là mục tiêu. Mục tiêu là structured call có thể kiểm tra được.

## 🛡️ Risk / permission / confirmation

Mỗi tool có metadata deterministic:

```python
@action_tool(
    risk="high",
    permission="home:locks",
)
def unlock_door(door: str):
    ...
```

Mặc định:

| Risk | Hành vi mặc định |
|---|---|
| `low` | chạy nếu schema + permission hợp lệ |
| `medium` | có thể bật confirmation bằng policy |
| `high` | luôn chờ human confirmation |
| `critical` | deny trừ khi ứng dụng chủ động cho phép |

Nếu checkpoint tuned trả `confidence=None`, BILATiny **không bịa score**. Policy và permission vẫn là nguồn quyết định.

Xem ví dụ đầy đủ: [`examples/safe_action_loop.py`](examples/safe_action_loop.py).

## 🧠 Neural substrate ~45M → mục tiêu artifact ~14 MB

BILATiny dùng Needle 2 / Simple Attention Network làm neural substrate và không tuyên bố phát minh kiến trúc Needle/SAN.

Profile hiện tại:

```text
vocab             8192
model width        768
layers              27
query heads          12
KV heads              6
Engram orders        2,3
Engram layers       2,15
MHC lanes              4
adaptation          LoRA
export              .cact / low-bit
context target      256
```

45 triệu trọng số ở 2 bit có raw payload lý thuyết khoảng **11.25 MB**. Artifact thực tế còn metadata, quantization tables và tensor khác bit-width, nên **~14 MB là deployment target**, không phải con số được giả lập bằng file random.

Repo hiện cung cấp mã nguồn + training/export pipeline; chỉ gọi một artifact là `BILATiny-14M` sau khi checkpoint thật được train, export và đo kích thước.

## 🔤 CVNSS4.0 vẫn là deterministic core

BILATiny 0.2 mở rộng từ Neural CVNSS4.0 Codec thành action foundation layer, nhưng CVNSS4.0 vẫn là subsystem native để xử lý tiếng Việt gọn và audit-safe:

```text
Vietnamese / CVNSS4.0
        ↓
CVNSS4.0 deterministic core
        │
        ├─ encode/decode
        ├─ canonicalization
        ├─ candidate graph
        ├─ ambiguity inspection
        └─ audit/self-test
```

Các invariant nhúng trong repo:

| Hạng mục | Giá trị |
|---|---:|
| Base rows | 758 |
| Patch entries | 336 |
| Nhóm nhập nhằng | 56 |
| Chính sách canonical tường minh | 56 |
| Collision quan trọng | 5 |
| Silent reverse overwrite | 0 |

Năm collision ngắn được test riêng: `ed`, `es`, `od`, `of`, `os`.

```bash
bilatiny convert "tôi yêu tiếng Việt" --from cqn
bilatiny audit
bilatiny self-test
```

Python:

```python
from bilatiny import codec

encoded = codec.from_cqn("tôi yêu tiếng Việt")["cvss"]
print(encoded)
print(codec.from_cvss(encoded)["cqn"])
print(codec.inspect_word("es"))
```

## 🏋️ Dữ liệu huấn luyện

### Action-calling seed

```bash
bilatiny make-action-data --out data/action_seed.jsonl
```

Seed gồm smart home, robot, smartphone, wearable, vehicle, multi-call và no-tool. Nó chỉ dùng để kiểm tra contract/curriculum; model production cần dataset lớn hơn nhiều.

### CVNSS4.0 specialization

```bash
bilatiny make-data \
  --input data/corpus.sample.txt \
  --out data/cvnss_train.jsonl
```

### Fine-tune LoRA

```bash
bilatiny finetune data/action_train.jsonl \
  --epochs 12 --rank 16 --alpha 32 \
  --out checkpoints/bilatiny_lora.pkl
```

### Export

```bash
bilatiny build \
  --checkpoint checkpoints/needle2.pkl \
  --lora checkpoints/bilatiny_lora.pkl \
  --out dist/bilatiny-14m.cact
```

Đọc [`docs/TRAINING.md`](docs/TRAINING.md) trước khi tạo release weights.

## 📱 Thiết bị mục tiêu

- smartphone / tablet ARM64;
- smartwatch và thiết bị đeo có application processor;
- kính thông minh;
- smart-home gateway;
- robot và drone controller Linux/Android;
- xe thông minh / infotainment;
- Raspberry Pi-class và edge computer.

MCU vài trăm KB RAM không chạy neural runtime ~14 MB trực tiếp. ESP32/MCU phù hợp ở vai trò peripheral/actuator nhận lệnh đã được policy layer phê duyệt từ SoC/gateway.

## 🧪 Test

```bash
pip install -e '.[test]'
pytest -q
python scripts/benchmark_codec.py
```

Test suite kiểm tra:

- CVNSS audit invariants;
- packed rule integrity;
- CVNSS training contract;
- action dataset contract;
- schema validation;
- permission denial;
- high-risk confirmation;
- executor feedback loop;
- `confidence=None` handling.

## 🧱 Cấu trúc repo

```text
bilatiny/
├── action.py       # ToolRegistry · PolicyEngine · ActionLoop
├── neural.py       # Needle proposal-only planner + BILATiny agent
├── codec.py        # deterministic CVNSS4.0 audit-safe core
├── dataset.py      # CVNSS + generic action training data
├── san.py          # 45M-class SAN profile
├── cli.py
└── data/

examples/
└── safe_action_loop.py

docs/
├── ARCHITECTURE.md
└── TRAINING.md
```

## 🎯 Triết lý

```text
Large LLM
"What should I do?"
        ↓
BILATiny
"Which function should execute it?"
        ↓
Policy / Runtime
"Is it allowed and valid?"
        ↓
Machine
"Execute."
```

BILATiny hướng tới trở thành một **lớp trí tuệ hành động nhỏ, nhanh và chạy cục bộ** — cầu nối giữa ngôn ngữ con người và API, phần mềm, cảm biến, robot cùng thế giới vật lý.

## Nguồn và ghi công

- Neural substrate: Needle 2 / Simple Attention Network, Cactus Compute.
- CVNSS4.0 trong tài liệu nguồn là hệ thống của hai đồng tác giả **Kiều Trường Lâm** và **Trần Tư Bình**.
- Repository này tập trung vào implementation, deterministic audit, action loop, training pipeline và edge deployment.

## License

Apache License 2.0. Xem [`LICENSE`](LICENSE) và [`NOTICE`](NOTICE).


## ViOri v0.3 — kiến trúc Origami

Lõi CVNSS4.0 giữ nguyên; ViOri bổ sung gấp–mở ứng viên, DNA âm tiết, Viterbi, embedding phân rã int8 có thể huấn luyện và sinh chuỗi ngắn từ corpus offline. Không thay đổi action policy. Đây là runtime tham chiếu Python, chưa xác nhận 99%, chưa đo RAM ESP32. Xem [đặc tả và hướng dẫn](docs/VIORI.md).

```sh
viori fold data/corpus.sample.txt local.vori.json --steps 1000
viori restore local.vori.json "toi yeu tieng Viet"
viori stats local.vori.json
```
