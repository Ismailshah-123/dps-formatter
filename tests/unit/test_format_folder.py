"""The local, no-Docker folder formatter (scripts/format_folder.py)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from scripts.format_folder import main, papers
from tests.fixtures_synthetic.builders import marks_paper_docx, science_paper_docx

TITLE = "Synthetic Mid-Year 2026-27 Class IX"


def _folder(tmp_path: Path) -> Path:
    src = tmp_path / "papers"
    src.mkdir()
    (src / "paper_a.docx").write_bytes(science_paper_docx())
    (src / "paper_b.docx").write_bytes(marks_paper_docx())
    (src / "~$lockfile.docx").write_bytes(b"word lock file")
    (src / "broken.docx").write_bytes(b"not a docx at all")
    return src


def test_word_lock_files_are_skipped(tmp_path: Path) -> None:
    found = [p.name for p in papers(_folder(tmp_path))]
    assert "~$lockfile.docx" not in found
    assert {"paper_a.docx", "paper_b.docx", "broken.docx"} <= set(found)


def test_papers_are_sorted_by_what_the_checks_found(tmp_path: Path) -> None:
    src = _folder(tmp_path)
    out = tmp_path / "formatted"
    code = main(["--in", str(src), "--out", str(out),
                 "--template", "dps_senior_v1", "--title", TITLE])
    assert code == 1, "the unreadable file should make the run report a problem"
    assert (out / "ready" / "paper_a.docx").exists()
    assert (out / "ready" / "paper_b.docx").exists()
    assert (out / "reports" / "paper_a.json").exists()


def test_a_broken_file_does_not_stop_the_run(tmp_path: Path) -> None:
    src = _folder(tmp_path)
    out = tmp_path / "formatted"
    main(["--in", str(src), "--out", str(out), "--template", "dps_senior_v1", "--title", TITLE])
    rows = list(csv.DictReader((out / "summary.csv").open(encoding="utf-8")))
    by_paper = {r["paper"]: r for r in rows}
    assert by_paper["broken.docx"]["status"] == "error"
    assert by_paper["paper_a.docx"]["status"] == "ready"


def test_the_original_papers_are_never_modified(tmp_path: Path) -> None:
    src = _folder(tmp_path)
    before = {p.name: p.read_bytes() for p in src.glob("*.docx")}
    main(["--in", str(src), "--out", str(tmp_path / "formatted"),
          "--template", "dps_senior_v1", "--title", TITLE])
    assert {p.name: p.read_bytes() for p in src.glob("*.docx")} == before


def test_the_summary_carries_no_exam_text(tmp_path: Path) -> None:
    src = _folder(tmp_path)
    out = tmp_path / "formatted"
    main(["--in", str(src), "--out", str(out), "--template", "dps_senior_v1", "--title", TITLE])
    text = (out / "summary.csv").read_text(encoding="utf-8")
    for phrase in ("invented process", "imaginary gas", "made-up law"):
        assert phrase not in text, f"summary leaked {phrase!r}"


def test_missing_input_folder_is_reported(tmp_path: Path) -> None:
    assert main(["--in", str(tmp_path / "nope"), "--out", str(tmp_path / "o")]) == 1


def test_engine_needs_only_lxml_and_pydantic() -> None:
    """The desktop install stays tiny: requirements-desktop.txt must remain sufficient."""
    import ast
    root = Path(__file__).resolve().parents[2] / "packages/docx_engine/src/docx_engine"
    third: set[str] = set()
    for f in root.glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                third.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                third.add(node.module.split(".")[0])
    assert third - set(sys.stdlib_module_names) == {"lxml", "pydantic"}
