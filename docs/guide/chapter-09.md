---
title: "Kiểm tra trước khi demo ResolvePay"
weight: 9
---

## Chuẩn bị

1. Khởi động môi trường demo theo [README](../../README.md) với dữ liệu tách biệt.
2. Kiểm tra `/health` và đăng nhập bằng hai phiên trình duyệt cho khách hàng và nhân viên.
3. Chọn một giao dịch còn trong thời hạn khiếu nại. Ghi lại mã ticket để theo dõi.

## Kiểm tra kết quả

- Đối chiếu trạng thái ticket với báo cáo điều tra. Nếu thiếu chứng cứ, thực hiện bước xác minh trước khi duyệt.
- Thử hồ sơ L4 bằng hai người duyệt khác nhau. Kiểm tra số dư và nhật ký sau khi thực thi.
- Với chuyển nhầm nội bộ, kiểm tra riêng bước đồng ý và bước xác nhận chuyển trả.

## Báo cáo

Ghi phiên bản mã nguồn, dữ liệu đầu vào, kết quả kỳ vọng và thực tế. Loại bỏ thông tin cá nhân, token và khóa API khỏi tài liệu chia sẻ.
