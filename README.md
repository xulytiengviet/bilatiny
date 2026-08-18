# 🧠 BILATiny — Neural CVNSS4.0 Codec

> **Mô hình nền tảng siêu nhỏ cho tiếng Việt/CVNSS4.0 trên thiết bị biên.**  
> Thiết kế cho điện thoại, thiết bị đeo, gateway nhà thông minh và robot; mục tiêu artifact neural khoảng **14 MB** và bộ nhớ runtime thấp.

[![test](https://github.com/xulytiengviet/bilatiny/actions/workflows/test.yml/badge.svg)](https://github.com/xulytiengviet/bilatiny/actions)
![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-Apache--2.0-green)
![Edge](https://img.shields.io/badge/Edge--AI-CVNSS4.0-orange)

## BILATiny là gì?

BILATiny không biến CVNSS4.0 thành một chatbot 14 MB. Nó là **Neural Codec lai**:

- **Deterministic CVNSS4.0 Core** thực hiện chuyển đổi chính xác, canonical hóa, audit và candidate graph.
- **Needle 2 / Simple Attention Network (SAN)** làm lớp neural để hiểu ý định, gọi đúng công cụ và chọn ứng viên khi giải mã cần ngữ cảnh.
- **LoRA → merge → `.cact`** giữ deployment gọn trong một artifact neural duy nhất.
- Nếu không có weights, deterministic codec vẫn hoạt động hoàn toàn offline.

```text
CQN / CVNSS4.0
      │
      ▼
┌───────────────────────┐
│ CVNSS4.0 Audit-Safe  │  exact rules
│ deterministic codec   │
└──────────┬────────────┘
           │ ambiguous / intent
           ▼
┌───────────────────────┐
│ Needle 2 / SAN ~45M   │  context
│ LoRA CVNSS4.0         │
└──────────┬────────────┘
           ▼
 validated structured result
```

## ✅ Lõi CVNSS4.0 đã được đóng băng bằng test

Bảng luật nhúng trong repo được chuyển từ converter `5.0.0-audit-safe` và giữ nguyên các chỉ số audit:

| Hạng mục | Giá trị |
|---|---:|
| Base rows | 758 |
| Patch entries | 336 |
| Nhóm nhập nhằng | 56 |
| Chính sách canonical tường minh | 56 |
| Collision quan trọng | 5 |
| Silent reverse overwrite | 0 |

Năm collision ngắn được kiểm tra riêng là `ed`, `es`, `od`, `of`, `os`.

## 🚀 Quick start — deterministic codec

```bash
git clone https://github.com/xulytiengviet/bilatiny
cd bilatiny
pip install -e .

bilatiny convert "tôi yêu tiếng Việt" --from cqn
bilatiny audit
bilatiny self-test
```

Python:

```python
from bilatiny import codec

encoded = codec.from_cqn("tôi yêu tiếng Việt")["cvss"]
print(encoded)  # toiy iwy tizb Vidf

print(codec.from_cvss(encoded)["cqn"])
print(codec.inspect_word("es"))
```

## 🧩 Neural runtime

```bash
pip install -e '.[neural]'
```

```python
from bilatiny.neural import NeuralCVNSSCodec

agent = NeuralCVNSSCodec(weights="dist/bilatiny-14m.cact")
result = agent.run("Giải mã từ CVNSS4.0 này theo đúng ngữ cảnh: ...")
print(result)
```

Các tool neural có sẵn:

- `encode_cvnss`
- `decode_cvnss`
- `inspect_cvnss`
- `candidates_cvnss`
- `resolve_ambiguity`
- `audit_cvnss`

## 🏋️ Tạo BILATiny ~14 MB

Repo **không gắn nhãn một file random/untrained là “mô hình 14 MB”**. Quy trình dưới đây tạo adapter CVNSS4.0 trên Needle 2 rồi merge/export; sau khi chạy cần đo kích thước file thật.

```bash
pip install -e '.[neural]'

bilatiny make-data \
  --input data/corpus.sample.txt \
  --out data/cvnss_train.jsonl

bilatiny finetune data/cvnss_train.jsonl \
  --epochs 12 --rank 16 --alpha 32 \
  --out checkpoints/bilatiny_lora.pkl

bilatiny build \
  --checkpoint checkpoints/needle2.pkl \
  --lora checkpoints/bilatiny_lora.pkl \
  --out dist/bilatiny-14m.cact
```

Hoặc:

```bash
./scripts/train.sh path/to/vietnamese_corpus.txt
```

### Vì sao 45M tham số có thể xuống vùng 14 MB?

45 triệu trọng số ở 2 bit có raw payload lý thuyết khoảng **11,25 MB**. Artifact thực tế lớn hơn vì một số tensor dùng bit-width khác, metadata, bảng lượng tử và định dạng engine. Vì vậy **14 MB là target deployment**, không phải con số được hard-code trong README.

```bash
bilatiny size
ls -lh dist/bilatiny-14m.cact
```

## 📱 Thiết bị mục tiêu

| Thiết bị | Vai trò |
|---|---|
| Điện thoại ARM64 | chuyển đổi, trợ lý nhập liệu, NLP cục bộ |
| Đồng hồ/thiết bị đeo | lệnh ngắn, UI tiếng Việt, offline intent |
| Nhà thông minh | gateway cục bộ, không phụ thuộc cloud |
| Robot | command routing + CVNSS IR + audit |
| Edge box/Raspberry Pi-class | hub NLP nhỏ gọn |

> MCU vài trăm KB RAM không chạy neural runtime 14 MB trực tiếp; chúng có thể chạy codec xác định hoặc kết nối tới SoC/gateway.

## 🔬 Dữ liệu huấn luyện

`bilatiny make-data` tạo JSONL đúng hợp đồng Needle từ corpus tiếng Việt:

1. CQN → CVNSS4.0 routing.
2. CVNSS4.0 → CQN routing.
3. Mining các từ có nhiều candidate.
4. Contextual ambiguity resolution.
5. Negative/off-topic để giảm gọi tool sai.

Bộ chuyển đổi chính xác vẫn nằm ngoài model; model học **khi nào gọi gì** và **chọn ứng viên nào khi ngữ cảnh cần thiết**.

## 🧪 Kiểm thử

```bash
pip install -e '.[test]'
pytest -q
python scripts/benchmark_codec.py
```

CI kiểm tra audit invariants và self-test ở mỗi push/PR.

## 🏗️ Thiết kế

Đọc:

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/TRAINING.md`](docs/TRAINING.md)
- [`MODEL_CARD.md`](MODEL_CARD.md)

## Nguồn và ghi công

BILATiny sử dụng Needle 2 làm neural substrate và tuân thủ Apache-2.0 của dự án Needle/Cactus Compute. BILATiny không tuyên bố phát minh Needle hay Simple Attention Network.

CVNSS4.0 trong tài liệu nguồn được mô tả là hệ thống của hai đồng tác giả **Kiều Trường Lâm** và **Trần Tư Bình**, hình thành bằng cách phối hợp Chữ Việt Nhanh và Ký hiệu dấu. Repo này tập trung vào phần triển khai phần mềm, audit, huấn luyện và edge runtime.

## License

Apache License 2.0. Xem [`LICENSE`](LICENSE) và [`NOTICE`](NOTICE).
