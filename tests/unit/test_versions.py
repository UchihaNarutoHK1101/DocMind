"""prefer_current: older versions of a retrieved document move behind the current one."""

from __future__ import annotations

from docmind.retrieval.versions import family, latest_only, prefer_current, title_year
from docmind.types import ScoredChunk
from tests.unit.gen_fixtures import scored

OLD = "Quy trình hoàn ứng chi phí 2025"
NEW = "Quy trình hoàn ứng chi phí (expense reimbursement)"
OTHER = "Quy trình hoàn ứng chi phí dịch vụ cloud cho kỹ sư"


def sc(title: str, score: float, series: str | None = None) -> ScoredChunk:
    base = scored("x", score)
    chunk = base.chunk.model_copy(update={"title": title, "series": series})
    return base.model_copy(update={"chunk": chunk})


def titles(chunks: list[ScoredChunk]) -> list[str]:
    return [c.chunk.title for c in chunks]


def test_family_and_year() -> None:
    assert family(OLD) == family(NEW) != family(OTHER)
    assert family("Khung lương năm 2025 (MẬT)") == family("Khung lương năm 2026 (MẬT)")
    assert title_year(OLD) == 2025 and title_year(NEW) > 2026


def test_no_year_prefers_newest() -> None:
    got = prefer_current("Hạn nộp hoàn ứng?", [sc(OLD, 0.9), sc(OTHER, 0.8), sc(NEW, 0.7)])
    assert titles(got) == [OTHER, NEW, OLD]
    assert [c.score for c in got] == [0.8, 0.7, 0.9]  # scores untouched


def test_named_year_prefers_that_version() -> None:
    got = prefer_current("Năm 2025 hạn nộp hoàn ứng?", [sc(NEW, 0.9), sc(OLD, 0.8)])
    assert titles(got) == [OLD, NEW]
    got = prefer_current("Năm 2026 hạn nộp hoàn ứng?", [sc(OLD, 0.9), sc(NEW, 0.8)])
    assert titles(got) == [NEW, OLD]  # newer than every dated title -> the undated one


def test_comparison_and_unknown_year_change_nothing() -> None:
    chunks = [sc(OLD, 0.9), sc(NEW, 0.8)]
    assert prefer_current("2026 so với 2025?", chunks) == chunks
    assert prefer_current("Năm 2023 thì sao?", chunks) == chunks
    assert prefer_current("Hiện nay ngắn hơn quy trình 2025 mấy ngày?", chunks) == chunks
    assert prefer_current("Ngưỡng đã thay đổi thế nào so với năm 2025?", chunks) == chunks


def test_latest_only_drops_other_versions() -> None:
    chunks = [sc(OLD, 0.9), sc(OTHER, 0.8), sc(NEW, 0.7)]
    assert titles(latest_only("Hạn nộp hoàn ứng?", chunks)) == [OTHER, NEW]
    assert titles(latest_only("Năm 2025 hạn nộp hoàn ứng?", chunks)) == [OLD, OTHER]
    assert latest_only("Hiện nay khác gì so với 2025?", chunks) == chunks


def test_series_groups_titles_that_differ_beyond_the_year() -> None:
    old = sc("Chính sách phúc lợi 2025", 0.9, "chinh-sach-phuc-loi")
    new = sc("Chính sách phúc lợi nhân viên 2026", 0.8, "chinh-sach-phuc-loi")
    assert titles(latest_only("Hạn mức bảo hiểm nội trú?", [old, new])) == [new.chunk.title]
    # without a series the titles are two different documents
    plain = [sc(old.chunk.title, 0.9), sc(new.chunk.title, 0.8)]
    assert latest_only("Hạn mức bảo hiểm nội trú?", plain) == plain
