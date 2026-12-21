# Quy trình code review

_Công ty Cổ phần Công nghệ Phương Nam (Phương Nam Tech) · Phiên bản 2.0 · Ban hành 2026-02-03 · Đơn vị ban hành: CTO Nguyễn Đức Anh · Phạm vi: Nội bộ phòng Kỹ thuật_

## 1. Nguyên tắc chung

Mọi thay đổi vào nhánh main phải đi qua pull request (PR); không ai được push trực tiếp lên main. PR cần tối thiểu 2 approval, trong đó ít nhất 1 người thuộc nhóm sở hữu mã nguồn (CODEOWNERS). Thay đổi liên quan đến thanh toán hoặc bảo mật cần thêm 1 approval từ nhóm Security.

## 2. Kích thước pull request

PR nên dưới 400 dòng thay đổi (không tính file sinh tự động); PR lớn hơn cần tách nhỏ hoặc giải thích trong mô tả. Mô tả PR gồm: mục đích, cách kiểm thử và ảnh hưởng tới hệ thống khác.

## 3. Thời gian phản hồi

Người review phản hồi PR trong vòng 1 ngày làm việc kể từ khi được giao. PR không có phản hồi sau 2 ngày làm việc được báo lên kênh #eng-review để trưởng nhóm điều phối.

## 4. Tiêu chí review

- CI xanh: lint, unit test, kiểm tra bảo mật phụ thuộc.
- Độ phủ test của mã mới không thấp hơn 80%.
- Không chứa secret, khóa API hoặc dữ liệu khách hàng thật.
- Đặt tên rõ ràng, có log và xử lý lỗi phù hợp.
