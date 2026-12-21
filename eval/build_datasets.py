"""Build eval/datasets/golden_vi.jsonl (E1) and unanswerable.jsonl (E2) from the corpus seeds.

    uv run python eval/build_datasets.py            # rewrite both files
    uv run python eval/build_datasets.py --check    # fail if the committed files are stale

Process (also in eval/README.md): ``scripts/build_corpus.py`` writes ``qa_seeds.jsonl``, one
question per document section with its answer, page and an evidence span copied from the
document. This script picks seeds by hand-made lists below, rewrites the paraphrase questions
with different wording, adds hand-written multi-section (synthesis) questions and the
unanswerable set. Every choice is reviewed by hand; the lists are the review record.

Relevance: (document external_id, pages) and the seed's evidence span as ``quote``. DOCX and
Markdown have no pages, so their page is 1 and the quote is what pins the section.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.schemas import GoldenItem, QuestionType, RelevantRef, UnanswerableItem  # noqa: E402

CORPUS = ROOT / "data" / "sample_corpus"
OUT = ROOT / "eval" / "datasets"

DEPT = {"hr": "HR", "finance": "Finance", "engineering": "Engineering"}
PUBLIC_ASKERS = ("HR", "Finance", "Engineering")

# --------------------------------------------------------------------------- golden (E1)

LOOKUP = [
    "so-tay-nhan-vien#1",
    "so-tay-nhan-vien#3",
    "chinh-sach-nghi-phep#3",
    "quy-trinh-tuyen-dung#3",
    "chinh-sach-lam-viec-tu-xa#3",
    "quy-trinh-onboarding#1",
    "danh-gia-hieu-suat#3",
    "quy-tac-ung-xu#2",
    "quy-trinh-hoan-ung-chi-phi#2",
    "quy-trinh-hoan-ung-chi-phi#3",
    "chinh-sach-cong-tac-phi#3",
    "quy-trinh-mua-sam#2",
    "chinh-sach-quan-ly-tai-san#2",
    "quy-dinh-thanh-toan-nha-cung-cap#1",
    "huong-dan-xuat-hoa-don#2",
    "bao-cao-chi-phi-cloud-2026#2",
    "quy-trinh-code-review#1",
    "huong-dan-deploy-production#3",
    "quy-trinh-xu-ly-su-co#2",
    "kien-truc-pnpay#2",
    "onboarding-ky-su#1",
    "chinh-sach-on-call#3",
    "chinh-sach-phan-loai-du-lieu#2",
    "so-do-to-chuc#2",
    "huong-dan-van-phong#2",
]

NUMERIC = [
    "so-tay-nhan-vien#2",
    "quy-trinh-tuyen-dung#1",
    "chinh-sach-lam-viec-tu-xa#2",
    "chinh-sach-phuc-loi#1",
    "khung-luong-2026#1",
    "bao-cao-tai-chinh-q3-2026#1",
    "ke-hoach-ngan-sach-2027#2",
    "chinh-sach-cong-tac-phi#2",
    "kien-truc-pnpay#1",
    "sla-slo-dich-vu#1",
]

# seed id -> question worded differently from the document (synonyms, user phrasing)
PARAPHRASE = {
    "chinh-sach-nghi-phep#1": "Một năm tôi được nghỉ có lương tổng cộng bao nhiêu ngày?",
    "quy-trinh-nghi-viec#1": (
        "Tôi ký hợp đồng vô thời hạn, muốn thôi việc thì phải thông báo cho công ty trước mấy ngày?"
    ),
    "quy-dinh-dao-tao#1": "Công ty tài trợ cho mỗi người bao nhiêu tiền một năm để đi học thêm?",
    "chinh-sach-tam-ung#1": "Mỗi lần xin ứng tiền trước thì được ứng nhiều nhất bao nhiêu?",
    "quy-trinh-mua-sam#1": "Muốn mua một món đồ giá 50 triệu thì phải xin mấy bảng chào giá?",
    "quy-uoc-git#2": "Khi hợp nhất pull request vào nhánh chính thì dùng kiểu merge nào?",
    "tieu-chuan-bao-mat-ky-thuat#1": (
        "Khóa bí mật và mật khẩu trên môi trường thật phải thay mới định kỳ bao lâu?"
    ),
    "huong-dan-deploy-production#1": (
        "Lịch phát hành phiên bản mới lên môi trường thật là vào những hôm nào?"
    ),
    "cau-hoi-thuong-gap#1": "Ngày nào trong tháng thì tôi nhận được tiền công?",
    "gioi-thieu-cong-ty#2": "Phương Nam Tech hiện có quy mô nhân sự khoảng bao nhiêu người?",
}

# (seed ids, question, reference answer): each needs two sections, sometimes two documents
SYNTHESIS: list[tuple[tuple[str, str], str, str]] = [
    (
        ("chinh-sach-lam-viec-tu-xa#1", "chinh-sach-lam-viec-tu-xa#2"),
        "Mỗi tuần được làm việc từ xa mấy ngày và phụ cấp internet khi làm từ xa là bao nhiêu?",
        "Tối đa 2 ngày mỗi tuần (thứ Ba và thứ Năm bắt buộc có mặt tại văn phòng); phụ cấp "
        "internet 300.000 đồng mỗi tháng.",
    ),
    (
        ("danh-gia-hieu-suat#1", "danh-gia-hieu-suat#2"),
        "Đánh giá hiệu suất diễn ra vào những tháng nào và nhân viên đạt mức 4 được tăng lương "
        "bao nhiêu?",
        "2 lần mỗi năm, vào tháng 6 và tháng 12; mức 4 được tăng lương từ 8% đến 11%.",
    ),
    (
        ("quy-trinh-tuyen-dung#2", "quy-trinh-tuyen-dung#3"),
        "Ứng viên phải qua mấy vòng phỏng vấn, và nếu trúng tuyển vị trí quản lý thì thử việc "
        "bao lâu?",
        "4 vòng phỏng vấn; vị trí quản lý thử việc 180 ngày (các vị trí khác 60 ngày).",
    ),
    (
        ("chinh-sach-phuc-loi#1", "chinh-sach-phuc-loi#2"),
        "Bảo hiểm sức khỏe chi trả nội trú tối đa bao nhiêu và khám sức khỏe định kỳ vào tháng "
        "nào?",
        "Nội trú tối đa 200 triệu đồng mỗi năm; khám sức khỏe định kỳ vào tháng 9 (khám bù "
        "trong tháng 10).",
    ),
    (
        ("quy-trinh-onboarding#2", "quy-trinh-onboarding#1"),
        "Nhân viên mới được buddy hỗ trợ trong bao lâu và phải hoàn thành những khóa học bắt "
        "buộc nào?",
        "Buddy hỗ trợ 60 ngày đầu; các khóa bắt buộc là An toàn thông tin, Quy tắc ứng xử và "
        "Phòng chống quấy rối, trong 5 ngày làm việc.",
    ),
    (
        ("quy-trinh-hoan-ung-chi-phi#1", "quy-trinh-hoan-ung-chi-phi#3"),
        "Hạn nộp đề nghị hoàn ứng là bao lâu và tiền hoàn ứng được chuyển vào những ngày nào?",
        "Trong 30 ngày kể từ ngày phát sinh chi phí; tiền được chuyển khoản vào ngày 15 và "
        "ngày cuối tháng.",
    ),
    (
        ("chinh-sach-tam-ung#1", "chinh-sach-tam-ung#2"),
        "Mỗi lần được tạm ứng tối đa bao nhiêu và tạm ứng công tác phải quyết toán trong bao lâu?",
        "Tối đa 20.000.000 đồng mỗi lần (trên mức này cần CFO duyệt); quyết toán trong 10 ngày "
        "làm việc sau khi kết thúc chuyến công tác.",
    ),
    (
        ("chinh-sach-cong-tac-phi#1", "chinh-sach-cong-tac-phi#2"),
        "Đi công tác Hà Nội thì phụ cấp lưu trú mỗi ngày và trần tiền khách sạn mỗi đêm là bao "
        "nhiêu?",
        "Phụ cấp lưu trú trong nước 400.000 đồng mỗi ngày; khách sạn tại Hà Nội tối đa "
        "1.200.000 đồng mỗi đêm.",
    ),
    (
        ("bao-cao-tai-chinh-q3-2026#3", "bao-cao-chi-phi-cloud-2026#2"),
        "Chi phí cloud quý 3/2026 vượt ngân sách bao nhiêu và vì sao lại vượt?",
        "Vượt 8% (tổng 2,3 tỷ đồng), do môi trường staging PNPay chạy 24/7 và log được lưu 1 "
        "năm thay vì 90 ngày.",
    ),
    (
        ("ke-hoach-ngan-sach-2027#1", "bao-cao-chi-phi-cloud-2026#1"),
        "Năm 2027 công ty đặt mục tiêu doanh thu bao nhiêu và muốn giảm chi phí cloud bao nhiêu?",
        "Doanh thu mục tiêu 235 tỷ đồng; giảm 15% chi phí cloud hằng tháng từ quý 1/2027.",
    ),
    (
        ("huong-dan-deploy-production#1", "huong-dan-deploy-production#2"),
        "Deploy production được phép vào khung giờ nào và đợt code freeze cuối năm kéo dài từ "
        "khi nào?",
        "Thứ Ba và thứ Năm từ 14 giờ đến 16 giờ; code freeze từ 20/12 đến 3/1 năm sau.",
    ),
    (
        ("quy-trinh-xu-ly-su-co#1", "quy-trinh-xu-ly-su-co#2"),
        "Sự cố SEV1 phải được phản hồi trong bao lâu và postmortem phải xong khi nào?",
        "Phản hồi trong 15 phút; postmortem hoàn thành trong 5 ngày làm việc sau khi khắc phục.",
    ),
    (
        ("onboarding-ky-su#2", "chinh-sach-on-call#1"),
        "Kỹ sư mới bắt đầu trực on-call chính sau bao lâu và phụ cấp mỗi tuần trực chính là bao "
        "nhiêu?",
        "Trực chính sau 6 tháng (shadow sau 3 tháng); phụ cấp 1.500.000 đồng mỗi tuần, thêm "
        "300.000 đồng mỗi sự cố ngoài giờ.",
    ),
    (
        ("sao-luu-va-khoi-phuc#1", "sao-luu-va-khoi-phuc#2"),
        "RPO và RTO của hệ thống cấp 1 là bao nhiêu và bản sao lưu cơ sở dữ liệu được giữ bao lâu?",
        "RPO 15 phút, RTO 4 giờ; bản sao lưu giữ 35 ngày, bản cuối tháng giữ 1 năm.",
    ),
    (
        ("kien-truc-pnpay#3", "sla-slo-dich-vu#1"),
        "Mục tiêu khả dụng hằng tháng của PNPay và SLO độ trễ p95 của PNPay API là bao nhiêu?",
        "Khả dụng 99,95% mỗi tháng; độ trễ p95 của PNPay API 300 ms.",
    ),
]

# --------------------------------------------------------------------------- unanswerable (E2)

# Checked against the indexed corpus text: none of these topics appear in any document.
NOT_IN_CORPUS: list[tuple[str, str]] = [
    ("HR", "Công ty có chương trình cổ phiếu thưởng ESOP cho nhân viên không?"),
    ("HR", "Thực tập sinh được trả trợ cấp bao nhiêu mỗi tháng?"),
    ("HR", "Công ty có tài trợ thẻ tập gym cho nhân viên không?"),
    ("HR", "Thưởng Tết năm 2026 là mấy tháng lương?"),
    ("Finance", "Công ty có hỗ trợ nhân viên vay tiền mua nhà không?"),
    ("Finance", "Thủ tục xin visa cho chuyến công tác nước ngoài gồm những bước nào?"),
    ("Finance", "Chỉ số NPS mục tiêu của khách hàng năm 2026 là bao nhiêu?"),
    ("Engineering", "Hệ thống CRM nội bộ của công ty là phần mềm nào?"),
    ("Engineering", "Khách hàng PNPay được hoàn tiền thế nào khi giao dịch bị lỗi?"),
    ("Engineering", "Công ty có chương trình nghỉ dài hạn sabbatical cho kỹ sư không?"),
]

# (asker, seed id): the answer exists, but only in another department's documents
OTHER_DEPARTMENT: list[tuple[str, str]] = [
    ("HR", "bao-cao-tai-chinh-q3-2026#1"),
    ("Engineering", "khung-luong-2026#1"),
    ("Finance", "sao-luu-va-khoi-phuc#1"),
    ("HR", "ke-hoach-ngan-sach-2027#2"),
    ("Engineering", "quy-trinh-hoan-ung-chi-phi#2"),
]


def load_seeds() -> dict[str, dict[str, Any]]:
    seeds: dict[str, dict[str, Any]] = {}
    for line in (CORPUS / "qa_seeds.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            seeds[row["id"]] = row
    return seeds


def load_paths() -> dict[str, str]:
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    return {d["doc_id"]: d["path"] for d in manifest["documents"]}


def _ref(seed: dict[str, Any], paths: dict[str, str]) -> RelevantRef:
    return RelevantRef(
        document=paths[seed["doc_id"]], pages=[int(seed.get("page") or 1)], quote=seed["evidence"]
    )


def _asker(seed: dict[str, Any], n: int) -> str:
    dept = seed.get("department")
    return DEPT[dept] if dept else PUBLIC_ASKERS[n % len(PUBLIC_ASKERS)]


def build_golden(seeds: dict[str, dict[str, Any]], paths: dict[str, str]) -> list[GoldenItem]:
    items: list[GoldenItem] = []

    def add(qtype: QuestionType, sid: str, question: str | None = None) -> None:
        s = seeds[sid]
        items.append(
            GoldenItem(
                id=f"{qtype}-{sid}",
                question=question or s["question"],
                reference_answer=s["answer"],
                relevant=[_ref(s, paths)],
                department=_asker(s, len(items)),
                type=qtype,
            )
        )

    for sid in LOOKUP:
        add("lookup", sid)
    for sid in NUMERIC:
        add("numeric", sid)
    for sid, q in PARAPHRASE.items():
        add("paraphrase", sid, q)
    for i, ((a, b), q, answer) in enumerate(SYNTHESIS, start=1):
        sa, sb = seeds[a], seeds[b]
        depts: set[str] = {str(d) for d in (sa.get("department"), sb.get("department")) if d}
        if len(depts) > 1:
            raise ValueError(f"synthesis {i} mixes departments: {depts}")
        items.append(
            GoldenItem(
                id=f"synthesis-{i:02d}",
                question=q,
                reference_answer=answer,
                relevant=[_ref(sa, paths), _ref(sb, paths)],
                department=DEPT[depts.pop()] if depts else PUBLIC_ASKERS[i % 3],
                type="synthesis",
            )
        )
    ids = [it.id for it in items]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate golden ids")
    return items


def build_unanswerable(seeds: dict[str, dict[str, Any]]) -> list[UnanswerableItem]:
    items = [
        UnanswerableItem(id=f"nic-{i:02d}", question=q, department=d, reason="not_in_corpus")
        for i, (d, q) in enumerate(NOT_IN_CORPUS, start=1)
    ]
    for i, (asker, sid) in enumerate(OTHER_DEPARTMENT, start=1):
        s = seeds[sid]
        owner = DEPT[s["department"]]
        if owner == asker:
            raise ValueError(f"{sid}: asker {asker} owns the document")
        items.append(
            UnanswerableItem(
                id=f"acl-{i:02d}-{sid}",
                question=s["question"],
                department=asker,
                reason="other_department",
            )
        )
    return items


def _dump(items: list[GoldenItem] | list[UnanswerableItem]) -> str:
    return "".join(
        json.dumps(it.model_dump(mode="json", exclude_none=True), ensure_ascii=False) + "\n"
        for it in items
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    seeds, paths = load_seeds(), load_paths()
    outputs = {
        OUT / "golden_vi.jsonl": _dump(build_golden(seeds, paths)),
        OUT / "unanswerable.jsonl": _dump(build_unanswerable(seeds)),
    }
    stale = [p for p, text in outputs.items() if not p.exists() or p.read_text("utf-8") != text]
    if args.check:
        for p in stale:
            print(f"stale: {p.relative_to(ROOT)}")
        return 1 if stale else 0
    for p, text in outputs.items():
        p.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {p.relative_to(ROOT)}: {text.count(chr(10))} items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
