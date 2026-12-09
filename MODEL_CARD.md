# BILATiny Model Card — v0.3.0

**Trạng thái:** mã nguồn + pipeline huấn luyện/export. Repository chưa tuyên bố có pretrained checkpoint production đạt chính xác 14 MB.

## Mục tiêu

BILATiny là một **tiny action-translation model** cho edge devices. Model nhận task bằng ngôn ngữ tự nhiên hoặc task đã được một large LLM phân rã, rồi sinh structured function calls. Executor thật luôn nằm ngoài model.

CVNSS4.0 là deterministic Vietnamese codec tích hợp để encode/decode, canonicalize, audit và hỗ trợ ambiguity resolution theo ngữ cảnh.

## Kiến trúc runtime

```text
Task
 ↓
Needle/SAN planner
 ↓
proposed function_calls
 ↓
schema validation
 ↓
confidence handling
 ↓
permission + policy
 ↓
human confirmation when required
 ↓
executor
 ↓
observation
 └────────► planner
```

Generic action path dùng `Needle.complete()` thay vì cho neural engine tự thực thi handler.

## Thiết bị mục tiêu

Smartphone, wearable có application processor, smart-home gateway, robot/drone Linux/Android, vehicle application processor và edge computer.

## Đầu ra ưu tiên

- JSON/function call có cấu trúc;
- arguments có bằng chứng từ task;
- no-call khi catalog không phục vụ yêu cầu;
- deterministic CVNSS4.0 result khi dùng CVNSS tools.

## Safety

BILATiny **không được cấp toàn quyền actuator**. Ứng dụng phải giữ ToolRegistry, permissions, risk metadata, policy và confirmation bên ngoài neural model.

Mặc định runtime:

- low risk: allow nếu schema/permission hợp lệ;
- high risk: human confirmation;
- critical: deny trừ khi application policy bật rõ ràng;
- low model confidence: chuyển sang confirmation khi score khả dụng;
- tuned weights có thể trả `confidence=None`; BILATiny không nội suy hay giả lập score.

## Không nên dùng để

- thay thế general-purpose LLM cho kiến thức/suy luận dài;
- tự động thực thi hành động rủi ro cao không có policy layer;
- điều khiển thiết bị y tế, phương tiện hay hệ thống công nghiệp chỉ dựa trên model output;
- coi CVNSS reverse canonical output là khôi phục lossless mọi chuỗi gốc.

## Mục tiêu kích thước

Neural substrate Needle 2/SAN khoảng 45M parameters. 2-bit raw payload lý thuyết khoảng 11.25 MB; `.cact` mục tiêu ở vùng ~14 MB. Kích thước release phải được đo trên checkpoint thật sau export.

## Đánh giá trước release

- tool exact match;
- argument exact match;
- no-tool precision/recall;
- multi-call order accuracy;
- schema-valid rate;
- permission/policy/confirmation tests;
- CVNSS ambiguity + collision + round-trip tests;
- latency, peak RSS, cold-start, thermal/energy trên thiết bị mục tiêu;
- file size `.cact` thực tế.

## Ghi công

Neural substrate dựa trên Needle 2 / Simple Attention Network của Cactus Compute. CVNSS4.0 trong tài liệu nguồn là công trình của Kiều Trường Lâm và Trần Tư Bình. BILATiny tập trung vào implementation, action loop, deterministic audit, training và edge deployment.


## ViOri v0.3.0 — language runtime

Mô-đun ViOri là runtime Python tham chiếu, dùng chung converter CVNSS4.0. Hỗ trợ Fold/Unfold, Viterbi, embedding phân rã INT8 huấn luyện từ corpus, sinh chuỗi ngắn theo bigram. Chưa có benchmark độc lập 99%, lõi 2K chưa kiểm chứng, chưa có runtime Trit native hay số đo RAM ESP32. Không kết nối trực tiếp đầu ra sinh văn bản với actuator. Xem [VIORI.md](docs/VIORI.md).
