# Cam kết SLA và mục tiêu SLO của các dịch vụ

_Công ty Cổ phần Công nghệ Phương Nam (Phương Nam Tech) · Phiên bản 1.0 · Ban hành 2026-06-10 · Đơn vị ban hành: Nhóm SRE · Phạm vi: Nội bộ phòng Kỹ thuật_

## 1. Định nghĩa

SLA là cam kết với khách hàng trong hợp đồng; SLO là mục tiêu nội bộ chặt hơn SLA để có vùng đệm. Ngân sách lỗi (error budget) là phần thời gian được phép không đạt SLO trong một tháng.

## 2. Bảng mục tiêu

| Dịch vụ | SLA khả dụng | SLO khả dụng | SLO độ trễ p95 |
|---|---|---|---|
| PNPay API | 99,9% | 99,95% | 300 ms |
| Cổng thông tin khách hàng | 99,5% | 99,7% | 800 ms |
| Hệ thống báo cáo | 99,0% | 99,5% | 2 giây |

## 3. Khi hết ngân sách lỗi

Khi một dịch vụ dùng hết ngân sách lỗi của tháng, nhóm dừng phát hành tính năng mới và ưu tiên công việc ổn định hệ thống. Việc phát hành tính năng chỉ được mở lại khi trưởng nhóm SRE xác nhận.

## 4. Đền bù SLA

Nếu PNPay API không đạt SLA 99,9% trong tháng, khách hàng được giảm 10% phí dịch vụ của tháng đó.
