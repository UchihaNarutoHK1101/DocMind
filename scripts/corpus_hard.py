# ruff: noqa: E501
"""Distractor documents for the harder eval (upgrade U1).

Two kinds of near-misses for the 40 base documents in ``corpus_content.py``:

- **Superseded versions** (issued 2025) of policies that exist in a 2026 version, with different
  numbers. A question about the current rule must retrieve the 2026 document, not the 2025 one.
- **Look-alike documents** in another group: an Engineering procedure that reads like the Finance
  reimbursement process, and a Hanoi-branch office guide next to the main office guide.

Same format and rules as ``corpus_content.py``; all names and numbers are invented.
"""

from __future__ import annotations

from corpus_content import DocSpec

DOCS_HARD: list[DocSpec] = [
    # ------------------------------------------------------------------ HR, 2025 versions
    DocSpec(
        slug="chinh-sach-nghi-phep-2025",
        title="Chính sách nghỉ phép năm 2025",
        department="hr",
        fmt="docx",
        issued="2025-01-06",
        version="1.4",
        owner="Phòng Nhân sự",
        body="""
## 1. Phạm vi áp dụng
Chính sách này áp dụng cho nhân viên chính thức và nhân viên thử việc của Phương Nam Tech trong năm 2025.

## 2. Số ngày phép năm
Mỗi nhân viên chính thức được hưởng 10 ngày phép năm có hưởng lương. Cứ đủ 5 năm làm việc liên tục, số ngày phép năm được cộng thêm 1 ngày.
Nhân viên thử việc chưa được hưởng phép năm.

## 3. Chuyển phép sang năm sau
Phép năm chưa dùng hết được chuyển sang năm sau tối đa 3 ngày và phải dùng trước ngày 31/1 năm sau.

## 4. Đăng ký nghỉ
Nghỉ từ 3 ngày trở lên phải đăng ký trước ít nhất 1 tuần trên PN-HR và được quản lý trực tiếp phê duyệt.
""",
        qa=[
            (
                "Năm 2025 nhân viên chính thức có bao nhiêu ngày phép năm?",
                "10 ngày phép năm có hưởng lương.",
                "Mỗi nhân viên chính thức được hưởng 10 ngày phép năm có hưởng lương.",
            ),
            (
                "Theo chính sách 2025, phép năm được chuyển sang năm sau tối đa bao nhiêu ngày?",
                "Tối đa 3 ngày, dùng trước ngày 31/1 năm sau.",
                "được chuyển sang năm sau tối đa 3 ngày",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-lam-viec-tu-xa-2025",
        title="Chính sách làm việc từ xa 2025",
        department="hr",
        fmt="pdf",
        issued="2025-02-01",
        version="1.0",
        owner="Phòng Nhân sự",
        body="""
## 1. Điều kiện
Nhân viên đã qua thử việc được đăng ký làm việc từ xa sau khi quản lý trực tiếp đồng ý.

## 2. Số ngày làm việc từ xa
Mỗi tuần nhân viên được làm việc từ xa tối đa 1 ngày. Thứ Hai bắt buộc có mặt tại văn phòng để họp tuần.

## 3. Phụ cấp
Nhân viên làm việc từ xa được phụ cấp internet 200.000 đồng mỗi tháng.

## 4. Làm việc từ nước ngoài
Nhân viên được làm việc từ nước ngoài tối đa 2 tuần mỗi năm nếu Giám đốc khối phê duyệt trước.
""",
        qa=[
            (
                "Năm 2025 mỗi tuần được làm việc từ xa mấy ngày?",
                "Tối đa 1 ngày mỗi tuần.",
                "Mỗi tuần nhân viên được làm việc từ xa tối đa 1 ngày.",
            ),
            (
                "Phụ cấp internet làm việc từ xa năm 2025 là bao nhiêu?",
                "200.000 đồng mỗi tháng.",
                "phụ cấp internet 200.000 đồng mỗi tháng",
            ),
        ],
    ),
    DocSpec(
        slug="khung-luong-2025",
        title="Khung lương theo cấp bậc năm 2025 (MẬT)",
        department="hr",
        fmt="pdf",
        issued="2025-01-02",
        version="2025.1",
        owner="Phòng Nhân sự - Bộ phận C&B",
        body="""
## 1. Nguyên tắc
Khung lương năm 2025 áp dụng từ ngày 1/1/2025 đến hết ngày 31/12/2025. Tài liệu chỉ lưu hành trong phòng Nhân sự.

## 2. Khung lương khối Kỹ thuật
| Cấp bậc | Tối thiểu | Điểm giữa | Tối đa |
|---|---|---|---|
| L3 - Middle | 19.000.000 | 24.500.000 | 30.000.000 |
| L4 - Senior | 30.000.000 | 37.500.000 | 45.000.000 |

## 3. Quỹ tăng lương
Quỹ tăng lương năm 2025 bằng 6% tổng quỹ lương, phân bổ theo kết quả đánh giá hiệu suất.
""",
        qa=[
            (
                "Khung lương Senior (L4) khối Kỹ thuật năm 2025 là bao nhiêu?",
                "Từ 30.000.000 đến 45.000.000 đồng/tháng, điểm giữa 37.500.000.",
                "| L4 - Senior | 30.000.000 | 37.500.000 | 45.000.000 |",
            ),
            (
                "Quỹ tăng lương năm 2025 là bao nhiêu?",
                "6% tổng quỹ lương.",
                "Quỹ tăng lương năm 2025 bằng 6% tổng quỹ lương",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-phuc-loi-2025",
        title="Chính sách phúc lợi 2025",
        department="hr",
        fmt="md",
        issued="2025-01-10",
        version="2.0",
        owner="Phòng Nhân sự",
        body="""
## 1. Bảo hiểm sức khỏe
Nhân viên chính thức được mua bảo hiểm sức khỏe với hạn mức nội trú 150 triệu đồng mỗi năm.

## 2. Khám sức khỏe định kỳ
Công ty tổ chức khám sức khỏe định kỳ vào tháng 6 hằng năm tại bệnh viện đối tác.

## 3. Teambuilding
Mỗi nhóm có ngân sách teambuilding 250.000 đồng mỗi người mỗi quý.
""",
        qa=[
            (
                "Hạn mức bảo hiểm nội trú năm 2025 là bao nhiêu?",
                "150 triệu đồng mỗi năm.",
                "hạn mức nội trú 150 triệu đồng mỗi năm",
            ),
        ],
    ),
    # ------------------------------------------------------------------ Finance, 2025 versions
    DocSpec(
        slug="quy-trinh-hoan-ung-chi-phi-2025",
        title="Quy trình hoàn ứng chi phí 2025",
        department="finance",
        fmt="pdf",
        issued="2025-03-01",
        version="1.2",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Phạm vi
Quy trình áp dụng cho các khoản chi phí nhân viên tự chi trả trước cho công việc trong năm 2025.

## 2. Hồ sơ hoàn ứng
Nhân viên nộp đề nghị hoàn ứng bằng biểu mẫu giấy trong vòng 45 ngày kể từ ngày phát sinh chi phí. Khoản chi từ 500.000 đồng trở lên phải có hóa đơn VAT.

## 3. Phê duyệt
Khoản dưới 5 triệu đồng do quản lý trực tiếp duyệt; khoản từ 5 đến 15 triệu đồng do Trưởng phòng duyệt; trên 15 triệu đồng do Giám đốc Tài chính duyệt.

## 4. Thanh toán
Tiền hoàn ứng được chuyển khoản một lần mỗi tháng vào ngày cuối tháng.
""",
        qa=[
            (
                "Năm 2025 hạn nộp đề nghị hoàn ứng là bao lâu?",
                "Trong vòng 45 ngày kể từ ngày phát sinh chi phí.",
                "trong vòng 45 ngày kể từ ngày phát sinh chi phí",
            ),
            (
                "Theo quy trình 2025, tiền hoàn ứng được chuyển khi nào?",
                "Một lần mỗi tháng vào ngày cuối tháng.",
                "Tiền hoàn ứng được chuyển khoản một lần mỗi tháng vào ngày cuối tháng.",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-cong-tac-phi-2025",
        title="Chính sách công tác phí 2025",
        department="finance",
        fmt="docx",
        issued="2025-01-15",
        version="3.0",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Phụ cấp lưu trú
Nhân viên đi công tác trong nước được phụ cấp lưu trú 300.000 đồng mỗi ngày.

## 2. Khách sạn
Trần tiền khách sạn khi công tác Hà Nội là 1.000.000 đồng mỗi đêm; các tỉnh khác 700.000 đồng mỗi đêm.

## 3. Vé máy bay
Chuyến bay trên 8 giờ được đặt hạng phổ thông đặc biệt; các chuyến còn lại đặt hạng phổ thông.
""",
        qa=[
            (
                "Phụ cấp lưu trú công tác trong nước năm 2025 là bao nhiêu?",
                "300.000 đồng mỗi ngày.",
                "phụ cấp lưu trú 300.000 đồng mỗi ngày",
            ),
            (
                "Trần khách sạn công tác Hà Nội theo chính sách 2025 là bao nhiêu?",
                "1.000.000 đồng mỗi đêm.",
                "Trần tiền khách sạn khi công tác Hà Nội là 1.000.000 đồng mỗi đêm",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-tam-ung-2025",
        title="Chính sách tạm ứng 2025",
        department="finance",
        fmt="md",
        issued="2025-02-10",
        version="1.1",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Hạn mức tạm ứng
Mỗi lần nhân viên được tạm ứng tối đa 15.000.000 đồng; trên mức này cần Giám đốc Tài chính phê duyệt.

## 2. Quyết toán
Tạm ứng công tác phải quyết toán trong vòng 15 ngày làm việc kể từ khi kết thúc chuyến công tác.
""",
        qa=[
            (
                "Năm 2025 mỗi lần được tạm ứng tối đa bao nhiêu?",
                "15.000.000 đồng.",
                "Mỗi lần nhân viên được tạm ứng tối đa 15.000.000 đồng",
            ),
        ],
    ),
    # ------------------------------------------------------------------ Engineering, 2025 versions
    DocSpec(
        slug="huong-dan-deploy-production-2025",
        title="Hướng dẫn triển khai lên môi trường production 2025",
        department="engineering",
        fmt="pdf",
        issued="2025-01-20",
        version="1.5",
        owner="Nhóm Platform",
        body="""
## 1. Lịch deploy
Được deploy production vào thứ Hai và thứ Tư, từ 10 giờ đến 12 giờ. Code freeze cuối năm từ ngày 15/12 đến ngày 5/1 năm sau.

## 2. Kiểm tra trước khi deploy
Bản build phải qua toàn bộ test tự động và được ít nhất một kỹ sư Platform xác nhận trên kênh #deploy.

## 3. Triển khai canary
Bản mới được triển khai canary cho 5% lưu lượng trong 60 phút đầu. Nếu tỷ lệ lỗi 5xx vượt 2% hoặc độ trễ p95 tăng quá 30% so với bản cũ, hệ thống tự động rollback.
""",
        qa=[
            (
                "Năm 2025 được deploy production vào những ngày nào?",
                "Thứ Hai và thứ Tư, từ 10 giờ đến 12 giờ.",
                "Được deploy production vào thứ Hai và thứ Tư, từ 10 giờ đến 12 giờ.",
            ),
            (
                "Theo hướng dẫn 2025, canary tự động rollback khi nào?",
                "Khi tỷ lệ lỗi 5xx vượt 2% hoặc p95 tăng quá 30%.",
                "Nếu tỷ lệ lỗi 5xx vượt 2% hoặc độ trễ p95 tăng quá 30% so với bản cũ",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-code-review-2025",
        title="Quy trình code review 2025",
        department="engineering",
        fmt="md",
        issued="2025-01-08",
        version="1.0",
        owner="Ban Kiến trúc",
        body="""
## 1. Phê duyệt
Mỗi pull request cần tối thiểu 1 approval trước khi merge.

## 2. Thời gian phản hồi
Người review phải phản hồi pull request trong vòng 2 ngày làm việc.

## 3. Test
Mã mới phải có độ phủ test tối thiểu 70%.
""",
        qa=[
            (
                "Quy trình code review 2025 yêu cầu bao nhiêu approval?",
                "Tối thiểu 1 approval.",
                "Mỗi pull request cần tối thiểu 1 approval trước khi merge.",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-on-call-2025",
        title="Chính sách trực on-call 2025",
        department="engineering",
        fmt="docx",
        issued="2025-03-03",
        version="1.1",
        owner="Nhóm SRE",
        body="""
## 1. Lịch trực
Mỗi kỹ sư backend tham gia lịch trực luân phiên theo tuần, bàn giao vào 10 giờ sáng thứ Hai.

## 2. Phản hồi cảnh báo
Người trực phải xác nhận cảnh báo mức cao trong vòng 10 phút.

## 3. Phụ cấp và nghỉ bù
Phụ cấp trực on-call chính là 1.000.000 đồng mỗi tuần, thêm 200.000 đồng mỗi sự cố xử lý ngoài giờ. Xử lý sự cố sau 23 giờ được nghỉ bù nửa ngày.
""",
        qa=[
            (
                "Phụ cấp trực on-call chính năm 2025 là bao nhiêu?",
                "1.000.000 đồng mỗi tuần, thêm 200.000 đồng mỗi sự cố ngoài giờ.",
                "Phụ cấp trực on-call chính là 1.000.000 đồng mỗi tuần",
            ),
        ],
    ),
    # ------------------------------------------------------------------ look-alikes
    DocSpec(
        slug="quy-trinh-hoan-ung-chi-phi-cloud",
        title="Quy trình hoàn ứng chi phí dịch vụ cloud cho kỹ sư",
        department="engineering",
        fmt="md",
        issued="2026-04-01",
        version="1.0",
        owner="Nhóm Platform",
        body="""
## 1. Phạm vi
Quy trình áp dụng khi kỹ sư thanh toán dịch vụ cloud hoặc công cụ phát triển bằng thẻ cá nhân cho dự án.

## 2. Thời hạn
Kỹ sư gửi yêu cầu hoàn ứng chi phí cloud trên Jira (dự án PLAT) trong vòng 7 ngày kể từ ngày thanh toán, kèm hóa đơn điện tử của nhà cung cấp.

## 3. Phê duyệt
Khoản dưới 5 triệu đồng do Engineering Manager duyệt; từ 5 triệu đồng trở lên cần thêm Head of Platform duyệt trước khi chuyển sang phòng Tài chính.
""",
        qa=[
            (
                "Kỹ sư trả tiền cloud bằng thẻ cá nhân phải gửi yêu cầu hoàn ứng trong bao lâu?",
                "Trong vòng 7 ngày kể từ ngày thanh toán, gửi trên Jira dự án PLAT.",
                "trong vòng 7 ngày kể từ ngày thanh toán",
            ),
            (
                "Ai duyệt khoản hoàn ứng chi phí cloud 3 triệu đồng của kỹ sư?",
                "Engineering Manager (khoản dưới 5 triệu đồng).",
                "Khoản dưới 5 triệu đồng do Engineering Manager duyệt",
            ),
        ],
    ),
    DocSpec(
        slug="huong-dan-van-phong-chi-nhanh-ha-noi",
        title="Hướng dẫn sử dụng văn phòng chi nhánh Hà Nội",
        department=None,
        fmt="md",
        issued="2026-02-15",
        version="1.0",
        owner="Văn phòng chi nhánh Hà Nội",
        body="""
## 1. Địa điểm
Chi nhánh Hà Nội đặt tại tầng 9, tòa nhà Thành Công, quận Cầu Giấy.

## 2. Phòng họp
Phòng họp tại chi nhánh Hà Nội được đặt tối đa 1 giờ mỗi lượt qua lịch Google.

## 3. Mạng Wi-Fi
Khách đến chi nhánh Hà Nội dùng mạng PNT-HN-Guest; mật khẩu do bảo vệ tầng 1 cung cấp.
""",
        qa=[
            (
                "Khách đến chi nhánh Hà Nội dùng Wi-Fi nào?",
                "Mạng PNT-HN-Guest, mật khẩu do bảo vệ tầng 1 cung cấp.",
                "Khách đến chi nhánh Hà Nội dùng mạng PNT-HN-Guest",
            ),
        ],
    ),
]
