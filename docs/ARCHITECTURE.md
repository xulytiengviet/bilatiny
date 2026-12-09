# Kiến trúc BILATiny v0.3.0 — ViOri và Action Agent

Mô-đun Action Agent được chuẩn hóa thành **lớp trí tuệ hành động cục bộ**. Nó không cố trở thành chatbot đa năng. Nhiệm vụ cốt lõi là nhận một yêu cầu đã đủ rõ — trực tiếp từ người dùng hoặc từ một LLM lớn — rồi chuyển yêu cầu đó thành **tool/function call có cấu trúc**.

CVNSS4.0 vẫn được giữ như một **deterministic Vietnamese codec** tích hợp: dùng cho encode/decode, canonicalization, candidate graph và audit. Neural layer không được phép tự sáng tác luật CVNSS4.0.

## 1. Phân chia trách nhiệm

```text
Large LLM / cognition layer
  hiểu ngữ cảnh · suy luận · lập kế hoạch · hội thoại
                    │
                    │ intent / task
                    ▼
BILATiny / action translation layer
  tool retrieval · tool selection · argument extraction
  structured generation · local confidence signal
                    │
                    │ proposed function call
                    ▼
Safety / policy layer
  schema · confidence · permission · confirmation
                    │
                    ▼
Tool runtime
  Python · REST · MCP · MQTT · BLE · GPIO
                    │
                    ▼
Robot · IoT · OS · app · smart home
```

Với lệnh đơn giản, large LLM có thể được bỏ qua hoàn toàn:

```text
User ──► BILATiny local ──► policy ──► tool ──► device
```

Với yêu cầu phức tạp:

```text
User ──► Large LLM ──► task decomposition ──► BILATiny ──► tools
```

## 2. Vòng lặp chuẩn hóa

Đường thực thi chính của BILATiny 0.2 là:

```text
Task / intent
    │
    ▼
[1] Neural planner
    │  Needle.complete()
    ▼
Proposed function_calls
    │
    ▼
[2] JSON-schema validation
    │
    ▼
[3] Confidence gate
    │
    ▼
[4] Policy + permission gate
    │
    ├── deny ───────────────► observation(error)
    │
    ├── confirm ─► Human confirmation
    │                 │
    │                 ├── reject ─► observation(rejected)
    │                 └── approve
    ▼
[5] Executor
    │
    ▼
API / device / controller
    │
    ▼
[6] Observation / result
    │
    └──────────────► Neural planner
                       │
                       ├── next function call
                       └── final / stop
```

Loop bị chặn bởi `max_iterations` để tránh agent lặp vô hạn.

## 3. Safety invariant quan trọng nhất

Generic action path **không dùng `Needle.run()`**. `Needle.run()` có vòng lặp tự thực thi các callable đã đăng ký. Điều đó phù hợp với tool phần mềm an toàn, nhưng không đủ cho robot/IoT vì policy sẽ không đứng giữa model và actuator.

BILATiny dùng:

```python
response = needle_agent.complete(task)
```

và chỉ đưa **JSON schema** vào Needle. Handler thực nằm trong `ToolRegistry` riêng:

```text
Needle knows schema            BILATiny runtime owns handler
-------------------            -----------------------------
set_light(...)       ───────►  permission: home:lights
                               risk: low
                               handler: MQTT/Home Assistant
```

Do đó model có thể **đề xuất**, nhưng không thể tự ý thực thi.

## 4. Năm gate trước actuator

### Gate 1 — Tool existence

Tên function phải tồn tại trong `ToolRegistry`.

### Gate 2 — Schema

Arguments phải đúng kiểu, đủ trường bắt buộc, không chứa trường dư nếu schema ở strict mode và phải thỏa `enum`, `minimum`, `maximum` khi khai báo.

### Gate 3 — Confidence

Nếu base model có confidence và score thấp hơn ngưỡng, action chuyển sang confirmation thay vì tự động chạy.

Với checkpoint LoRA hiện tại, upstream Needle không hiệu chỉnh lại confidence head và có thể trả `confidence=None`. BILATiny coi trường hợp này là **unavailable**, không giả lập một score. Policy/permission vẫn là lớp quyết định bắt buộc.

### Gate 4 — Permission / risk policy

Mỗi tool có metadata:

```python
risk="low" | "medium" | "high" | "critical"
permission="home:lights"
require_confirmation=True | False
```

Mặc định:

- `low`: cho phép nếu permission hợp lệ;
- `medium`: có thể cấu hình yêu cầu xác nhận;
- `high`: luôn yêu cầu xác nhận;
- `critical`: deny trừ khi ứng dụng chủ động bật policy cho phép.

### Gate 5 — Human confirmation

Các action như mở khóa, xóa file, giao dịch hoặc thao tác vật lý rủi ro cao phải có callback xác nhận trước executor.

## 5. Executor feedback loop

Kết quả executor được biến thành observation:

```json
{
  "tool": "set_light",
  "ok": true,
  "result": {
    "room": "bedroom",
    "brightness": 20
  }
}
```

Observation được đưa ngược về planner. Nhờ đó model có thể:

1. dừng khi nhiệm vụ hoàn tất;
2. gọi tool tiếp theo trong kế hoạch nhiều bước;
3. đổi chiến lược khi API báo lỗi;
4. không nhầm **đề xuất action** với **action đã thực thi**.

## 6. Tool contract

```python
from bilatiny import action_tool

@action_tool(
    risk="low",
    permission="home:lights",
)
def set_light(room: str, brightness: int):
    ...
```

`action_tool` tạo strict schema từ type annotation. Với thiết bị thật nên truyền schema tường minh để thêm `enum`, range và domain constraints.

## 7. CVNSS4.0 trong kiến trúc mới

CVNSS4.0 không bị loại bỏ. Nó trở thành một subsystem xác định:

```text
Vietnamese / CVNSS4.0
        │
        ▼
Deterministic CVNSS4.0 Core
  758 base rows
  336 patch entries
  56 ambiguity groups
  5 critical collisions
        │
        ├── canonical result
        └── ambiguous candidate set ─► BILATiny context resolver
```

Điều này giữ tính audit-safe trong khi BILATiny mở rộng sang tool calling cho smartphone, wearable, smart home và robot.

## 8. Mô hình ~14 MB

BILATiny tiếp tục dùng Needle 2 / Simple Attention Network làm neural substrate. Profile hiện tại giữ:

```text
~45M parameters
GQA
Hadamard MLP
Engram 2/3-gram memory
4-lane hyper-connections
LoRA adaptation
CQ/mixed low-bit export
```

45M trọng số ở 2 bit có raw payload lý thuyết khoảng 11.25 MB. Artifact `.cact` mục tiêu ở vùng ~14 MB phải được xác nhận bằng checkpoint đã train/export thực tế; repository không giả lập pretrained model bằng file random.

## 9. Thiết bị mục tiêu

- smartphone/tablet ARM64;
- smartwatch và thiết bị đeo có SoC đủ RAM;
- smart-home gateway;
- robot/drone controller cấp Linux/Android;
- edge computer/Raspberry Pi-class;
- hệ thống ô tô/infotainment có application processor.

MCU vài trăm KB RAM không phải đích trực tiếp của neural model 14 MB. MCU nên giữ vai trò peripheral/actuator và nhận lệnh đã được policy layer phê duyệt từ gateway/SoC.


## ViOri: lớp ngôn ngữ dùng chung

CVNSS4.0 → DNA theo chính tả → Fold/Unfold → Lexical Lattice/Viterbi + FactorModel INT8 → gợi ý Quốc ngữ. Mô-đun độc lập với executor; không thay thế policy gate. Xem [đặc tả ViOri](VIORI.md) cho giới hạn và lộ trình native.
