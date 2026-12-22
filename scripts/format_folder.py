"""Format a folder of exam papers on one computer, with no Docker and no database.

Why this exists: the full platform needs PostgreSQL, Redis and a virus scanner, which a
school desktop usually cannot run. The formatting engine itself needs neither -- only
``lxml`` and ``pydantic`` -- so this script gives the exam cell a working tool today.

    python scripts/format_folder.py --in papers --out formatted

Each paper is formatted, independently verified, and sorted by what the checks found:

    formatted/ready/         every check passed
    formatted/needs_review/  formatted, but a person must compare it in Word first
    formatted/reports/       one JSON report per paper
    formatted/summary.csv    one row per paper

A paper that FAILS verification produces no output at all, on purpose: the engine never
hands over a file it could not prove it had preserved.

This is a LOCAL tool for one person's own computer. It has no sign-in, no audit log and no
encryption, so it is not the school deployment: do not run it on a shared server and do not
put its folders on a shared drive. Paper text is never printed -- only file names, counts
and check results.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages/docx_engine/src"))

from docx_engine import LayoutMeta, process_docx
from docx_engine.profile import Profile, baseline_calibri_12
from docx_engine.templates import TEMPLATES, template_profile

STATUS_DIR = {"ready": "ready", "needs_manual_review": "needs_review"}


def load_profile(profile_path: str | None, template: str | None) -> Profile:
    if profile_path:
        return Profile.from_json(Path(profile_path).read_bytes())
    if template:
        return template_profile(template)
    return baseline_calibri_12()


def papers(folder: Path) -> list[Path]:
    """Every .docx in the folder, skipping Word's ~$ lock files and anything hidden."""
    return sorted(p for p in folder.rglob("*.docx")
                  if not p.name.startswith(("~$", ".")))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="format_folder",
        description="Format a folder of .docx exam papers locally (no Docker, no database).")
    ap.add_argument("--in", dest="src", required=True, help="folder holding the papers")
    ap.add_argument("--out", dest="dst", required=True, help="folder to write results into")
    ap.add_argument("--profile", help="path to an approved profile .json")
    ap.add_argument("--template", choices=sorted(TEMPLATES),
                    help=f"built-in template instead of --profile ({', '.join(sorted(TEMPLATES))})")
    ap.add_argument("--title", help="header title to use for every paper")
    ap.add_argument("--title-from-filename", action="store_true",
                    help="use each paper's file name as its header title")
    args = ap.parse_args(argv)

    src, dst = Path(args.src), Path(args.dst)
    if not src.is_dir():
        print(f"Input folder not found: {src}", file=sys.stderr)
        return 1
    try:
        profile = load_profile(args.profile, args.template)
    except Exception as exc:
        print(f"Could not load the profile: {type(exc).__name__}", file=sys.stderr)
        return 1

    found = papers(src)
    if not found:
        print(f"No .docx papers found in {src}")
        return 1
    for sub in ("ready", "needs_review", "reports"):
        (dst / sub).mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []
    counts = {"ready": 0, "needs_manual_review": 0, "failed": 0, "error": 0}

    print(f"Profile: {profile.name} (version {profile.version})")
    print(f"Papers : {len(found)}\n")

    for n, path in enumerate(found, 1):
        rel = path.relative_to(src)
        title = args.title or (path.stem if args.title_from_filename else None)
        try:
            res = process_docx(path.read_bytes(), profile, meta=LayoutMeta(title=title))
        except Exception as exc:  # one bad file must never stop the whole run
            counts["error"] += 1
            rows.append({"paper": str(rel), "status": "error", "reason": type(exc).__name__,
                         "checks_passed": "", "checks_total": "", "output": ""})
            print(f"[{n}/{len(found)}] {rel}  ERROR ({type(exc).__name__})")
            continue

        report = res.report
        counts[report.status] = counts.get(report.status, 0) + 1
        passed = sum(1 for c in report.checks if c.passed)
        out_name = ""
        if res.output is not None and report.status in STATUS_DIR:
            target = dst / STATUS_DIR[report.status] / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(res.output)
            out_name = str(target.relative_to(dst))

        report_path = (dst / "reports" / rel).with_suffix(".json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

        reasons = sorted({f.code for f in report.findings if f.severity == "review"}) or \
                  sorted({c.id for c in report.checks if not c.passed})
        rows.append({"paper": str(rel), "status": report.status,
                     "reason": ";".join(reasons), "checks_passed": passed,
                     "checks_total": len(report.checks), "output": out_name})
        label = {"ready": "READY", "needs_manual_review": "CHECK IN WORD",
                 "failed": "FAILED"}.get(report.status, report.status)
        print(f"[{n}/{len(found)}] {rel}  {label}  ({passed}/{len(report.checks)} checks)"
              + (f"  {', '.join(reasons)}" if reasons else ""))

    with (dst / "summary.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["paper", "status", "reason",
                                                "checks_passed", "checks_total", "output"])
        writer.writeheader()
        writer.writerows(rows)

    print("\n" + "-" * 58)
    print(f"  ready              {counts['ready']:>4}   formatted, every check passed")
    print(f"  check in Word      {counts['needs_manual_review']:>4}   formatted, a person must look")
    print(f"  failed             {counts['failed']:>4}   no output written (not proved safe)")
    print(f"  error              {counts['error']:>4}   could not be opened")
    print("-" * 58)
    print(f"Results: {dst}")
    print(f"Summary: {dst / 'summary.csv'}")
    print("\nAlways open a formatted paper in Microsoft Word and compare it with the\n"
          "original before printing. These checks are a safety net, not a guarantee.")
    if counts["error"] or counts["failed"]:
        return 1
    return 2 if counts["needs_manual_review"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
