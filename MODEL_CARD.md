# BILATiny Model Card

**Trạng thái:** mã nguồn + pipeline huấn luyện; repository không chứa pretrained CVNSS weights ở phiên bản 0.1.0.

**Mục tiêu:** tạo một Neural CVNSS4.0 Codec kích thước khoảng 14 MB cho xử lý tại thiết bị, sử dụng Needle 2/Simple Attention Network làm neural substrate và CVNSS4.0 audit-safe codec làm deterministic core.

**Không nên dùng để:** thay thế mô hình ngôn ngữ tổng quát, suy luận kiến thức thế giới, hoặc tự động quyết định các hành động an toàn cao mà không có lớp xác thực ứng dụng.

**Ngôn ngữ:** tiếng Việt / CVNSS4.0.

**Đầu ra ưu tiên:** JSON/tool calls có cấu trúc; các phép chuyển đổi hình thức do deterministic core thực thi.

**Giới hạn:** reverse CVNSS4.0 có các ánh xạ nhiều-một; kết quả canonical không đồng nghĩa với khôi phục hoàn hảo mọi chuỗi gốc. Neural resolver cần dữ liệu ngữ cảnh đủ tốt để chọn ứng viên.
