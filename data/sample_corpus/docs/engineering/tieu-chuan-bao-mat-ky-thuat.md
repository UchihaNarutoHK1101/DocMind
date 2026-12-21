# Tiêu chuẩn bảo mật cho đội kỹ thuật

_Công ty Cổ phần Công nghệ Phương Nam (Phương Nam Tech) · Phiên bản 2.0 · Ban hành 2026-01-25 · Đơn vị ban hành: Nhóm Security · Phạm vi: Nội bộ phòng Kỹ thuật_

## 1. Quản lý secret

Secret (mật khẩu cơ sở dữ liệu, khóa API, chứng chỉ) được lưu trong HashiCorp Vault, không lưu trong mã nguồn hay file cấu hình. Secret của môi trường production được xoay vòng (rotate) tối thiểu 90 ngày một lần. Phát hiện secret bị lộ phải báo nhóm Security trong vòng 1 giờ và thu hồi ngay.

## 2. Truy cập hệ thống

Mọi tài khoản truy cập hệ thống nội bộ bắt buộc bật xác thực đa yếu tố (MFA). Quyền truy cập production được cấp theo yêu cầu (just-in-time), tối đa 8 giờ mỗi lần và được ghi log. Quyền của nhân viên nghỉ việc bị thu hồi trong vòng 24 giờ.

## 3. Phụ thuộc và lỗ hổng

Pipeline CI quét lỗ hổng thư viện phụ thuộc ở mỗi PR. Lỗ hổng mức Critical phải được vá trong 7 ngày, mức High trong 30 ngày.

## 4. Dữ liệu khách hàng

Không dùng dữ liệu khách hàng thật trên môi trường dev hoặc staging; dùng dữ liệu đã ẩn danh hóa.
