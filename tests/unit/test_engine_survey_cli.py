"""Format survey + CLI: evidence tooling for confirming a centre's real formatting."""
import json

from docx_engine import DocxPackage
from docx_engine.__main__ import main
from docx_engine.survey import survey

from tests.fixtures_synthetic.builders import rich_docx, simple_docx


def test_survey_reports_page_setup_fonts_and_structure():
    s = survey(DocxPackage.from_bytes(rich_docx()))
    sec = s["sections"][0]
    assert sec["page_width_cm"] and sec["margin_left_cm"] is not None and sec["orientation"] == "portrait"
    assert any("Arial 11pt" in k for k in s["text_formatting_by_chars"])
    assert any("Times New Roman 10pt" in k for k in s["text_formatting_by_chars"])
    assert s["structure"]["tables"] == 1 and s["structure"]["images"] == 1
    assert s["structure"]["equations"] == 1 and s["structure"]["headers"] >= 1


def test_survey_has_no_text_unless_requested():
    data = simple_docx(["CANARY-survey-text-9911"])
    pkg = DocxPackage.from_bytes(data)
    assert "CANARY-survey-text-9911" not in json.dumps(survey(pkg))
    assert "CANARY-survey-text" in json.dumps(survey(pkg, include_text=True))


def test_cli_format_roundtrip_and_exit_codes(tmp_path, capsys):
    src, out, rep = tmp_path / "a.docx", tmp_path / "b.docx", tmp_path / "r.json"
    src.write_bytes(simple_docx(["Alpha", "Beta"]))
    assert main(["format", str(src), "-o", str(out), "--report", str(rep)]) == 0
    assert out.exists() and json.loads(rep.read_text())["status"] == "ready"


def test_cli_rejects_bad_input_with_nonzero(tmp_path, capsys):
    bad = tmp_path / "x.docx"
    bad.write_bytes(b"not a docx")
    assert main(["format", str(bad), "-o", str(tmp_path / "o.docx")]) == 1
    assert "NOT_ZIP" in capsys.readouterr().err


def test_cli_inspect_prints_json(tmp_path, capsys):
    src = tmp_path / "a.docx"
    src.write_bytes(rich_docx())
    assert main(["inspect", str(src), "--no-blocks"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "sections" in data and "findings" in data
