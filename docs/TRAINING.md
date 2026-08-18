# Huấn luyện BILATiny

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

## 2. Tạo dữ liệu

Mỗi dòng của corpus là một câu tiếng Việt:

```bash
bilatiny make-data --input data/corpus.sample.txt --out data/cvnss_train.jsonl
```

Bộ sinh tạo các nhóm task: encode, decode, ambiguity resolution và negative/off-topic.

## 3. LoRA

```bash
bilatiny finetune data/cvnss_train.jsonl \
  --epochs 12 --rank 16 --alpha 32 \
  --out checkpoints/bilatiny_lora.pkl
```

Với vài trăm mẫu nên tăng epoch; với hàng nghìn/hàng chục nghìn mẫu, theo dõi validation loss và dừng khi overfit.

## 4. Export

```bash
bilatiny build \
  --checkpoint checkpoints/needle2.pkl \
  --lora checkpoints/bilatiny_lora.pkl \
  --out dist/bilatiny-14m.cact
```

Không ép `--bits 2` nếu checkpoint Needle đã có per-layer quantization map tốt hơn. Chỉ dùng `--bits 2` khi bạn chấp nhận đánh đổi chất lượng để giảm kích thước.

## 5. Đánh giá bắt buộc

- Router/tool exact match.
- Argument exact match.
- Ambiguity accuracy trên 56 nhóm.
- Canonical round-trip trên tập không nhập nhằng.
- Collision tests cho `ed`, `es`, `od`, `of`, `os`.
- Latency và peak RSS trên ARM64.
- Kích thước `.cact` thực đo, không suy luận từ số bit.
