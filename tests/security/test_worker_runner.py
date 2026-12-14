"""The sandbox runner: rejects hostile input cleanly and enforces output rules."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.fixtures_synthetic.builders import add_zip_entry, simple_docx, with_tracked_change

ROOT = Path(__file__).resolve().parents[2]
ENV = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT / "packages/docx_engine/src"), str(ROOT)])}


def run(tmp_path, data: bytes):
    src, out, rep = tmp_path / "in.docx", tmp_path / "out.docx", tmp_path / "rep.json"
    src.write_bytes(data)
    proc = subprocess.run(
        [sys.executable, "-m", "apps.worker_docx.runner", str(src), str(out), str(rep)],
        cwd=ROOT, env=ENV, capture_output=True, text=True, timeout=60)
    return proc, out, json.loads(rep.read_text())


def test_ready_document(tmp_path):
    proc, out, rep = run(tmp_path, simple_docx())
    assert proc.returncode == 0 and out.exists() and rep["status"] == "ready"


def test_needs_review_exit_code(tmp_path):
    proc, _out, rep = run(tmp_path, with_tracked_change(simple_docx()))
    assert proc.returncode == 2 and rep["status"] == "needs_manual_review"


@pytest.mark.parametrize("data,code", [
    (b"not a docx", "NOT_ZIP"),
    (add_zip_entry(simple_docx(), "word/vbaProject.bin", b"x"), "MACRO_ENABLED"),
    (add_zip_entry(simple_docx(), "../evil", b"x"), "UNSAFE_PATH"),
])
def test_hostile_input_rejected_without_output(tmp_path, data, code):
    proc, out, rep = run(tmp_path, data)
    assert proc.returncode == 1 and not out.exists()
    assert rep == {"status": "rejected", "code": code}
