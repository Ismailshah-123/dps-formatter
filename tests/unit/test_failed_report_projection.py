"""The API must explain a failed paper, not answer 503 (audit finding A4).

Two different shapes carry ``status: "failed"``. The worker writes
``{"status", "reason_code"}`` when processing itself breaks down. The ENGINE writes a
complete report when a paper fails verification. The API's strict projection only accepted
the first, so a paper that failed its checks made its own page answer 503 and staff were
shown a server error instead of the reason.

Synthetic documents only.
"""
from __future__ import annotations

from app.api.routes.batches_jobs import _safe_report
from docx_engine import DocxPackage, baseline_calibri_12, format_package, verify
from docx_engine.blocks import parse_content_parts
from docx_engine.ooxml import w
from docx_engine.xmlutil import serialize_xml

from tests.fixtures_synthetic.builders import simple_docx

PROFILE = baseline_calibri_12()


def _really_failed_report() -> dict:
    """A genuine engine report whose verification failed: delete a paragraph from the output."""
    src = DocxPackage.from_bytes(simple_docx(["Alpha", "Beta", "Gamma"]))
    out = format_package(src, PROFILE).package
    root = parse_content_parts(out)["word/document.xml"]
    body = root.find(w("body"))
    paragraphs = body.findall(w("p"))
    body.remove(paragraphs[1])
    bad = out.replace_parts(
        {"word/document.xml": serialize_xml(root, out.parts["word/document.xml"])})
    report = verify(src, bad, PROFILE).to_dict()
    assert report["status"] == "failed", "fixture should produce a failed verification"
    return report


def test_failed_verification_report_is_accepted_by_the_api() -> None:
    """A4: this used to return None, which the route turned into a 503."""
    safe = _safe_report(_really_failed_report())
    assert safe is not None, "the API would still answer 503 for a failed paper"
    assert safe["status"] == "failed"


def test_failed_report_still_tells_the_user_which_checks_failed() -> None:
    """The point of the fix: staff must see the reason, with a plain-English title."""
    safe = _safe_report(_really_failed_report())
    assert safe is not None
    checks = safe["checks"]
    failed = [c for c in checks if not c["passed"]]
    assert failed, "a failed report should name the checks that failed"
    assert all(isinstance(c["title"], str) and c["title"] for c in failed)


def test_failed_report_carries_no_exam_text() -> None:
    """Widening what the API accepts must not widen what it leaks."""
    safe = _safe_report(_really_failed_report())
    assert safe is not None
    blob = repr(safe)
    for word in ("Alpha", "Beta", "Gamma"):
        assert word not in blob, f"projection leaked {word!r}"


def test_worker_operational_failure_shape_still_works() -> None:
    safe = _safe_report({"status": "failed", "reason_code": "PROCESSING_FAILED"})
    assert safe is not None
    assert safe["status"] == "failed"


def test_unknown_shapes_are_still_refused() -> None:
    assert _safe_report({"status": "failed", "surprise": 1}) is None
    assert _safe_report({"status": "nonsense"}) is None
    assert _safe_report("not a dict") is None
