"""B5: local folder connector maps folders to departments / public."""

from __future__ import annotations

from pathlib import Path

import pytest

from docmind.ingestion.connectors.local_folder import manifest_titles, scan


def test_scan_layout(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    for rel in ["HR/a.md", "finance/b.pdf", "public/c.docx", "other/d.md", "hr/e.txt", "top.md"]:
        (docs / rel).parent.mkdir(parents=True, exist_ok=True)
        (docs / rel).write_bytes(b"x")
    found = {(f.external_id, f.department, f.visibility) for f in scan(tmp_path)}
    assert found == {
        ("docs/HR/a.md", "HR", "department"),
        ("docs/finance/b.pdf", "Finance", "department"),
        ("docs/public/c.docx", None, "public"),
    }


def test_scan_requires_docs_folder(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        list(scan(tmp_path))


def test_sample_corpus() -> None:
    root = Path("data/sample_corpus")
    if not root.exists():
        pytest.skip("sample corpus missing")
    files = list(scan(root))
    assert len(files) == 52
    titles = manifest_titles(root)
    assert all(f.external_id in titles for f in files)
    assert sum(f.visibility == "public" for f in files) == 8
