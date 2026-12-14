"""Sandboxed one-shot runner for the DOCX engine.

Purpose: process ONE file with hard OS resource limits (CPU seconds, address space, output
file size, no core dumps) so a hostile document cannot exhaust the host. In production this
runs inside the network-less ``worker-docx`` container (read-only root, tmpfs workdir, no
capabilities); the limits here are a second layer of defence.
Inputs: paths for input .docx, profile JSON (optional), output .docx, report JSON.
Outputs: exit code 0 ready / 2 needs review / 1 failed or rejected / 3 resource limit hit.
Security: never logs document content; error output contains engine codes only.
Used by: queue consumer (Day 2), CLI smoke tests.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:  # POSIX only; Windows dev machines skip the OS limits (containers enforce them in prod)
    import resource
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]

from docx_engine import EngineError, Profile, baseline_calibri_12, process_docx

CPU_SECONDS = 60
ADDRESS_SPACE = 1024 * 1024 * 1024  # 1 GiB
MAX_OUTPUT_BYTES = 64 * 1024 * 1024


def apply_limits() -> None:
    """Best-effort POSIX limits (silently skipped on platforms without ``resource``)."""
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT_BYTES, MAX_OUTPUT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("report")
    ap.add_argument("--profile")
    args = ap.parse_args(argv)
    apply_limits()
    try:
        profile = Profile.from_json(Path(args.profile).read_bytes()) if args.profile \
            else baseline_calibri_12()
        result = process_docx(Path(args.input).read_bytes(), profile)
    except EngineError as exc:
        Path(args.report).write_text(json.dumps({"status": "rejected", "code": exc.code}))
        print(exc.code, file=sys.stderr)
        return 1
    except MemoryError:
        Path(args.report).write_text(json.dumps({"status": "failed", "code": "RESOURCE_LIMIT"}))
        return 3
    Path(args.report).write_text(json.dumps(result.report.to_dict()))
    if result.output is not None:
        Path(args.output).write_bytes(result.output)
    return {"ready": 0, "needs_manual_review": 2}.get(result.report.status, 1)


if __name__ == "__main__":
    raise SystemExit(main())
