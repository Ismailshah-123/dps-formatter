"""Command-line tools: ``python -m docx_engine <inspect|format|profile-template> ...``.

``inspect``  survey a sample paper's real formatting + findings (content-free unless --text)
``format``   apply a profile to a .docx, verify, write output only if checks allow
Exit codes: 0 ready, 2 needs manual review, 1 failed / error.
For local use by developers and the design-partner intake; never prints document text
unless ``--text`` is passed explicitly to ``inspect``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .blocks import extract_blocks, parse_content_parts
from .errors import EngineError
from .inventory import detect_findings, structural_inventory
from .package import DocxPackage
from .pipeline import process_docx
from .profile import Profile, baseline_calibri_12
from .survey import survey
from .verify import STATUS_FAILED, STATUS_REVIEW


def _load_profile(path: str | None) -> Profile:
    return Profile.from_json(Path(path).read_bytes()) if path else baseline_calibri_12()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="docx_engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("inspect", help="survey a sample paper's formatting")
    pi.add_argument("file")
    pi.add_argument("--profile")
    pi.add_argument("--text", action="store_true", help="include 40-char previews (LOCAL use only)")
    pi.add_argument("--no-blocks", action="store_true", help="omit the per-block table")
    pf = sub.add_parser("format", help="format + verify a .docx")
    pf.add_argument("file")
    pf.add_argument("-o", "--output", required=True)
    pf.add_argument("--profile")
    pf.add_argument("--report", help="write the JSON report here")
    sub.add_parser("profile-template", help="print the baseline profile JSON")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "profile-template":
            print(baseline_calibri_12().model_dump_json(indent=2))
            return 0
        data = Path(args.file).read_bytes()
        profile = _load_profile(getattr(args, "profile", None))
        if args.cmd == "inspect":
            pkg = DocxPackage.from_bytes(data)
            parsed = parse_content_parts(pkg)
            result = survey(pkg, include_text=args.text)
            if args.no_blocks:
                result.pop("blocks")
            result["findings"] = [f.to_dict() for f in detect_findings(
                pkg, parsed, profile, extract_blocks(parsed))]
            result["inventory_counts"] = structural_inventory(pkg, parsed)["counts"]
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0
        res = process_docx(data, profile)
        report = res.report.to_dict()
        if args.report:
            Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
        if res.output is not None:
            Path(args.output).write_bytes(res.output)
        print(json.dumps({k: report[k] for k in ("status", "label", "findings", "rules_applied",
                                                  "skipped_runs")}, indent=2))
        failed = [c["id"] for c in report["checks"] if not c["passed"]]
        if failed:
            print(f"FAILED CHECKS: {', '.join(failed)}", file=sys.stderr)
        return {STATUS_FAILED: 1, STATUS_REVIEW: 2}.get(report["status"], 0)
    except EngineError as exc:
        print(f"{exc.code}: {exc.message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
