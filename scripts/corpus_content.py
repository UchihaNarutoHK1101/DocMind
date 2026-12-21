# ruff: noqa: E501
"""Content of the sample corpus for the fictional company "Phuong Nam Tech".

Every document is written in Vietnamese with a tiny Markdown-like body:

- ``## Heading`` starts a section (``### Heading`` a sub-section)
- consecutive non-blank lines form one paragraph
- lines starting with ``- `` form a bullet list
- lines starting with ``|`` form a table (the second line must be a ``|---|`` separator)

Each document also carries ``qa`` seeds: ``(question, answer, evidence)``. ``evidence`` must be
an exact substring of the body; ``build_corpus.py`` checks this and resolves the section and page
so the seeds can be turned into the golden eval set (task E1) later.

All names, numbers, tax codes and domains are invented.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DocSpec:
    slug: str
    title: str
    department: str | None  # "hr" | "finance" | "engineering" | None for public documents
    fmt: str  # "pdf" | "docx" | "md"
    issued: str  # ISO date the document was issued
    version: str
    owner: str
    body: str
    qa: list[tuple[str, str, str]] = field(default_factory=list)

    @property
    def visibility(self) -> str:
        return "public" if self.department is None else "department"


COMPANY = "Công ty Cổ phần Công nghệ Phương Nam (Phương Nam Tech)"

DOCS: list[DocSpec] = [
    # ------------------------------------------------------------------ HR
    DocSpec(
        slug="so-tay-nhan-vien",
        title="Sổ tay nhân viên Phương Nam Tech",
        department="hr",
        fmt="pdf",
        issued="2026-01-05",
        version="3.2",
        owner="Phòng Nhân sự",
        body="""
## 1. Giới thiệu sổ tay
Sổ tay này tổng hợp các quy định cơ bản mà mọi nhân viên Phương Nam Tech cần nắm trong năm đầu làm việc.
Khi sổ tay mâu thuẫn với một chính sách chi tiết, chính sách chi tiết được ưu tiên áp dụng.
Mọi thắc mắc gửi về hộp thư hr@phuongnam-tech.example hoặc gặp trực tiếp chuyên viên nhân sự phụ trách khối.

## 2. Thời gian làm việc
Giờ làm việc chính thức từ 8 giờ 30 đến 17 giờ 30, từ thứ Hai đến thứ Sáu, nghỉ trưa từ 12 giờ đến 13 giờ.
Nhân viên được linh hoạt giờ vào trong khoảng 7 giờ 30 đến 9 giờ 30, miễn là đủ 8 giờ làm việc mỗi ngày.
Đi muộn quá 3 lần trong một tháng mà không báo trước sẽ được quản lý trực tiếp nhắc nhở bằng văn bản.
- Chấm công bằng ứng dụng PN-HR trên điện thoại hoặc thẻ từ tại văn phòng.
- Làm thêm giờ phải được quản lý duyệt trước trên PN-HR; giờ làm thêm ngày thường tính 150% lương giờ.
- Làm thêm vào ngày nghỉ hằng tuần tính 200%, vào ngày lễ Tết tính 300% lương giờ.

## 3. Trang phục và văn hóa
Trang phục hằng ngày là lịch sự, thoải mái; khi gặp khách hàng nhân viên mặc áo có cổ và giày kín mũi.
Thứ Sáu là ngày "Casual Friday", nhân viên được mặc áo thun đồng phục của công ty.
Bốn giá trị cốt lõi của Phương Nam Tech là Chính trực, Khách hàng là trung tâm, Học hỏi liên tục và Cùng nhau thắng.

## 4. Kênh liên lạc nội bộ
Kênh trao đổi chính là Slack; email dùng cho trao đổi với khách hàng và các thông báo chính thức.
Nhân viên phải phản hồi tin nhắn Slack trực tiếp trong giờ làm việc trong vòng 4 giờ.
Thông báo toàn công ty được đăng tại kênh #thong-bao và bản tin nội bộ phát hành vào tuần đầu mỗi tháng.
""",
        qa=[
            (
                "Giờ làm việc chính thức của công ty là mấy giờ?",
                "Từ 8 giờ 30 đến 17 giờ 30, thứ Hai đến thứ Sáu, nghỉ trưa 12 giờ đến 13 giờ.",
                "Giờ làm việc chính thức từ 8 giờ 30 đến 17 giờ 30",
            ),
            (
                "Làm thêm giờ vào ngày lễ được tính bao nhiêu phần trăm lương?",
                "300% lương giờ.",
                "vào ngày lễ Tết tính 300% lương giờ",
            ),
            (
                "Giá trị cốt lõi của công ty gồm những gì?",
                "Chính trực, Khách hàng là trung tâm, Học hỏi liên tục và Cùng nhau thắng.",
                "Chính trực, Khách hàng là trung tâm, Học hỏi liên tục và Cùng nhau thắng",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-nghi-phep",
        title="Chính sách nghỉ phép năm 2026",
        department="hr",
        fmt="docx",
        issued="2026-01-02",
        version="2.0",
        owner="Phòng Nhân sự",
        body="""
## 1. Phạm vi áp dụng
Chính sách áp dụng cho nhân viên chính thức có hợp đồng lao động từ 12 tháng trở lên.
Nhân viên thử việc chưa được hưởng phép năm nhưng được nghỉ không lương tối đa 3 ngày trong thời gian thử việc.

## 2. Số ngày phép năm
Mỗi nhân viên chính thức được hưởng 12 ngày phép năm có hưởng lương.
Cứ đủ 5 năm làm việc liên tục, số ngày phép năm được cộng thêm 1 ngày.
Phép năm được tính theo tỷ lệ số tháng làm việc thực tế đối với nhân viên vào làm giữa năm.

## 3. Chuyển phép sang năm sau
Số ngày phép chưa dùng hết được chuyển sang năm sau tối đa 5 ngày.
Số ngày phép chuyển sang phải được sử dụng trước ngày 31/3 của năm sau, quá hạn sẽ bị hủy và không quy đổi thành tiền.
Riêng khi nghỉ việc, ngày phép chưa dùng của năm hiện tại được thanh toán bằng tiền theo lương cơ bản.

## 4. Các loại nghỉ khác
- Nghỉ kết hôn: 3 ngày có hưởng lương; con kết hôn: 1 ngày.
- Nghỉ tang cha mẹ, vợ chồng, con: 3 ngày có hưởng lương.
- Nghỉ ốm: hưởng chế độ bảo hiểm xã hội, cần giấy xác nhận của cơ sở y tế khi nghỉ từ 2 ngày trở lên.
- Nghỉ thai sản: 6 tháng theo luật; công ty hỗ trợ thêm 2 triệu đồng khi sinh con.
- Nhân viên nam được nghỉ 5 ngày có hưởng lương khi vợ sinh con.

## 5. Quy trình xin nghỉ
Nhân viên tạo đơn trên PN-HR ít nhất 3 ngày làm việc trước ngày nghỉ đối với kỳ nghỉ từ 1 đến 2 ngày.
Kỳ nghỉ từ 3 ngày trở lên phải đăng ký trước ít nhất 2 tuần và được quản lý trực tiếp phê duyệt.
Trường hợp khẩn cấp, nhân viên báo quản lý qua điện thoại và bổ sung đơn trong vòng 2 ngày làm việc.
""",
        qa=[
            (
                "Nhân viên chính thức có bao nhiêu ngày phép năm?",
                "12 ngày phép năm có hưởng lương, cộng thêm 1 ngày sau mỗi 5 năm làm việc liên tục.",
                "được hưởng 12 ngày phép năm có hưởng lương",
            ),
            (
                "Phép năm chưa dùng hết có được chuyển sang năm sau không?",
                "Có, tối đa 5 ngày và phải dùng trước ngày 31/3 năm sau.",
                "phải được sử dụng trước ngày 31/3 của năm sau",
            ),
            (
                "Xin nghỉ 4 ngày thì phải đăng ký trước bao lâu?",
                "Ít nhất 2 tuần và được quản lý trực tiếp phê duyệt.",
                "phải đăng ký trước ít nhất 2 tuần",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-tuyen-dung",
        title="Quy trình tuyển dụng và giới thiệu ứng viên",
        department="hr",
        fmt="md",
        issued="2026-03-10",
        version="1.4",
        owner="Bộ phận Tuyển dụng",
        body="""
## 1. Yêu cầu tuyển dụng
Trưởng bộ phận tạo yêu cầu tuyển dụng (headcount request) trên PN-HR, ghi rõ vị trí, cấp bậc và ngân sách lương.
Yêu cầu phải được Giám đốc khối và Giám đốc Nhân sự phê duyệt trước khi đăng tin.
Vị trí ngoài kế hoạch nhân sự năm cần thêm phê duyệt của Tổng Giám đốc.

## 2. Các vòng phỏng vấn
Quy trình chuẩn gồm 4 vòng: sàng lọc hồ sơ, phỏng vấn qua điện thoại với HR, phỏng vấn chuyên môn và phỏng vấn văn hóa với quản lý cấp cao.
Vị trí kỹ sư có thêm bài kiểm tra kỹ thuật làm tại nhà, thời hạn nộp là 3 ngày.
Bộ phận tuyển dụng cam kết phản hồi kết quả cho ứng viên trong vòng 5 ngày làm việc sau mỗi vòng.

## 3. Thư mời nhận việc
Thư mời được gửi sau khi kiểm tra tham chiếu với ít nhất 2 người từng làm việc cùng ứng viên.
Ứng viên có 7 ngày để phản hồi thư mời nhận việc.
Thời gian thử việc là 60 ngày đối với mọi vị trí, trừ vị trí quản lý là 180 ngày.

## 4. Chương trình giới thiệu ứng viên
Nhân viên giới thiệu ứng viên thành công nhận thưởng sau khi ứng viên hoàn thành thử việc.
| Cấp bậc ứng viên | Mức thưởng |
|---|---|
| Fresher, Junior | 5.000.000 đồng |
| Middle | 8.000.000 đồng |
| Senior, Lead | 10.000.000 đồng |
| Quản lý | 15.000.000 đồng |
Thưởng giới thiệu không áp dụng cho trưởng bộ phận tuyển dụng của chính vị trí đó và nhân viên phòng Nhân sự.
""",
        qa=[
            (
                "Thưởng giới thiệu ứng viên Senior là bao nhiêu?",
                "10.000.000 đồng, trả sau khi ứng viên hoàn thành thử việc.",
                "| Senior, Lead | 10.000.000 đồng |",
            ),
            (
                "Quy trình phỏng vấn gồm mấy vòng?",
                "4 vòng: sàng lọc hồ sơ, phỏng vấn điện thoại với HR, phỏng vấn chuyên môn, phỏng vấn văn hóa.",
                "Quy trình chuẩn gồm 4 vòng",
            ),
            (
                "Thời gian thử việc của vị trí quản lý là bao lâu?",
                "180 ngày.",
                "trừ vị trí quản lý là 180 ngày",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-lam-viec-tu-xa",
        title="Chính sách làm việc kết hợp (hybrid) và từ xa",
        department="hr",
        fmt="pdf",
        issued="2026-02-15",
        version="1.1",
        owner="Phòng Nhân sự",
        body="""
## 1. Mô hình làm việc kết hợp
Từ tháng 3/2026, Phương Nam Tech áp dụng mô hình hybrid: nhân viên được làm việc từ xa tối đa 2 ngày mỗi tuần.
Thứ Ba và thứ Năm là ngày "có mặt tại văn phòng" bắt buộc để các nhóm họp trực tiếp.
Nhân viên trong thời gian thử việc làm việc tại văn phòng toàn thời gian.

## 2. Giờ cộng tác bắt buộc
Khi làm việc từ xa, nhân viên phải trực tuyến trên Slack trong khung giờ cộng tác từ 10 giờ đến 15 giờ.
Nhân viên bật camera trong các cuộc họp nhóm và họp với khách hàng.

## 3. Phụ cấp làm việc từ xa
- Phụ cấp internet: 300.000 đồng mỗi tháng, trả cùng kỳ lương.
- Hỗ trợ mua ghế công thái học hoặc màn hình một lần: tối đa 3.000.000 đồng, có hóa đơn.
- Công ty không hỗ trợ tiền điện và chi phí thuê không gian làm việc chung.

## 4. Làm việc từ xa dài hạn
Nhân viên muốn làm việc từ xa liên tục hơn 2 tuần (ví dụ về quê chăm người thân) cần nộp đề xuất trên PN-HR.
Đề xuất được quản lý trực tiếp và Giám đốc Nhân sự cùng phê duyệt; tối đa 1 tháng mỗi năm.
Làm việc từ nước ngoài không được phép vì lý do bảo mật dữ liệu khách hàng.
""",
        qa=[
            (
                "Mỗi tuần được làm việc từ xa mấy ngày?",
                "Tối đa 2 ngày mỗi tuần; thứ Ba và thứ Năm bắt buộc có mặt tại văn phòng.",
                "làm việc từ xa tối đa 2 ngày mỗi tuần",
            ),
            (
                "Phụ cấp internet khi làm việc từ xa là bao nhiêu?",
                "300.000 đồng mỗi tháng.",
                "Phụ cấp internet: 300.000 đồng mỗi tháng",
            ),
            (
                "Có được làm việc từ nước ngoài không?",
                "Không, vì lý do bảo mật dữ liệu khách hàng.",
                "Làm việc từ nước ngoài không được phép",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-onboarding",
        title="Quy trình hội nhập nhân viên mới (onboarding)",
        department="hr",
        fmt="docx",
        issued="2026-01-20",
        version="2.3",
        owner="Phòng Nhân sự",
        body="""
## 1. Trước ngày đầu tiên
HR gửi email chào mừng kèm lịch tuần đầu cho nhân viên mới trước ngày bắt đầu ít nhất 3 ngày làm việc.
Bộ phận IT chuẩn bị laptop, tài khoản email, Slack và PN-HR trước ngày đầu tiên.
Quản lý trực tiếp chỉ định một "buddy" là đồng nghiệp cùng nhóm để hỗ trợ trong 60 ngày đầu.

## 2. Ngày đầu tiên
- 8 giờ 30: đón tiếp tại quầy lễ tân tầng 5, nhận thẻ nhân viên và laptop.
- 9 giờ 00: buổi định hướng với HR về nội quy, phúc lợi và an toàn thông tin.
- 11 giờ 00: gặp quản lý trực tiếp để thống nhất mục tiêu 30-60 ngày.
- 12 giờ 00: ăn trưa cùng nhóm, chi phí do công ty chi trả.

## 3. Tuần đầu tiên
Nhân viên mới hoàn thành 3 khóa học bắt buộc trên PN-Learn: An toàn thông tin, Quy tắc ứng xử và Phòng chống quấy rối.
Các khóa học bắt buộc phải hoàn thành trong vòng 5 ngày làm việc kể từ ngày bắt đầu.

## 4. Đánh giá thử việc
Sau 30 ngày, quản lý và nhân viên có buổi đánh giá giữa kỳ thử việc.
Kết quả thử việc được thông báo bằng văn bản ít nhất 3 ngày trước khi kết thúc thời gian thử việc 60 ngày.
Nhân viên đạt thử việc được ký hợp đồng lao động chính thức thời hạn 12 tháng.
""",
        qa=[
            (
                "Nhân viên mới phải hoàn thành những khóa học bắt buộc nào?",
                "An toàn thông tin, Quy tắc ứng xử và Phòng chống quấy rối, trong vòng 5 ngày làm việc.",
                "An toàn thông tin, Quy tắc ứng xử và Phòng chống quấy rối",
            ),
            (
                "Buddy hỗ trợ nhân viên mới trong bao lâu?",
                "Trong 60 ngày đầu.",
                "để hỗ trợ trong 60 ngày đầu",
            ),
        ],
    ),
    DocSpec(
        slug="danh-gia-hieu-suat",
        title="Quy trình đánh giá hiệu suất và điều chỉnh lương",
        department="hr",
        fmt="md",
        issued="2026-04-01",
        version="1.0",
        owner="Phòng Nhân sự",
        body="""
## 1. Chu kỳ đánh giá
Phương Nam Tech đặt mục tiêu theo OKR hằng quý và đánh giá hiệu suất chính thức 2 lần mỗi năm, vào tháng 6 và tháng 12.
Kỳ đánh giá tháng 12 gắn với quyết định điều chỉnh lương, có hiệu lực từ ngày 1/1 năm sau.

## 2. Thang đánh giá
| Mức | Tên gọi | Tỷ lệ phân bổ khuyến nghị |
|---|---|---|
| 5 | Vượt xa kỳ vọng | Tối đa 10% |
| 4 | Vượt kỳ vọng | Khoảng 25% |
| 3 | Đạt kỳ vọng | Khoảng 50% |
| 2 | Cần cải thiện | Khoảng 10% |
| 1 | Không đạt | Dưới 5% |
Nhân viên nhận mức 1 hoặc 2 sẽ tham gia kế hoạch cải thiện hiệu suất (PIP) trong 60 ngày.

## 3. Điều chỉnh lương theo kết quả
- Mức 5: tăng lương từ 12% đến 15%.
- Mức 4: tăng lương từ 8% đến 11%.
- Mức 3: tăng lương từ 4% đến 6%.
- Mức 1 và 2: không tăng lương trong kỳ.
Thưởng tháng 13 được trả trước Tết Nguyên đán và không phụ thuộc vào mức đánh giá.

## 4. Khiếu nại kết quả
Nhân viên không đồng ý với kết quả có thể gửi khiếu nại tới HR Business Partner trong vòng 10 ngày làm việc.
Hội đồng gồm Giám đốc khối và Giám đốc Nhân sự xem xét và trả lời trong 15 ngày làm việc.
""",
        qa=[
            (
                "Đánh giá hiệu suất diễn ra mấy lần một năm?",
                "2 lần, vào tháng 6 và tháng 12.",
                "2 lần mỗi năm, vào tháng 6 và tháng 12",
            ),
            (
                "Nhân viên đạt mức 4 được tăng lương bao nhiêu?",
                "Từ 8% đến 11%.",
                "Mức 4: tăng lương từ 8% đến 11%.",
            ),
            (
                "Nhận mức đánh giá 2 thì sao?",
                "Tham gia kế hoạch cải thiện hiệu suất (PIP) 60 ngày và không tăng lương trong kỳ.",
                "kế hoạch cải thiện hiệu suất (PIP) trong 60 ngày",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-phuc-loi",
        title="Chính sách phúc lợi nhân viên 2026",
        department="hr",
        fmt="pdf",
        issued="2026-01-10",
        version="4.0",
        owner="Phòng Nhân sự",
        body="""
## 1. Bảo hiểm sức khỏe
Ngoài bảo hiểm bắt buộc, nhân viên chính thức được mua gói bảo hiểm sức khỏe Bảo Tín Vàng.
Hạn mức nội trú 200 triệu đồng mỗi năm, ngoại trú 20 triệu đồng mỗi năm, nha khoa 5 triệu đồng mỗi năm.
Nhân viên có thể mua thêm cho vợ/chồng và con với giá ưu đãi, công ty hỗ trợ 50% phí.

## 2. Khám sức khỏe định kỳ
Công ty tổ chức khám sức khỏe định kỳ mỗi năm một lần vào tháng 9 tại Bệnh viện Đa khoa Phương Đông (giả định).
Nhân viên vắng mặt có thể khám bù trong tháng 10 theo lịch HR thông báo.

## 3. Các khoản hỗ trợ
- Quà sinh nhật: 500.000 đồng.
- Hiếu, hỷ của nhân viên: 2.000.000 đồng; của bố mẹ, vợ/chồng, con: 1.000.000 đồng.
- Hỗ trợ ăn trưa: 40.000 đồng mỗi ngày làm việc tại văn phòng.
- Phụ cấp gửi xe: 150.000 đồng mỗi tháng.

## 4. Hoạt động gắn kết
Công ty tổ chức du lịch hè (company trip) mỗi năm một lần, thường vào tháng 7, kinh phí tối đa 6 triệu đồng mỗi người.
Mỗi nhóm có ngân sách teambuilding 300.000 đồng mỗi người mỗi quý.
Tiệc cuối năm (Year End Party) được tổ chức vào tuần thứ hai của tháng 1.
""",
        qa=[
            (
                "Hạn mức bảo hiểm nội trú là bao nhiêu?",
                "200 triệu đồng mỗi năm.",
                "Hạn mức nội trú 200 triệu đồng mỗi năm",
            ),
            (
                "Khám sức khỏe định kỳ vào tháng mấy?",
                "Tháng 9, có thể khám bù trong tháng 10.",
                "mỗi năm một lần vào tháng 9",
            ),
            (
                "Ngân sách teambuilding của mỗi nhóm là bao nhiêu?",
                "300.000 đồng mỗi người mỗi quý.",
                "ngân sách teambuilding 300.000 đồng mỗi người mỗi quý",
            ),
        ],
    ),
    DocSpec(
        slug="quy-dinh-dao-tao",
        title="Quy định về đào tạo và phát triển",
        department="hr",
        fmt="docx",
        issued="2026-02-01",
        version="1.2",
        owner="Phòng Nhân sự",
        body="""
## 1. Ngân sách đào tạo cá nhân
Mỗi nhân viên chính thức có ngân sách đào tạo 8.000.000 đồng mỗi năm cho khóa học, sách và chứng chỉ chuyên môn.
Ngân sách không cộng dồn sang năm sau và không quy đổi thành tiền mặt.

## 2. Đăng ký khóa học
Nhân viên gửi đề xuất trên PN-Learn, nêu nội dung khóa học và mức độ liên quan tới công việc.
Quản lý trực tiếp phê duyệt trong 5 ngày làm việc; khóa học trên 20 triệu đồng cần thêm phê duyệt của Giám đốc khối.

## 3. Cam kết làm việc
Với khóa học hoặc chứng chỉ có chi phí trên 20 triệu đồng, nhân viên ký cam kết làm việc tối thiểu 12 tháng sau khi hoàn thành.
Nếu nghỉ việc trước thời hạn cam kết, nhân viên hoàn trả chi phí theo tỷ lệ thời gian còn lại.

## 4. Chương trình nội bộ
- Tech Talk mỗi thứ Sáu tuần cuối tháng, 16 giờ đến 17 giờ.
- Chương trình mentor cho nhân viên cấp Junior kéo dài 6 tháng.
- Thưởng 2.000.000 đồng khi đạt chứng chỉ AWS, Azure hoặc GCP cấp Associate trở lên.
""",
        qa=[
            (
                "Ngân sách đào tạo mỗi nhân viên là bao nhiêu một năm?",
                "8.000.000 đồng mỗi năm, không cộng dồn.",
                "ngân sách đào tạo 8.000.000 đồng mỗi năm",
            ),
            (
                "Khóa học trên 20 triệu thì phải cam kết gì?",
                "Cam kết làm việc tối thiểu 12 tháng sau khi hoàn thành, nghỉ sớm phải hoàn trả theo tỷ lệ.",
                "cam kết làm việc tối thiểu 12 tháng",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-nghi-viec",
        title="Quy trình nghỉ việc và bàn giao",
        department="hr",
        fmt="md",
        issued="2026-05-12",
        version="1.1",
        owner="Phòng Nhân sự",
        body="""
## 1. Thời hạn báo trước
- Hợp đồng xác định thời hạn: báo trước ít nhất 30 ngày.
- Hợp đồng không xác định thời hạn: báo trước ít nhất 45 ngày.
- Trong thời gian thử việc: báo trước 3 ngày làm việc.
Đơn nghỉ việc được nộp trên PN-HR và gửi đồng thời cho quản lý trực tiếp.

## 2. Bàn giao công việc
Nhân viên lập biên bản bàn giao gồm tài liệu, mã nguồn, tài khoản và công việc đang dang dở.
Quản lý trực tiếp xác nhận biên bản bàn giao chậm nhất 2 ngày làm việc trước ngày làm việc cuối cùng.
Thiết bị (laptop, thẻ nhân viên, thẻ gửi xe) được trả cho bộ phận IT và Hành chính vào ngày làm việc cuối cùng.

## 3. Phỏng vấn nghỉ việc
HR tổ chức buổi phỏng vấn nghỉ việc (exit interview) khoảng 30 phút để ghi nhận góp ý.
Nội dung phỏng vấn được bảo mật và chỉ dùng để cải thiện môi trường làm việc.

## 4. Quyết toán
Lương, phép năm chưa dùng và các khoản khác được thanh toán trong vòng 14 ngày kể từ ngày nghỉ việc.
Sổ bảo hiểm xã hội được chốt và trả lại cho nhân viên trong vòng 30 ngày.
""",
        qa=[
            (
                "Nghỉ việc với hợp đồng không xác định thời hạn phải báo trước bao lâu?",
                "Ít nhất 45 ngày.",
                "Hợp đồng không xác định thời hạn: báo trước ít nhất 45 ngày",
            ),
            (
                "Sau khi nghỉ việc bao lâu thì nhận được lương quyết toán?",
                "Trong vòng 14 ngày kể từ ngày nghỉ việc.",
                "được thanh toán trong vòng 14 ngày kể từ ngày nghỉ việc",
            ),
        ],
    ),
    DocSpec(
        slug="khung-luong-2026",
        title="Khung lương theo cấp bậc năm 2026 (MẬT)",
        department="hr",
        fmt="pdf",
        issued="2026-01-03",
        version="1.0",
        owner="Giám đốc Nhân sự Phạm Ngọc Lan",
        body="""
## 1. Nguyên tắc
Tài liệu này thuộc loại Mật, chỉ phòng Nhân sự và ban lãnh đạo được truy cập.
Khung lương được rà soát hằng năm dựa trên khảo sát thị trường của quý 4 năm trước.
Lương đề nghị cho ứng viên mới không vượt quá điểm giữa (midpoint) của khung nếu không có phê duyệt của Giám đốc Nhân sự.

## 2. Khung lương khối Kỹ thuật (đồng/tháng, gross)
| Cấp bậc | Tối thiểu | Điểm giữa | Tối đa |
|---|---|---|---|
| L1 - Fresher | 9.000.000 | 11.000.000 | 13.000.000 |
| L2 - Junior | 13.000.000 | 17.000.000 | 21.000.000 |
| L3 - Middle | 21.000.000 | 27.000.000 | 33.000.000 |
| L4 - Senior | 33.000.000 | 42.000.000 | 50.000.000 |
| L5 - Lead | 48.000.000 | 58.000.000 | 68.000.000 |
| L6 - Principal | 65.000.000 | 78.000.000 | 92.000.000 |

## 3. Khung lương khối Vận hành
Khối Vận hành (Nhân sự, Tài chính, Hành chính) áp dụng hệ số 0,85 so với khung lương khối Kỹ thuật cùng cấp bậc.
Quỹ tăng lương năm 2026 được phê duyệt ở mức 7% tổng quỹ lương.
""",
        qa=[
            (
                "Khung lương Senior (L4) khối Kỹ thuật là bao nhiêu?",
                "Từ 33.000.000 đến 50.000.000 đồng/tháng, điểm giữa 42.000.000.",
                "| L4 - Senior | 33.000.000 | 42.000.000 | 50.000.000 |",
            ),
            (
                "Quỹ tăng lương năm 2026 là bao nhiêu?",
                "7% tổng quỹ lương.",
                "Quỹ tăng lương năm 2026 được phê duyệt ở mức 7% tổng quỹ lương",
            ),
        ],
    ),
    DocSpec(
        slug="quy-tac-ung-xu",
        title="Quy tắc ứng xử và phòng chống quấy rối nơi làm việc",
        department="hr",
        fmt="docx",
        issued="2025-11-01",
        version="2.1",
        owner="Phòng Nhân sự",
        body="""
## 1. Nguyên tắc chung
Mọi nhân viên đối xử tôn trọng với đồng nghiệp, khách hàng và đối tác, không phân biệt giới tính, tuổi tác, tôn giáo hay vùng miền.
Nhân viên không nhận quà tặng từ đối tác có giá trị trên 1.000.000 đồng; quà vượt mức phải báo cáo và nộp lại cho Hành chính.

## 2. Xung đột lợi ích
Nhân viên phải khai báo khi có người thân làm việc tại nhà cung cấp hoặc khách hàng mà mình trực tiếp làm việc cùng.
Việc làm thêm bên ngoài cho công ty cùng lĩnh vực phải được Giám đốc Nhân sự chấp thuận bằng văn bản.

## 3. Phòng chống quấy rối
Quấy rối bao gồm lời nói, cử chỉ, tin nhắn hoặc hình ảnh mang tính xúc phạm, đe dọa hoặc tình dục không mong muốn.
Nạn nhân hoặc người chứng kiến báo cáo qua đường dây nóng ẩn danh hoặc email ethics@phuongnam-tech.example.
Ban Đạo đức tiếp nhận và phản hồi trong vòng 2 ngày làm việc, hoàn tất điều tra trong vòng 30 ngày.

## 4. Xử lý vi phạm
Hình thức kỷ luật gồm khiển trách, kéo dài thời hạn nâng lương tối đa 6 tháng, cách chức và sa thải.
Hành vi trả đũa người báo cáo bị coi là vi phạm nghiêm trọng.
""",
        qa=[
            (
                "Có được nhận quà từ đối tác không?",
                "Không nhận quà trên 1.000.000 đồng; quà vượt mức phải báo cáo và nộp lại cho Hành chính.",
                "có giá trị trên 1.000.000 đồng",
            ),
            (
                "Báo cáo quấy rối thì bao lâu được phản hồi?",
                "Ban Đạo đức phản hồi trong 2 ngày làm việc và hoàn tất điều tra trong 30 ngày.",
                "phản hồi trong vòng 2 ngày làm việc, hoàn tất điều tra trong vòng 30 ngày",
            ),
        ],
    ),
    # ------------------------------------------------------------- Finance
    DocSpec(
        slug="quy-trinh-hoan-ung-chi-phi",
        title="Quy trình hoàn ứng chi phí (expense reimbursement)",
        department="finance",
        fmt="pdf",
        issued="2026-02-20",
        version="3.0",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Phạm vi
Quy trình áp dụng cho chi phí nhân viên tự chi trả phục vụ công việc: tiếp khách, đi lại, văn phòng phẩm, phần mềm cá nhân.
Chi phí công tác được hướng dẫn chi tiết trong Chính sách công tác phí.

## 2. Hồ sơ hoàn ứng
Nhân viên nộp đề nghị hoàn ứng trên hệ thống PN-Expense trong vòng 30 ngày kể từ ngày phát sinh chi phí.
Khoản chi từ 200.000 đồng trở lên phải có hóa đơn giá trị gia tăng (VAT) xuất đúng thông tin công ty.
Khoản chi dưới 200.000 đồng có thể dùng biên lai hoặc ảnh chụp hóa đơn bán lẻ.
Đề nghị nộp sau 30 ngày chỉ được xử lý khi có xác nhận của Kế toán trưởng.

## 3. Thẩm quyền phê duyệt
| Giá trị đề nghị | Người phê duyệt |
|---|---|
| Dưới 5.000.000 đồng | Quản lý trực tiếp |
| Từ 5.000.000 đến 20.000.000 đồng | Trưởng phòng |
| Trên 20.000.000 đồng | Giám đốc Tài chính (CFO) |

## 4. Thanh toán
Kế toán kiểm tra hồ sơ trong 3 ngày làm việc sau khi được phê duyệt.
Tiền hoàn ứng được chuyển khoản vào tài khoản lương hai lần mỗi tháng, vào ngày 15 và ngày cuối tháng.
Nếu ngày thanh toán trùng ngày nghỉ, việc thanh toán được thực hiện vào ngày làm việc liền trước.
""",
        qa=[
            (
                "Hạn nộp đề nghị hoàn ứng chi phí là bao lâu?",
                "Trong vòng 30 ngày kể từ ngày phát sinh chi phí.",
                "trong vòng 30 ngày kể từ ngày phát sinh chi phí",
            ),
            (
                "Ai phê duyệt khoản hoàn ứng 12 triệu đồng?",
                "Trưởng phòng (khoản từ 5 đến 20 triệu đồng).",
                "| Từ 5.000.000 đến 20.000.000 đồng | Trưởng phòng |",
            ),
            (
                "Khi nào nhận được tiền hoàn ứng?",
                "Chuyển khoản hai lần mỗi tháng, ngày 15 và ngày cuối tháng.",
                "vào ngày 15 và ngày cuối tháng",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-cong-tac-phi",
        title="Chính sách công tác phí trong nước và quốc tế",
        department="finance",
        fmt="docx",
        issued="2026-02-20",
        version="2.2",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Phê duyệt chuyến công tác
Mọi chuyến công tác phải được quản lý trực tiếp phê duyệt trên PN-Expense trước ngày đi ít nhất 5 ngày làm việc.
Công tác nước ngoài cần thêm phê duyệt của Giám đốc khối và phải đăng ký trước ít nhất 15 ngày.

## 2. Phụ cấp lưu trú (per diem)
| Khu vực | Phụ cấp mỗi ngày |
|---|---|
| Trong nước | 400.000 đồng |
| Đông Nam Á | 50 USD |
| Châu Á khác, Úc | 70 USD |
| Châu Âu, Mỹ | 90 USD |
Phụ cấp lưu trú dùng cho ăn uống và đi lại nội thành, không cần hóa đơn.

## 3. Khách sạn
- Hà Nội và TP. Hồ Chí Minh: tối đa 1.200.000 đồng mỗi đêm.
- Các tỉnh thành khác: tối đa 900.000 đồng mỗi đêm.
- Nước ngoài: tối đa 150 USD mỗi đêm.
Phần vượt trần do nhân viên tự chi trả trừ khi được CFO chấp thuận trước.

## 4. Phương tiện di chuyển
Vé máy bay hạng phổ thông được đặt qua đại lý của công ty là Vietsky Travel (giả định).
Chuyến bay có thời gian bay trên 6 giờ được đặt hạng phổ thông đặc biệt (premium economy).
Đi taxi hoặc xe công nghệ từ sân bay về khách sạn được hoàn ứng theo thực tế, có hóa đơn.
""",
        qa=[
            (
                "Phụ cấp lưu trú công tác trong nước là bao nhiêu?",
                "400.000 đồng mỗi ngày.",
                "| Trong nước | 400.000 đồng |",
            ),
            (
                "Trần tiền khách sạn khi công tác Hà Nội là bao nhiêu?",
                "Tối đa 1.200.000 đồng mỗi đêm.",
                "Hà Nội và TP. Hồ Chí Minh: tối đa 1.200.000 đồng mỗi đêm",
            ),
            (
                "Bay đi châu Âu có được ngồi premium economy không?",
                "Có, chuyến bay trên 6 giờ được đặt hạng phổ thông đặc biệt.",
                "Chuyến bay có thời gian bay trên 6 giờ",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-mua-sam",
        title="Quy trình mua sắm hàng hóa và dịch vụ",
        department="finance",
        fmt="md",
        issued="2026-03-01",
        version="1.3",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Đề nghị mua sắm
Bộ phận có nhu cầu tạo đề nghị mua sắm (purchase request) trên PN-Expense, kèm mô tả và dự toán chi phí.
Đề nghị phải nằm trong ngân sách đã duyệt của bộ phận; ngoài ngân sách cần CFO phê duyệt.

## 2. Yêu cầu báo giá
- Dưới 30.000.000 đồng: 1 báo giá.
- Từ 30.000.000 đến 200.000.000 đồng: tối thiểu 3 báo giá từ các nhà cung cấp khác nhau.
- Trên 200.000.000 đồng: tổ chức chào giá cạnh tranh, có hội đồng gồm CFO, Kế toán trưởng và trưởng bộ phận sử dụng.

## 3. Đơn đặt hàng
Phòng Tài chính phát hành đơn đặt hàng (PO) sau khi đề nghị được duyệt; không có PO thì không được thanh toán.
Nhà cung cấp mới phải được đăng ký trong danh mục với mã số thuế và tài khoản ngân hàng đã xác minh.

## 4. Nghiệm thu
Bộ phận sử dụng ký biên bản nghiệm thu trong vòng 5 ngày làm việc sau khi nhận hàng hoặc dịch vụ.
Thiết bị CNTT phải được bộ phận IT kiểm tra và dán mã tài sản trước khi bàn giao.
""",
        qa=[
            (
                "Mua thiết bị 50 triệu cần bao nhiêu báo giá?",
                "Tối thiểu 3 báo giá từ các nhà cung cấp khác nhau.",
                "tối thiểu 3 báo giá từ các nhà cung cấp khác nhau",
            ),
            (
                "Không có PO thì có được thanh toán không?",
                "Không, không có đơn đặt hàng (PO) thì không được thanh toán.",
                "không có PO thì không được thanh toán",
            ),
        ],
    ),
    DocSpec(
        slug="bao-cao-tai-chinh-q3-2026",
        title="Báo cáo kết quả kinh doanh quý 3 năm 2026 (nội bộ)",
        department="finance",
        fmt="pdf",
        issued="2026-10-15",
        version="1.0",
        owner="Giám đốc Tài chính Lê Thu Hà",
        body="""
## 1. Tóm tắt
Doanh thu quý 3/2026 đạt 48,6 tỷ đồng, tăng 18% so với cùng kỳ năm 2025 và đạt 97% kế hoạch quý.
Lợi nhuận gộp đạt 19,9 tỷ đồng, biên lợi nhuận gộp 41%.
EBITDA đạt 7,2 tỷ đồng; lợi nhuận sau thuế đạt 4,1 tỷ đồng.

## 2. Doanh thu theo mảng
| Mảng | Doanh thu (tỷ đồng) | Tăng trưởng so với cùng kỳ |
|---|---|---|
| Phát triển phần mềm theo yêu cầu | 27,4 | 9% |
| Nền tảng thanh toán PNPay | 14,8 | 41% |
| Dịch vụ tư vấn và bảo trì | 6,4 | 12% |
Nền tảng PNPay là mảng tăng trưởng nhanh nhất nhờ ký mới 3 khách hàng bán lẻ lớn.

## 3. Chi phí
Chi phí nhân sự chiếm 62% tổng chi phí hoạt động, tăng do tuyển thêm 24 kỹ sư trong quý.
Chi phí hạ tầng đám mây là 2,3 tỷ đồng, vượt ngân sách quý 8%.

## 4. Dòng tiền và triển vọng
Tiền và tương đương tiền cuối quý đạt 31,5 tỷ đồng; công nợ phải thu bình quân 52 ngày.
Ban lãnh đạo dự kiến doanh thu cả năm 2026 đạt 190 tỷ đồng.
""",
        qa=[
            (
                "Doanh thu quý 3/2026 là bao nhiêu?",
                "48,6 tỷ đồng, tăng 18% so với cùng kỳ.",
                "Doanh thu quý 3/2026 đạt 48,6 tỷ đồng",
            ),
            (
                "Mảng nào tăng trưởng nhanh nhất trong quý 3?",
                "Nền tảng thanh toán PNPay, tăng 41%.",
                "| Nền tảng thanh toán PNPay | 14,8 | 41% |",
            ),
            (
                "Chi phí cloud quý 3 vượt ngân sách bao nhiêu?",
                "Vượt 8%, tổng 2,3 tỷ đồng.",
                "vượt ngân sách quý 8%",
            ),
        ],
    ),
    DocSpec(
        slug="ke-hoach-ngan-sach-2027",
        title="Kế hoạch ngân sách năm 2027",
        department="finance",
        fmt="docx",
        issued="2026-11-28",
        version="0.9",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Mục tiêu tài chính 2027
Mục tiêu doanh thu năm 2027 là 235 tỷ đồng, tăng khoảng 24% so với ước thực hiện năm 2026.
Mục tiêu biên lợi nhuận gộp là 43% và biên EBITDA là 16%.

## 2. Phân bổ chi phí hoạt động
| Hạng mục | Ngân sách (tỷ đồng) |
|---|---|
| Nhân sự | 128 |
| Hạ tầng đám mây | 11 |
| Marketing và bán hàng | 14 |
| Văn phòng và hành chính | 9 |
| Đào tạo | 2,6 |
Tổng ngân sách chi phí hoạt động năm 2027 là 164,6 tỷ đồng.

## 3. Kế hoạch nhân sự
Dự kiến tăng thêm 45 nhân sự, trong đó 32 kỹ sư, nâng tổng số nhân viên lên khoảng 365 người.

## 4. Quy trình điều chỉnh ngân sách
Các bộ phận nộp đề xuất điều chỉnh ngân sách trước ngày 15 của tháng cuối mỗi quý.
Điều chỉnh vượt 10% ngân sách của một hạng mục cần Hội đồng quản trị phê duyệt.
""",
        qa=[
            (
                "Mục tiêu doanh thu năm 2027 là bao nhiêu?",
                "235 tỷ đồng.",
                "Mục tiêu doanh thu năm 2027 là 235 tỷ đồng",
            ),
            (
                "Ngân sách hạ tầng đám mây năm 2027 là bao nhiêu?",
                "11 tỷ đồng.",
                "| Hạ tầng đám mây | 11 |",
            ),
        ],
    ),
    DocSpec(
        slug="quy-dinh-thanh-toan-nha-cung-cap",
        title="Quy định thanh toán cho nhà cung cấp",
        department="finance",
        fmt="md",
        issued="2026-03-01",
        version="1.0",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Điều khoản thanh toán chuẩn
Điều khoản thanh toán mặc định là Net 30: thanh toán trong vòng 30 ngày kể từ ngày nhận hóa đơn hợp lệ.
Nhà cung cấp chiến lược có thể được áp dụng Net 15 khi có phê duyệt của CFO.

## 2. Lịch thanh toán
Phòng Tài chính chạy đợt thanh toán cho nhà cung cấp vào thứ Năm hằng tuần.
Hồ sơ đầy đủ nhận trước 12 giờ thứ Ba sẽ được đưa vào đợt thanh toán thứ Năm cùng tuần.

## 3. Hồ sơ thanh toán
- Hóa đơn điện tử hợp lệ.
- Đơn đặt hàng (PO) đã phê duyệt.
- Biên bản nghiệm thu có chữ ký của bộ phận sử dụng.
Thiếu một trong ba chứng từ trên, hồ sơ bị trả lại cho bộ phận đề nghị.

## 4. Tạm ứng cho nhà cung cấp
Tạm ứng tối đa 30% giá trị hợp đồng, yêu cầu bảo lãnh ngân hàng với hợp đồng trên 500 triệu đồng.
""",
        qa=[
            (
                "Công ty thanh toán cho nhà cung cấp vào ngày nào?",
                "Thứ Năm hằng tuần; hồ sơ phải nhận trước 12 giờ thứ Ba.",
                "vào thứ Năm hằng tuần",
            ),
            (
                "Điều khoản thanh toán mặc định là gì?",
                "Net 30, trong vòng 30 ngày kể từ ngày nhận hóa đơn hợp lệ.",
                "Điều khoản thanh toán mặc định là Net 30",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-quan-ly-tai-san",
        title="Chính sách quản lý tài sản cố định và công cụ dụng cụ",
        department="finance",
        fmt="pdf",
        issued="2025-12-15",
        version="1.5",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Phân loại tài sản
Tài sản có nguyên giá từ 30.000.000 đồng trở lên và thời gian sử dụng trên 1 năm được ghi nhận là tài sản cố định.
Tài sản có giá trị từ 10.000.000 đến dưới 30.000.000 đồng được quản lý là công cụ dụng cụ và phân bổ dần.

## 2. Thời gian khấu hao
| Loại tài sản | Thời gian khấu hao |
|---|---|
| Laptop, máy tính để bàn | 3 năm |
| Máy chủ, thiết bị mạng | 5 năm |
| Nội thất văn phòng | 5 năm |
| Phần mềm bản quyền vĩnh viễn | 3 năm |

## 3. Kiểm kê
Công ty kiểm kê toàn bộ tài sản mỗi năm một lần vào tháng 12, có đại diện Tài chính, Hành chính và IT.
Tài sản mất hoặc hư hỏng do lỗi cá nhân, nhân viên bồi thường theo giá trị còn lại.

## 4. Thanh lý
Laptop hết khấu hao được ưu tiên bán lại cho nhân viên đang sử dụng với giá 10% nguyên giá, sau khi IT xóa dữ liệu.
""",
        qa=[
            (
                "Laptop được khấu hao trong bao lâu?",
                "3 năm.",
                "| Laptop, máy tính để bàn | 3 năm |",
            ),
            (
                "Laptop hết khấu hao được xử lý thế nào?",
                "Ưu tiên bán lại cho nhân viên đang dùng với giá 10% nguyên giá sau khi IT xóa dữ liệu.",
                "với giá 10% nguyên giá",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-khoa-so-cuoi-thang",
        title="Quy trình khóa sổ kế toán cuối tháng",
        department="finance",
        fmt="docx",
        issued="2026-01-15",
        version="2.0",
        owner="Kế toán trưởng Võ Thị Mai",
        body="""
## 1. Lịch khóa sổ
Sổ sách của tháng được khóa chậm nhất vào ngày làm việc thứ 5 của tháng kế tiếp.
Báo cáo quản trị tháng được gửi ban lãnh đạo vào ngày làm việc thứ 7.

## 2. Các bước chính
- Ngày làm việc 1: chốt doanh thu và đối chiếu công nợ phải thu.
- Ngày làm việc 2: hạch toán lương, bảo hiểm và các khoản trích theo lương.
- Ngày làm việc 3: ghi nhận chi phí trích trước, chi phí hạ tầng đám mây theo hóa đơn nhà cung cấp.
- Ngày làm việc 4: đối chiếu ngân hàng và rà soát bút toán bất thường.
- Ngày làm việc 5: Kế toán trưởng duyệt và khóa kỳ trên phần mềm kế toán.

## 3. Yêu cầu với các bộ phận
Các bộ phận gửi hóa đơn và đề nghị thanh toán của tháng trước ngày 25 để được ghi nhận đúng kỳ.
Chi phí phát sinh sau ngày khóa sổ được ghi nhận vào kỳ kế tiếp.
""",
        qa=[
            (
                "Sổ kế toán tháng được khóa khi nào?",
                "Chậm nhất ngày làm việc thứ 5 của tháng kế tiếp.",
                "chậm nhất vào ngày làm việc thứ 5 của tháng kế tiếp",
            ),
            (
                "Các bộ phận phải gửi hóa đơn trước ngày nào?",
                "Trước ngày 25 của tháng.",
                "trước ngày 25 để được ghi nhận đúng kỳ",
            ),
        ],
    ),
    DocSpec(
        slug="huong-dan-xuat-hoa-don",
        title="Hướng dẫn thông tin xuất hóa đơn cho công ty",
        department="finance",
        fmt="md",
        issued="2026-01-02",
        version="1.0",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Thông tin xuất hóa đơn
Khi mua hàng hoặc dịch vụ cho công ty, nhân viên yêu cầu người bán xuất hóa đơn điện tử với thông tin sau:
- Tên đơn vị: Công ty Cổ phần Công nghệ Phương Nam.
- Mã số thuế: 0319990001 (số giả định dùng cho bộ dữ liệu mẫu).
- Địa chỉ: Tầng 5, Tòa nhà Sông Sài Gòn, Quận 7, TP. Hồ Chí Minh.
- Email nhận hóa đơn: invoice@phuongnam-tech.example.

## 2. Kiểm tra hóa đơn
Nhân viên kiểm tra tên đơn vị, mã số thuế và số tiền trước khi người bán phát hành hóa đơn.
Hóa đơn sai thông tin phải được người bán điều chỉnh hoặc thay thế, kế toán không chấp nhận hóa đơn viết tay.

## 3. Thời hạn
Hóa đơn phải được gửi về email nhận hóa đơn trong vòng 5 ngày kể từ ngày mua hàng.
""",
        qa=[
            (
                "Mã số thuế của công ty để xuất hóa đơn là gì?",
                "0319990001.",
                "Mã số thuế: 0319990001",
            ),
            (
                "Hóa đơn gửi về email nào?",
                "invoice@phuongnam-tech.example.",
                "invoice@phuongnam-tech.example",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-tam-ung",
        title="Chính sách tạm ứng cho nhân viên",
        department="finance",
        fmt="pdf",
        issued="2026-02-20",
        version="1.2",
        owner="Phòng Tài chính - Kế toán",
        body="""
## 1. Trường hợp được tạm ứng
Nhân viên được tạm ứng cho chuyến công tác, sự kiện hoặc mua sắm khẩn cấp đã được phê duyệt.
Không tạm ứng cho chi phí cá nhân hoặc ứng trước lương.

## 2. Hạn mức tạm ứng
Mỗi lần tạm ứng tối đa 20.000.000 đồng; trên mức này cần phê duyệt của CFO.
Nhân viên chỉ được tạm ứng lần mới khi đã quyết toán hết các khoản tạm ứng trước.

## 3. Quyết toán tạm ứng
Khoản tạm ứng phải được quyết toán trong vòng 10 ngày làm việc kể từ khi kết thúc chuyến công tác hoặc sự kiện.
Quá hạn quyết toán 30 ngày, số tiền chưa quyết toán sẽ được trừ vào lương tháng gần nhất.

## 4. Hoàn trả chênh lệch
Nếu chi tiêu thực tế thấp hơn số tạm ứng, nhân viên hoàn trả phần chênh lệch khi quyết toán.
Nếu chi tiêu thực tế cao hơn, phần chênh lệch được hoàn ứng theo Quy trình hoàn ứng chi phí.
""",
        qa=[
            (
                "Mỗi lần được tạm ứng tối đa bao nhiêu?",
                "20.000.000 đồng; trên mức này cần CFO phê duyệt.",
                "Mỗi lần tạm ứng tối đa 20.000.000 đồng",
            ),
            (
                "Tạm ứng công tác phải quyết toán trong bao lâu?",
                "Trong vòng 10 ngày làm việc kể từ khi kết thúc chuyến công tác.",
                "trong vòng 10 ngày làm việc kể từ khi kết thúc chuyến công tác",
            ),
        ],
    ),
    DocSpec(
        slug="bao-cao-chi-phi-cloud-2026",
        title="Báo cáo chi phí hạ tầng đám mây 10 tháng năm 2026",
        department="finance",
        fmt="docx",
        issued="2026-11-10",
        version="1.0",
        owner="Phòng Tài chính - Kế toán phối hợp nhóm Platform",
        body="""
## 1. Tổng quan
Tổng chi phí hạ tầng đám mây 10 tháng đầu năm 2026 là 8,1 tỷ đồng, bằng 92% ngân sách cả năm.
Nhà cung cấp chính là AWS chiếm 78% chi phí, phần còn lại là Google Cloud dùng cho phân tích dữ liệu.

## 2. Chi phí theo dịch vụ
| Dịch vụ | Tỷ lệ chi phí |
|---|---|
| Máy chủ EC2 và EKS | 46% |
| Cơ sở dữ liệu RDS | 21% |
| Lưu trữ S3 và sao lưu | 12% |
| Truyền dữ liệu | 9% |
| Khác | 12% |

## 3. Nguyên nhân vượt chi
Môi trường staging của PNPay chạy 24/7 thay vì chỉ trong giờ làm việc, gây lãng phí khoảng 95 triệu đồng mỗi tháng.
Nhật ký (log) được lưu 1 năm trong khi chính sách chỉ yêu cầu 90 ngày.

## 4. Kế hoạch tối ưu
Mục tiêu giảm 15% chi phí hằng tháng từ quý 1/2027 bằng cách tắt staging ngoài giờ, mua Savings Plans 1 năm và giảm thời gian lưu log về 90 ngày.
""",
        qa=[
            (
                "Mục tiêu giảm chi phí cloud năm 2027 là bao nhiêu?",
                "Giảm 15% chi phí hằng tháng từ quý 1/2027.",
                "Mục tiêu giảm 15% chi phí hằng tháng",
            ),
            (
                "Vì sao chi phí cloud vượt ngân sách?",
                "Staging PNPay chạy 24/7 (lãng phí khoảng 95 triệu/tháng) và log lưu 1 năm thay vì 90 ngày.",
                "Môi trường staging của PNPay chạy 24/7",
            ),
        ],
    ),
    # --------------------------------------------------------- Engineering
    DocSpec(
        slug="quy-trinh-code-review",
        title="Quy trình code review",
        department="engineering",
        fmt="md",
        issued="2026-02-03",
        version="2.0",
        owner="CTO Nguyễn Đức Anh",
        body="""
## 1. Nguyên tắc chung
Mọi thay đổi vào nhánh main phải đi qua pull request (PR); không ai được push trực tiếp lên main.
PR cần tối thiểu 2 approval, trong đó ít nhất 1 người thuộc nhóm sở hữu mã nguồn (CODEOWNERS).
Thay đổi liên quan đến thanh toán hoặc bảo mật cần thêm 1 approval từ nhóm Security.

## 2. Kích thước pull request
PR nên dưới 400 dòng thay đổi (không tính file sinh tự động); PR lớn hơn cần tách nhỏ hoặc giải thích trong mô tả.
Mô tả PR gồm: mục đích, cách kiểm thử và ảnh hưởng tới hệ thống khác.

## 3. Thời gian phản hồi
Người review phản hồi PR trong vòng 1 ngày làm việc kể từ khi được giao.
PR không có phản hồi sau 2 ngày làm việc được báo lên kênh #eng-review để trưởng nhóm điều phối.

## 4. Tiêu chí review
- CI xanh: lint, unit test, kiểm tra bảo mật phụ thuộc.
- Độ phủ test của mã mới không thấp hơn 80%.
- Không chứa secret, khóa API hoặc dữ liệu khách hàng thật.
- Đặt tên rõ ràng, có log và xử lý lỗi phù hợp.
""",
        qa=[
            (
                "Một PR cần bao nhiêu approval?",
                "Tối thiểu 2 approval, ít nhất 1 người thuộc CODEOWNERS; thay đổi thanh toán hoặc bảo mật cần thêm 1 approval từ Security.",
                "PR cần tối thiểu 2 approval",
            ),
            (
                "Người review phải phản hồi PR trong bao lâu?",
                "Trong vòng 1 ngày làm việc.",
                "phản hồi PR trong vòng 1 ngày làm việc",
            ),
            ("Độ phủ test tối thiểu cho mã mới là bao nhiêu?", "80%.", "không thấp hơn 80%"),
        ],
    ),
    DocSpec(
        slug="huong-dan-deploy-production",
        title="Hướng dẫn triển khai lên môi trường production",
        department="engineering",
        fmt="pdf",
        issued="2026-04-08",
        version="3.1",
        owner="Nhóm Platform - Hoàng Gia Bảo",
        body="""
## 1. Khung giờ triển khai
Triển khai production thường lệ được thực hiện vào thứ Ba và thứ Năm, từ 14 giờ đến 16 giờ.
Không triển khai vào thứ Sáu, cuối tuần và ngày trước ngày lễ, trừ bản vá khẩn cấp (hotfix).
Giai đoạn đóng băng cuối năm (code freeze) kéo dài từ ngày 20/12 đến ngày 3/1 năm sau.

## 2. Điều kiện trước khi triển khai
- Bản build đã chạy trên staging tối thiểu 24 giờ không có lỗi nghiêm trọng.
- Có ticket thay đổi (change request) được trưởng nhóm phê duyệt.
- Kế hoạch rollback được ghi trong ticket.
- Migration cơ sở dữ liệu tương thích ngược với phiên bản đang chạy.

## 3. Triển khai canary
Bản mới được triển khai canary cho 10% lưu lượng trong 30 phút đầu.
Nếu tỷ lệ lỗi 5xx vượt 1% hoặc độ trễ p95 tăng quá 20% so với bản cũ, hệ thống tự động rollback.
Sau 30 phút ổn định, lưu lượng tăng lên 50% rồi 100%.

## 4. Hotfix khẩn cấp
Hotfix ngoài khung giờ cần phê duyệt của người trực on-call và trưởng nhóm sản phẩm.
Mọi hotfix phải có ticket sự cố liên kết và được review lại trong buổi họp kỹ thuật kế tiếp.
""",
        qa=[
            (
                "Được deploy production vào những ngày nào?",
                "Thứ Ba và thứ Năm, từ 14 giờ đến 16 giờ.",
                "vào thứ Ba và thứ Năm, từ 14 giờ đến 16 giờ",
            ),
            (
                "Code freeze cuối năm kéo dài từ khi nào đến khi nào?",
                "Từ ngày 20/12 đến ngày 3/1 năm sau.",
                "từ ngày 20/12 đến ngày 3/1 năm sau",
            ),
            (
                "Khi nào canary tự động rollback?",
                "Khi tỷ lệ lỗi 5xx vượt 1% hoặc p95 tăng quá 20% so với bản cũ.",
                "Nếu tỷ lệ lỗi 5xx vượt 1%",
            ),
        ],
    ),
    DocSpec(
        slug="quy-trinh-xu-ly-su-co",
        title="Quy trình xử lý sự cố (incident management)",
        department="engineering",
        fmt="docx",
        issued="2026-03-18",
        version="2.4",
        owner="Nhóm Platform",
        body="""
## 1. Phân loại mức độ
| Mức | Mô tả | Thời gian phản hồi |
|---|---|---|
| SEV1 | Dịch vụ chính ngừng hoạt động hoặc rò rỉ dữ liệu | 15 phút |
| SEV2 | Một tính năng quan trọng lỗi, có cách khắc phục tạm | 30 phút |
| SEV3 | Lỗi ảnh hưởng nhỏ, một nhóm người dùng | 4 giờ |
| SEV4 | Lỗi giao diện, không ảnh hưởng nghiệp vụ | 2 ngày làm việc |

## 2. Vai trò khi xử lý sự cố
Incident Commander (IC) điều phối và ra quyết định; mặc định là người trực on-call chính.
Người phụ trách truyền thông cập nhật trạng thái cho khách hàng mỗi 30 phút với sự cố SEV1.
Kênh Slack riêng #inc-<ngày>-<tên> được tạo cho mỗi sự cố SEV1 và SEV2.

## 3. Báo cáo sau sự cố
Sự cố SEV1 và SEV2 bắt buộc có báo cáo postmortem theo nguyên tắc không đổ lỗi (blameless).
Postmortem hoàn thành trong vòng 5 ngày làm việc sau khi sự cố được khắc phục.
Các hành động khắc phục được tạo ticket và theo dõi trong cuộc họp vận hành hằng tuần.
""",
        qa=[
            (
                "Sự cố SEV1 phải phản hồi trong bao lâu?",
                "15 phút.",
                "| SEV1 | Dịch vụ chính ngừng hoạt động hoặc rò rỉ dữ liệu | 15 phút |",
            ),
            (
                "Postmortem phải hoàn thành trong bao lâu?",
                "Trong vòng 5 ngày làm việc sau khi sự cố được khắc phục.",
                "Postmortem hoàn thành trong vòng 5 ngày làm việc",
            ),
        ],
    ),
    DocSpec(
        slug="kien-truc-pnpay",
        title="Tài liệu kiến trúc nền tảng thanh toán PNPay",
        department="engineering",
        fmt="pdf",
        issued="2026-06-01",
        version="1.6",
        owner="Nhóm PNPay",
        body="""
## 1. Tổng quan hệ thống
PNPay là nền tảng thanh toán cho chuỗi bán lẻ, xử lý trung bình 1,2 triệu giao dịch mỗi ngày và đỉnh 450 giao dịch mỗi giây.
Hệ thống gồm 9 microservice viết bằng Go và Java, chạy trên Kubernetes (EKS) tại vùng AWS ap-southeast-1.

## 2. Các thành phần chính
- API Gateway: xác thực đối tác bằng mTLS và khóa API, giới hạn tốc độ theo đối tác.
- Payment Orchestrator: điều phối luồng thanh toán, bảo đảm idempotency theo mã giao dịch của đối tác.
- Ledger Service: sổ cái kép (double-entry) trên PostgreSQL, mọi bút toán không được sửa mà chỉ đảo.
- Reconciliation Job: đối soát với ngân hàng lúc 1 giờ sáng hằng ngày.

## 3. Luồng dữ liệu và hàng đợi
Các service giao tiếp bất đồng bộ qua Apache Kafka, giữ dữ liệu sự kiện 7 ngày.
Dữ liệu thẻ không được lưu trên hệ thống PNPay; việc mã hóa thẻ (tokenization) do cổng thanh toán đối tác đảm nhiệm.

## 4. Tính sẵn sàng
Hệ thống chạy trên 3 vùng sẵn sàng (availability zone), cơ sở dữ liệu có bản sao đọc và chuyển đổi dự phòng tự động.
Mục tiêu khả dụng của PNPay là 99,95% mỗi tháng.
""",
        qa=[
            (
                "PNPay xử lý bao nhiêu giao dịch mỗi ngày?",
                "Trung bình 1,2 triệu giao dịch mỗi ngày, đỉnh 450 giao dịch mỗi giây.",
                "1,2 triệu giao dịch mỗi ngày",
            ),
            (
                "PNPay có lưu dữ liệu thẻ không?",
                "Không; tokenization do cổng thanh toán đối tác đảm nhiệm.",
                "Dữ liệu thẻ không được lưu trên hệ thống PNPay",
            ),
            (
                "Mục tiêu khả dụng của PNPay là bao nhiêu?",
                "99,95% mỗi tháng.",
                "Mục tiêu khả dụng của PNPay là 99,95% mỗi tháng",
            ),
        ],
    ),
    DocSpec(
        slug="tieu-chuan-bao-mat-ky-thuat",
        title="Tiêu chuẩn bảo mật cho đội kỹ thuật",
        department="engineering",
        fmt="md",
        issued="2026-01-25",
        version="2.0",
        owner="Nhóm Security",
        body="""
## 1. Quản lý secret
Secret (mật khẩu cơ sở dữ liệu, khóa API, chứng chỉ) được lưu trong HashiCorp Vault, không lưu trong mã nguồn hay file cấu hình.
Secret của môi trường production được xoay vòng (rotate) tối thiểu 90 ngày một lần.
Phát hiện secret bị lộ phải báo nhóm Security trong vòng 1 giờ và thu hồi ngay.

## 2. Truy cập hệ thống
Mọi tài khoản truy cập hệ thống nội bộ bắt buộc bật xác thực đa yếu tố (MFA).
Quyền truy cập production được cấp theo yêu cầu (just-in-time), tối đa 8 giờ mỗi lần và được ghi log.
Quyền của nhân viên nghỉ việc bị thu hồi trong vòng 24 giờ.

## 3. Phụ thuộc và lỗ hổng
Pipeline CI quét lỗ hổng thư viện phụ thuộc ở mỗi PR.
Lỗ hổng mức Critical phải được vá trong 7 ngày, mức High trong 30 ngày.

## 4. Dữ liệu khách hàng
Không dùng dữ liệu khách hàng thật trên môi trường dev hoặc staging; dùng dữ liệu đã ẩn danh hóa.
""",
        qa=[
            (
                "Secret production phải rotate bao lâu một lần?",
                "Tối thiểu 90 ngày một lần.",
                "tối thiểu 90 ngày một lần",
            ),
            (
                "Lỗ hổng mức Critical phải được vá trong bao lâu?",
                "Trong 7 ngày.",
                "Lỗ hổng mức Critical phải được vá trong 7 ngày",
            ),
            (
                "Quyền truy cập production được cấp tối đa bao lâu?",
                "Theo yêu cầu (just-in-time), tối đa 8 giờ mỗi lần.",
                "tối đa 8 giờ mỗi lần",
            ),
        ],
    ),
    DocSpec(
        slug="quy-uoc-git",
        title="Quy ước Git, nhánh và commit",
        department="engineering",
        fmt="docx",
        issued="2026-02-03",
        version="1.3",
        owner="CTO Nguyễn Đức Anh",
        body="""
## 1. Mô hình nhánh
Đội kỹ thuật dùng mô hình trunk-based: nhánh main luôn ở trạng thái có thể triển khai.
Nhánh tính năng sống không quá 3 ngày; tính năng lớn được ẩn sau feature flag.

## 2. Đặt tên nhánh
- feature/<mã-ticket>-<mô-tả-ngắn>, ví dụ feature/PN-1234-refund-api.
- fix/<mã-ticket>-<mô-tả-ngắn> cho sửa lỗi.
- hotfix/<mã-ticket> cho bản vá khẩn cấp lên production.

## 3. Thông điệp commit
Commit theo chuẩn Conventional Commits: feat, fix, docs, refactor, test, chore.
Dòng tiêu đề không quá 72 ký tự, viết bằng tiếng Anh ở thể mệnh lệnh.

## 4. Gộp nhánh
PR được gộp bằng squash merge để lịch sử main gọn gàng.
Phiên bản phát hành được gắn tag theo Semantic Versioning, ví dụ v2.14.0.
""",
        qa=[
            (
                "Nhánh tính năng được sống tối đa bao lâu?",
                "Không quá 3 ngày; tính năng lớn ẩn sau feature flag.",
                "Nhánh tính năng sống không quá 3 ngày",
            ),
            ("PR được gộp theo cách nào?", "Squash merge.", "PR được gộp bằng squash merge"),
        ],
    ),
    DocSpec(
        slug="onboarding-ky-su",
        title="Hướng dẫn onboarding cho kỹ sư mới",
        department="engineering",
        fmt="md",
        issued="2026-05-05",
        version="1.8",
        owner="Nhóm Developer Experience",
        body="""
## 1. Tuần đầu tiên
Kỹ sư mới cài đặt môi trường phát triển theo kho mã dev-setup, mất khoảng nửa ngày.
Mục tiêu tuần đầu: gộp được ít nhất 1 PR nhỏ lên main (sửa tài liệu hoặc lỗi nhỏ).

## 2. Xin cấp quyền
- GitHub và Jira: cấp tự động khi tài khoản email được tạo.
- AWS môi trường dev: gửi yêu cầu trên kênh #access-request, duyệt bởi trưởng nhóm.
- Production: chỉ cấp sau khi hết thử việc và hoàn thành khóa Security Awareness.

## 3. Công cụ chuẩn
Đội dùng VS Code hoặc IntelliJ, Docker Desktop, kubectl và Terraform phiên bản ghi trong file .tool-versions.
Tài liệu kỹ thuật tập trung tại Confluence không gian ENG.

## 4. Lịch on-call
Kỹ sư mới tham gia lịch on-call ở vai trò quan sát (shadow) sau 3 tháng, và trực chính sau 6 tháng.
""",
        qa=[
            (
                "Khi nào kỹ sư mới được cấp quyền production?",
                "Sau khi hết thử việc và hoàn thành khóa Security Awareness.",
                "chỉ cấp sau khi hết thử việc và hoàn thành khóa Security Awareness",
            ),
            (
                "Bao lâu thì kỹ sư mới phải trực on-call chính?",
                "Sau 6 tháng (shadow sau 3 tháng).",
                "trực chính sau 6 tháng",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-on-call",
        title="Chính sách trực on-call và phụ cấp",
        department="engineering",
        fmt="pdf",
        issued="2026-03-18",
        version="1.4",
        owner="Nhóm Platform",
        body="""
## 1. Lịch trực
Mỗi nhóm dịch vụ có lịch trực luân phiên theo tuần, bắt đầu 10 giờ sáng thứ Hai.
Mỗi ca trực có 1 người trực chính và 1 người trực phụ; mỗi kỹ sư trực tối đa 1 tuần trong mỗi 4 tuần.

## 2. Trách nhiệm
Người trực chính xác nhận cảnh báo trên PagerDuty trong vòng 5 phút với cảnh báo mức cao.
Nếu người trực chính không xác nhận sau 10 phút, cảnh báo được chuyển cho người trực phụ rồi trưởng nhóm.
Người trực không uống rượu bia và luôn mang theo laptop có kết nối internet trong tuần trực.

## 3. Phụ cấp trực
- Phụ cấp trực: 1.500.000 đồng mỗi tuần trực chính, 700.000 đồng mỗi tuần trực phụ.
- Xử lý sự cố ngoài giờ: thêm 300.000 đồng mỗi sự cố.
- Xử lý sự cố sau 22 giờ được nghỉ bù nửa ngày vào ngày làm việc kế tiếp.

## 4. Bàn giao ca
Cuối ca, người trực ghi chú bàn giao gồm sự cố đang mở và cảnh báo cần theo dõi trên kênh #oncall-handover.
""",
        qa=[
            (
                "Phụ cấp trực on-call chính là bao nhiêu?",
                "1.500.000 đồng mỗi tuần, thêm 300.000 đồng mỗi sự cố xử lý ngoài giờ.",
                "1.500.000 đồng mỗi tuần trực chính",
            ),
            (
                "Người trực phải xác nhận cảnh báo trong bao lâu?",
                "Trong vòng 5 phút với cảnh báo mức cao.",
                "trong vòng 5 phút với cảnh báo mức cao",
            ),
            (
                "Xử lý sự cố lúc nửa đêm có được nghỉ bù không?",
                "Có, xử lý sau 22 giờ được nghỉ bù nửa ngày vào ngày làm việc kế tiếp.",
                "được nghỉ bù nửa ngày",
            ),
        ],
    ),
    DocSpec(
        slug="tieu-chuan-thiet-ke-api",
        title="Tiêu chuẩn thiết kế API",
        department="engineering",
        fmt="docx",
        issued="2026-04-22",
        version="1.1",
        owner="Hội đồng Kiến trúc",
        body="""
## 1. Quy ước chung
API công khai theo phong cách REST, dữ liệu JSON, tên trường dạng snake_case.
Phiên bản được đặt trong đường dẫn, ví dụ /v1/orders; thay đổi phá vỡ tương thích phải tăng phiên bản.
Phiên bản cũ được duy trì tối thiểu 6 tháng sau khi phiên bản mới phát hành.

## 2. Phân trang và lọc
Danh sách dùng phân trang theo con trỏ (cursor), tham số limit mặc định 20 và tối đa 100.
Thời gian trả về theo chuẩn ISO 8601, múi giờ UTC.

## 3. Lỗi
Lỗi trả về theo định dạng gồm code, message và request_id.
Lỗi xác thực trả mã 401, thiếu quyền trả 403, vượt giới hạn tốc độ trả 429.

## 4. Giới hạn tốc độ
Giới hạn mặc định là 100 yêu cầu mỗi phút cho mỗi khóa API; đối tác doanh nghiệp được nâng lên 1.000 yêu cầu mỗi phút.
""",
        qa=[
            (
                "Giới hạn tốc độ mặc định của API là bao nhiêu?",
                "100 yêu cầu mỗi phút cho mỗi khóa API, đối tác doanh nghiệp 1.000.",
                "100 yêu cầu mỗi phút cho mỗi khóa API",
            ),
            (
                "Phiên bản API cũ được duy trì bao lâu?",
                "Tối thiểu 6 tháng sau khi phiên bản mới phát hành.",
                "duy trì tối thiểu 6 tháng",
            ),
        ],
    ),
    DocSpec(
        slug="sla-slo-dich-vu",
        title="Cam kết SLA và mục tiêu SLO của các dịch vụ",
        department="engineering",
        fmt="md",
        issued="2026-06-10",
        version="1.0",
        owner="Nhóm SRE",
        body="""
## 1. Định nghĩa
SLA là cam kết với khách hàng trong hợp đồng; SLO là mục tiêu nội bộ chặt hơn SLA để có vùng đệm.
Ngân sách lỗi (error budget) là phần thời gian được phép không đạt SLO trong một tháng.

## 2. Bảng mục tiêu
| Dịch vụ | SLA khả dụng | SLO khả dụng | SLO độ trễ p95 |
|---|---|---|---|
| PNPay API | 99,9% | 99,95% | 300 ms |
| Cổng thông tin khách hàng | 99,5% | 99,7% | 800 ms |
| Hệ thống báo cáo | 99,0% | 99,5% | 2 giây |

## 3. Khi hết ngân sách lỗi
Khi một dịch vụ dùng hết ngân sách lỗi của tháng, nhóm dừng phát hành tính năng mới và ưu tiên công việc ổn định hệ thống.
Việc phát hành tính năng chỉ được mở lại khi trưởng nhóm SRE xác nhận.

## 4. Đền bù SLA
Nếu PNPay API không đạt SLA 99,9% trong tháng, khách hàng được giảm 10% phí dịch vụ của tháng đó.
""",
        qa=[
            (
                "SLO độ trễ p95 của PNPay API là bao nhiêu?",
                "300 ms.",
                "| PNPay API | 99,9% | 99,95% | 300 ms |",
            ),
            (
                "Khi hết error budget thì nhóm phải làm gì?",
                "Dừng phát hành tính năng mới, ưu tiên ổn định hệ thống cho tới khi trưởng nhóm SRE xác nhận.",
                "nhóm dừng phát hành tính năng mới",
            ),
        ],
    ),
    DocSpec(
        slug="sao-luu-va-khoi-phuc",
        title="Chính sách sao lưu và khôi phục dữ liệu",
        department="engineering",
        fmt="pdf",
        issued="2026-05-20",
        version="2.0",
        owner="Nhóm Platform",
        body="""
## 1. Mục tiêu khôi phục
Với hệ thống cấp 1 (PNPay, sổ cái), mục tiêu điểm khôi phục RPO là 15 phút và mục tiêu thời gian khôi phục RTO là 4 giờ.
Với hệ thống cấp 2 (cổng thông tin, báo cáo), RPO là 24 giờ và RTO là 1 ngày làm việc.

## 2. Lịch sao lưu
- Cơ sở dữ liệu: bản sao lưu đầy đủ hằng ngày lúc 2 giờ sáng, kèm nhật ký giao dịch liên tục.
- Bản sao lưu được giữ 35 ngày; bản sao lưu cuối tháng được giữ 1 năm.
- Bản sao lưu được sao chép sang vùng AWS thứ hai (ap-northeast-1) để phòng thảm họa.

## 3. Diễn tập khôi phục
Nhóm Platform diễn tập khôi phục mỗi quý một lần trên môi trường tách biệt và ghi lại thời gian khôi phục thực tế.
Lần diễn tập quý 3/2026 khôi phục cơ sở dữ liệu sổ cái mất 2 giờ 40 phút.

## 4. Mã hóa
Bản sao lưu được mã hóa bằng khóa KMS riêng, chỉ nhóm Platform có quyền giải mã.
""",
        qa=[
            (
                "RPO và RTO của hệ thống cấp 1 là bao nhiêu?",
                "RPO 15 phút và RTO 4 giờ.",
                "RPO là 15 phút và mục tiêu thời gian khôi phục RTO là 4 giờ",
            ),
            (
                "Bản sao lưu cơ sở dữ liệu được giữ bao lâu?",
                "35 ngày; bản cuối tháng giữ 1 năm.",
                "Bản sao lưu được giữ 35 ngày",
            ),
            (
                "Diễn tập khôi phục quý 3/2026 mất bao lâu?",
                "2 giờ 40 phút để khôi phục cơ sở dữ liệu sổ cái.",
                "mất 2 giờ 40 phút",
            ),
        ],
    ),
    # -------------------------------------------------------------- Public
    DocSpec(
        slug="gioi-thieu-cong-ty",
        title="Giới thiệu Phương Nam Tech",
        department=None,
        fmt="pdf",
        issued="2026-01-05",
        version="2026",
        owner="Ban Truyền thông",
        body="""
## 1. Lịch sử hình thành
Phương Nam Tech được thành lập năm 2016 tại TP. Hồ Chí Minh bởi ba nhà sáng lập, khởi đầu với 12 kỹ sư.
Năm 2021 công ty ra mắt nền tảng thanh toán PNPay; năm 2024 mở văn phòng tại Hà Nội và Đà Nẵng.

## 2. Quy mô hiện tại
Tính đến tháng 12/2026, công ty có khoảng 320 nhân viên, trong đó 210 người thuộc khối Kỹ thuật.
Trụ sở chính đặt tại Tầng 5, Tòa nhà Sông Sài Gòn, Quận 7, TP. Hồ Chí Minh.

## 3. Sản phẩm và dịch vụ
- Phát triển phần mềm theo yêu cầu cho khách hàng trong và ngoài nước.
- Nền tảng thanh toán PNPay cho chuỗi bán lẻ.
- Dịch vụ tư vấn chuyển đổi số và bảo trì hệ thống.

## 4. Tầm nhìn
Tầm nhìn đến năm 2030 là trở thành công ty công nghệ tài chính hàng đầu cho ngành bán lẻ Đông Nam Á.
""",
        qa=[
            (
                "Công ty được thành lập năm nào?",
                "Năm 2016 tại TP. Hồ Chí Minh.",
                "được thành lập năm 2016",
            ),
            (
                "Công ty có bao nhiêu nhân viên?",
                "Khoảng 320 nhân viên, trong đó 210 người thuộc khối Kỹ thuật.",
                "khoảng 320 nhân viên",
            ),
        ],
    ),
    DocSpec(
        slug="lich-nghi-le-2027",
        title="Lịch nghỉ lễ, Tết năm 2027",
        department=None,
        fmt="md",
        issued="2026-12-01",
        version="1.0",
        owner="Phòng Nhân sự",
        body="""
## 1. Các ngày nghỉ lễ
| Dịp lễ | Thời gian nghỉ | Số ngày |
|---|---|---|
| Tết Dương lịch | Thứ Sáu 01/01/2027 | 1 |
| Tết Nguyên đán | Thứ Năm 04/02/2027 đến hết Thứ Năm 11/02/2027 | 8 |
| Giỗ Tổ Hùng Vương | Thứ Sáu 16/04/2027 | 1 |
| Giải phóng miền Nam và Quốc tế Lao động | Thứ Sáu 30/04/2027 đến hết Thứ Bảy 01/05/2027 | 2 |
| Quốc khánh | Thứ Năm 02/09/2027 đến hết Thứ Sáu 03/09/2027 | 2 |

## 2. Ghi chú
Ngày nghỉ lễ trùng ngày nghỉ hằng tuần được nghỉ bù vào ngày làm việc kế tiếp theo quy định.
Lịch nghỉ có thể điều chỉnh theo thông báo chính thức của cơ quan nhà nước.

## 3. Trực trong dịp lễ
Nhóm on-call và bộ phận hỗ trợ khách hàng PNPay duy trì lịch trực trong toàn bộ kỳ nghỉ Tết.
Nhân viên trực ngày lễ được hưởng 300% lương giờ theo Sổ tay nhân viên.
""",
        qa=[
            (
                "Tết Nguyên đán 2027 được nghỉ mấy ngày?",
                "8 ngày, từ 04/02/2027 đến hết 11/02/2027.",
                "Thứ Năm 04/02/2027 đến hết Thứ Năm 11/02/2027",
            ),
            (
                "Ngày Giỗ Tổ Hùng Vương 2027 là ngày nào?",
                "Thứ Sáu 16/04/2027.",
                "| Giỗ Tổ Hùng Vương | Thứ Sáu 16/04/2027 | 1 |",
            ),
        ],
    ),
    DocSpec(
        slug="huong-dan-van-phong",
        title="Hướng dẫn sử dụng văn phòng và tiện ích",
        department=None,
        fmt="docx",
        issued="2026-03-01",
        version="1.2",
        owner="Bộ phận Hành chính",
        body="""
## 1. Ra vào văn phòng
Văn phòng mở cửa từ 7 giờ đến 21 giờ các ngày làm việc; ngoài giờ phải đăng ký với Hành chính.
Khách đến làm việc đăng ký tại quầy lễ tân tầng 5 và đeo thẻ khách trong suốt thời gian ở văn phòng.

## 2. Phòng họp
Phòng họp được đặt qua lịch Google Calendar, mỗi lượt đặt tối đa 2 giờ.
Lượt đặt không có người nhận phòng sau 10 phút sẽ tự động bị hủy.
Phòng họp lớn Mekong (20 chỗ) ưu tiên cho họp với khách hàng và đào tạo.

## 3. Mạng Wi-Fi
- Mạng PNT-Staff dành cho nhân viên, đăng nhập bằng tài khoản công ty.
- Mạng PNT-Guest dành cho khách, mật khẩu thay đổi hằng tuần và dán tại quầy lễ tân.

## 4. Giữ xe và tiện ích
Bãi giữ xe máy ở tầng hầm B2; nhân viên đăng ký thẻ xe tháng với Hành chính.
Khu pantry tầng 5 có cà phê, trà miễn phí; nhân viên tự dọn cốc chén sau khi dùng.
""",
        qa=[
            (
                "Đặt phòng họp tối đa bao lâu một lượt?",
                "Tối đa 2 giờ; không nhận phòng sau 10 phút sẽ tự hủy.",
                "mỗi lượt đặt tối đa 2 giờ",
            ),
            (
                "Khách dùng Wi-Fi nào?",
                "Mạng PNT-Guest, mật khẩu đổi hằng tuần và dán tại quầy lễ tân.",
                "Mạng PNT-Guest dành cho khách",
            ),
        ],
    ),
    DocSpec(
        slug="cau-hoi-thuong-gap",
        title="Câu hỏi thường gặp (FAQ) nội bộ",
        department=None,
        fmt="md",
        issued="2026-09-01",
        version="1.5",
        owner="Ban Truyền thông",
        body="""
## 1. Tài khoản và IT
Quên mật khẩu email: tự đặt lại tại trang tự phục vụ hoặc gửi yêu cầu lên kênh #it-helpdesk.
Laptop hỏng: mang tới bộ phận IT tầng 5, được cấp máy tạm trong ngày nếu sửa chữa quá 1 ngày.

## 2. Lương và phúc lợi
Lương được trả vào ngày 5 hằng tháng qua tài khoản ngân hàng đã đăng ký; trùng ngày nghỉ thì trả vào ngày làm việc liền trước.
Phiếu lương điện tử được gửi qua PN-HR cùng ngày trả lương.

## 3. Liên hệ các phòng ban
- Nhân sự: hr@phuongnam-tech.example.
- Tài chính - Kế toán: finance@phuongnam-tech.example.
- IT helpdesk: kênh Slack #it-helpdesk, hoặc số nội bộ 1900.
- Hành chính: admin@phuongnam-tech.example.

## 4. Sự kiện
Lịch sự kiện công ty được cập nhật trên kênh #thong-bao và bản tin nội bộ hằng tháng.
""",
        qa=[
            (
                "Lương được trả vào ngày nào?",
                "Ngày 5 hằng tháng; trùng ngày nghỉ thì trả vào ngày làm việc liền trước.",
                "Lương được trả vào ngày 5 hằng tháng",
            ),
            (
                "Laptop hỏng thì làm sao?",
                "Mang tới IT tầng 5, được cấp máy tạm trong ngày nếu sửa chữa quá 1 ngày.",
                "được cấp máy tạm trong ngày",
            ),
        ],
    ),
    DocSpec(
        slug="chinh-sach-phan-loai-du-lieu",
        title="Chính sách phân loại và bảo vệ thông tin",
        department=None,
        fmt="pdf",
        issued="2026-01-25",
        version="1.3",
        owner="Nhóm Security",
        body="""
## 1. Bốn mức phân loại
| Mức | Ví dụ | Ai được truy cập |
|---|---|---|
| Công khai | Website, tài liệu giới thiệu | Mọi người |
| Nội bộ | Quy trình, FAQ, bản tin | Toàn bộ nhân viên |
| Mật | Báo cáo tài chính, khung lương, mã nguồn | Phòng ban liên quan |
| Tuyệt mật | Khóa mã hóa, dữ liệu thẻ, hồ sơ kỷ luật | Người được chỉ định |

## 2. Quy tắc chia sẻ
Tài liệu Mật chỉ được chia sẻ trong phòng ban sở hữu; chia sẻ ra ngoài phòng ban cần phê duyệt của trưởng phòng.
Không gửi tài liệu Mật hoặc Tuyệt mật qua ứng dụng nhắn tin cá nhân hoặc email cá nhân.

## 3. Thiết bị
Laptop công ty được mã hóa ổ đĩa và tự khóa màn hình sau 5 phút không sử dụng.
Không cắm thiết bị USB lạ vào máy công ty.

## 4. Báo cáo sự cố bảo mật
Mọi nghi ngờ lộ lọt thông tin, email lừa đảo hoặc mất thiết bị phải báo về security@phuongnam-tech.example trong vòng 1 giờ.
""",
        qa=[
            (
                "Công ty có mấy mức phân loại thông tin?",
                "4 mức: Công khai, Nội bộ, Mật, Tuyệt mật.",
                "Bốn mức phân loại",
            ),
            (
                "Mất laptop thì phải báo cho ai?",
                "Báo về security@phuongnam-tech.example trong vòng 1 giờ.",
                "phải báo về security@phuongnam-tech.example trong vòng 1 giờ",
            ),
        ],
    ),
    DocSpec(
        slug="so-do-to-chuc",
        title="Sơ đồ tổ chức và ban lãnh đạo",
        department=None,
        fmt="docx",
        issued="2026-07-01",
        version="2026.2",
        owner="Ban Truyền thông",
        body="""
## 1. Ban lãnh đạo
| Chức danh | Họ tên |
|---|---|
| Tổng Giám đốc (CEO) | Trần Minh Quân |
| Giám đốc Tài chính (CFO) | Lê Thu Hà |
| Giám đốc Công nghệ (CTO) | Nguyễn Đức Anh |
| Giám đốc Nhân sự | Phạm Ngọc Lan |
| Kế toán trưởng | Võ Thị Mai |

## 2. Các khối
- Khối Kỹ thuật: các nhóm sản phẩm PNPay, Dự án khách hàng, Platform, SRE, Security và Developer Experience.
- Khối Vận hành: Nhân sự, Tài chính - Kế toán, Hành chính.
- Khối Kinh doanh: Bán hàng, Marketing, Chăm sóc khách hàng.

## 3. Văn phòng
Trụ sở chính tại TP. Hồ Chí Minh; văn phòng Hà Nội tại Cầu Giấy và văn phòng Đà Nẵng tại Hải Châu.
Nhóm Platform do anh Hoàng Gia Bảo phụ trách.
""",
        qa=[
            (
                "Giám đốc Tài chính của công ty là ai?",
                "Bà Lê Thu Hà.",
                "| Giám đốc Tài chính (CFO) | Lê Thu Hà |",
            ),
            (
                "Ai phụ trách nhóm Platform?",
                "Anh Hoàng Gia Bảo.",
                "Nhóm Platform do anh Hoàng Gia Bảo phụ trách",
            ),
        ],
    ),
    DocSpec(
        slug="ban-tin-noi-bo-thang-11-2026",
        title="Bản tin nội bộ tháng 11/2026",
        department=None,
        fmt="md",
        issued="2026-11-03",
        version="11/2026",
        owner="Ban Truyền thông",
        body="""
## 1. Tin nổi bật
PNPay chính thức ký hợp đồng với chuỗi siêu thị thứ 10, nâng số điểm bán sử dụng PNPay lên hơn 4.500 điểm.
Đội kỹ thuật hoàn tất chuyển toàn bộ dịch vụ sang Kubernetes, sớm hơn kế hoạch 1 tháng.

## 2. Chào mừng thành viên mới
Trong tháng 10, công ty chào đón 17 thành viên mới, trong đó 11 kỹ sư và 6 nhân viên khối Vận hành và Kinh doanh.

## 3. Sự kiện sắp tới
- Hội thao Phương Nam Tech: Thứ Bảy 21/11/2026 tại sân vận động Quận 7.
- Tech Talk tháng 11: "Tối ưu chi phí cloud", Thứ Sáu 27/11/2026.
- Tiệc cuối năm: Thứ Sáu 15/01/2027 tại khách sạn Riverside (giả định).

## 4. Góc ghi nhận
Giải thưởng Nhân viên xuất sắc quý 3 thuộc về chị Đỗ Mỹ Linh (nhóm Chăm sóc khách hàng) và anh Bùi Quốc Huy (nhóm SRE).
""",
        qa=[
            (
                "Tiệc cuối năm được tổ chức khi nào?",
                "Thứ Sáu 15/01/2027 tại khách sạn Riverside.",
                "Tiệc cuối năm: Thứ Sáu 15/01/2027",
            ),
            ("Bao nhiêu điểm bán đang dùng PNPay?", "Hơn 4.500 điểm bán.", "hơn 4.500 điểm"),
        ],
    ),
]
