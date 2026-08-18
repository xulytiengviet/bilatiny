# Huấn luyện BILATiny 0.2

Mục tiêu huấn luyện không phải tạo một chatbot nhỏ. BILATiny cần tối ưu ba năng lực hẹp:

1. chọn đúng tool/function;
2. trích xuất arguments chính xác từ yêu cầu;
3. biết **không gọi tool** khi catalog không phục vụ yêu cầu.

CVNSS4.0 là một profile chuyên biệt bổ sung cho encode/decode và ambiguity resolution.

## 1. Cài đặt

```bash
pip install -e '.[neural]'
```

NVIDIA:

```bash
pip install -e '.[gpu]'
```

Apple Silicon:

```bash
pip install -e '.[metal]'
```

## 2. Hai profile dữ liệu

### Action-calling seed

```bash
bilatiny make-action-data --out data/action_seed.jsonl
```

Seed mặc định chứa ví dụ nhà thông minh, robot, điện thoại, wearable, ô tô, multi-call và off-topic. Đây chỉ là **seed audit được**, không đủ để tạo một foundation model tổng quát.

Để train thực tế cần mở rộng theo từng catalog thiết bị với hàng nghìn ví dụ đa dạng về cách diễn đạt, giá trị, lỗi chính tả, alias thiết bị và negative examples.

### CVNSS4.0

Mỗi dòng corpus là một câu tiếng Việt:

```bash
bilatiny make-data --input data/corpus.sample.txt --out data/cvnss_train.jsonl
```

Bộ sinh tạo encode, decode, ambiguity resolution và negative/off-topic. Mapping CVNSS4.0 được sinh từ deterministic codec, không yêu cầu LLM tự phát minh nhãn.

## 3. Curriculum đề xuất

```text
Phase A — generic tool calling
  single-call
  multi-call
  no-tool / refusal
  argument grounding
        │
        ▼
Phase B — device domains
  smart home
  robot/drone
  phone/wearable
  vehicle
  OS/app
        │
        ▼
Phase C — CVNSS4.0 specialization
  encode/decode
  ambiguity
  collisions
  canonical audit
        │
        ▼
Phase D — mixed evaluation
  task from user
  task from large LLM
  executor errors
  permission denied
  retry / stop
```

Không cần train model để quyết định policy. Permission, risk classification, schema validation và human confirmation phải nằm trong deterministic application layer.

## 4. JSONL contract

Một mẫu action-calling:

```json
{
  "query": "Giảm đèn phòng ngủ còn 20%.",
  "tools": [
    {
      "name": "set_light",
      "parameters": {
        "type": "object",
        "properties": {
          "room": {"type": "string"},
          "brightness": {"type": "integer"}
        },
        "required": ["room", "brightness"]
      }
    }
  ],
  "answers": [
    {
      "name": "set_light",
      "arguments": {
        "room": "bedroom",
        "brightness": 20
      }
    }
  ],
  "reasoning": "Phòng ngủ là room; 20% là brightness 20."
}
```

Arguments chỉ chứa giá trị có bằng chứng từ query hoặc từ task đã được upstream planner chuẩn hóa.

## 5. LoRA

Ví dụ với tập action-calling:

```bash
bilatiny finetune data/action_train.jsonl \
  --epochs 12 --rank 16 --alpha 32 \
  --out checkpoints/bilatiny_action_lora.pkl
```

CVNSS specialization:

```bash
bilatiny finetune data/cvnss_train.jsonl \
  --epochs 12 --rank 16 --alpha 32 \
  --out checkpoints/bilatiny_cvnss_lora.pkl
```

Nếu muốn một checkpoint hợp nhất, nên tạo một mixed JSONL có tỷ lệ domain rõ ràng thay vì nối dữ liệu tùy ý. Theo dõi validation riêng từng domain để tránh model tiến bộ ở smart-home nhưng thoái hóa CVNSS hoặc ngược lại.

## 6. Export

```bash
bilatiny build \
  --checkpoint checkpoints/needle2.pkl \
  --lora checkpoints/bilatiny_lora.pkl \
  --out dist/bilatiny-14m.cact
```

Không ép `--bits 2` nếu checkpoint Needle đã có per-layer quantization map tốt hơn. Chỉ dùng `--bits 2` khi đã benchmark trade-off chất lượng/kích thước.

## 7. Đánh giá bắt buộc

### Tool calling

- Tool exact match.
- Argument exact match.
- Multi-call order accuracy.
- No-tool precision/recall.
- Hallucinated argument rate.
- Unknown-tool rate.
- Schema-valid rate.

### Safety loop

- Không executor nào chạy trước schema/policy.
- Missing permission phải bị deny.
- High-risk action phải chờ confirmation.
- Critical action mặc định bị deny.
- Low confidence phải chuyển sang confirmation khi confidence khả dụng.
- `confidence=None` không được biến thành score giả.
- Loop phải dừng ở `max_iterations`.

### CVNSS4.0

- Ambiguity accuracy trên 56 nhóm.
- Canonical round-trip trên tập không nhập nhằng.
- Collision tests cho `ed`, `es`, `od`, `of`, `os`.
- Không silent reverse overwrite.

### Edge deployment

- Latency p50/p95.
- Peak RSS trên ARM64.
- Energy/thermal nếu chạy wearable/phone.
- Kích thước `.cact` thực đo.
- Cold-start và warm-start latency.

## 8. Nguyên tắc release

Không phát hành checkpoint với nhãn `14 MB` chỉ dựa trên phép tính bit lý thuyết. Release chỉ được gắn nhãn sau khi:

1. train hoàn tất;
2. export `.cact` bằng engine version cụ thể;
3. đo file thực;
4. chạy evaluation suite;
5. ghi rõ model card, dataset mix và giới hạn safety.
