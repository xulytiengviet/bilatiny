# Kiến trúc BILATiny

BILATiny là **hybrid neural codec**. Lớp quy tắc CVNSS4.0 luôn xác định; lớp neural chỉ xử lý những phần cần ngữ cảnh.

```text
Input CQN / CVNSS4.0
        │
        ▼
┌──────────────────────────────┐
│ Deterministic CVNSS4.0 Core │
│ 758 base + 336 patch entries│
│ 56 ambiguity groups         │
│ 5 critical collisions       │
└──────────────┬───────────────┘
               │
       ambiguous / intent?
        ┌──────┴───────┐
        │              │
       no             yes
        │              │
        ▼              ▼
 canonical       Needle 2 / SAN
 result          context resolver
                       │
                       ▼
              validated candidate
```

## Vì sao không để neural model tự học toàn bộ bảng luật?

1. Quy tắc đã xác định thì chạy bảng/codec chính xác và rẻ hơn.
2. CVNSS4.0 có ánh xạ nhiều-một; model neural phù hợp với việc chọn ứng viên theo ngữ cảnh.
3. Tách hai lớp giúp audit, test round-trip và phát hiện collision độc lập với trọng số.
4. Khi neural model lỗi hoặc chưa có weights, codec vẫn hoạt động offline.

## Mục tiêu 14 MB

BILATiny v0.1 dùng Needle 2 làm neural substrate. Needle 2 có khoảng 45M tham số và định dạng `.cact`; adapter CVNSS4.0 được LoRA rồi merge khi build. Mục tiêu artifact là xấp xỉ 14 MB, nhưng CI không tuyên bố kích thước chính xác cho tới khi checkpoint thật được train và export bằng phiên bản engine cụ thể.

45M trọng số ở 2 bit có raw payload lý thuyết khoảng 11.25 MB. Phần chênh lệch tới artifact thực tế đến từ map lượng tử, tensor không phải 2-bit, metadata và cách đóng gói engine/weights.

## Luồng huấn luyện

```text
Vietnamese corpus
      │
      ├─ deterministic encode ─────┐
      ├─ deterministic decode ─────┤
      └─ ambiguity mining ─────────┤
                                   ▼
                              Needle JSONL
                                   │
                              LoRA finetune
                                   │
                                merge
                                   │
                              quantize/export
                                   │
                           bilatiny-14m.cact
```

## Thiết bị mục tiêu

- điện thoại và tablet;
- đồng hồ/thiết bị đeo có CPU ARM đủ khả năng chạy runtime native;
- gateway nhà thông minh;
- robot dịch vụ và robot giáo dục;
- máy tính nhúng/edge box.

Microcontroller RAM vài trăm KB không phải mục tiêu trực tiếp của neural runtime 14 MB; các MCU đó nên gọi deterministic codec hoặc làm peripheral cho một SoC mạnh hơn.
