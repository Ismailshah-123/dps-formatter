"""The API's content-free report projection accepts every report the engine can produce.

Why: the API validates each verification report strictly and refuses (503) anything it does
not recognise. Engine 0.3.0 once emitted a layout-change key ("answer_lines.blocks") that the
API pattern did not allow, so ready papers could not be opened. This test runs the engine on
synthetic papers with every DPS template and passes the real report through the API's
``_safe_report``: it must be accepted, and every check id and finding code must have a fixed
title/explanation in the API catalogue. Synthetic documents only.
"""
from __future__ import annotations

import re

import pytest
from app.api.routes.batches_jobs import CHECK_TITLES, FINDING_TEXT, LAYOUT_CHANGE_KEY, _safe_report
from docx_engine import LayoutMeta, process_docx
from docx_engine.templates import TEMPLATES, template_profile

from scripts.make_synthetic_paper import build
from tests.fixtures_synthetic.builders import marks_paper_docx, noisy_paper_docx, science_paper_docx

META = LayoutMeta(title="Synthetic Mid-Year 2026-27 Class IX")
PAPERS = {
    "step3": lambda: build(),
    "step3_blank_page": lambda: build(blank_page=True),
    "noisy": lambda: noisy_paper_docx(pages=2),
    "science": science_paper_docx,
    "marks": marks_paper_docx,
}


@pytest.mark.parametrize("template", sorted(TEMPLATES))
@pytest.mark.parametrize("paper", sorted(PAPERS))
def test_engine_report_passes_api_projection(template: str, paper: str) -> None:
    res = process_docx(PAPERS[paper](), template_profile(template), meta=META)
    raw = res.report.to_dict()
    raw["layout_changes"] = res.report.layout_changes
    safe = _safe_report(raw)
    assert safe is not None, f"API would refuse this report ({template}, {paper})"
    for key in res.report.layout_changes:
        assert re.match(LAYOUT_CHANGE_KEY, key), key
    for check in res.report.checks:
        assert check.id in CHECK_TITLES, f"no API title for check {check.id}"
    for finding in res.report.findings:
        assert finding.code in FINDING_TEXT or finding.code.startswith("SCOPE_NOT_COVERED."), \
            f"no API explanation for finding {finding.code}"
