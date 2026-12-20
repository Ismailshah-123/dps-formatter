"""Run every check at the same time: pytest in independent parts, lint, types, frontend.

Purpose: the same checks as running them one after another, in less time. Nothing is left out:
the ``rest`` part is the whole ``tests`` folder minus exactly the files the other parts run,
so a new test file is always picked up.
Parts: engine (tests/unit/test_engine_*.py), tenancy and API shards (PostgreSQL), rest,
ruff, mypy and, with ``--frontend``, typecheck / tests / source audit / production build.
The API shards split the tests pytest COLLECTS from tests/integration/test_api_pg.py, in
order, so every one of them runs in exactly one shard (each builds its own school).
PostgreSQL: these parts drop and rebuild the ``public`` schema, so they must never share a
database. Each shard gets its own ``<database>_shard<n>``, created on first use by the test
owner role. Only point this at the throw-away test server (default port 5433).
Usage: python scripts/run_tests.py [--frontend] [--require-pg]
--require-pg: fail when PostgreSQL is not reachable instead of reporting those tests skipped.
Exit code 0 only when every part passed. Each part's full output is printed if it fails.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWNER = "postgresql+psycopg://exam_owner:owner_pw@127.0.0.1:5433/exam_test"
API_PG = "tests/integration/test_api_pg.py"
SHARDS = 4
APP = "postgresql+psycopg://exam_app:app_pw@127.0.0.1:5433/exam_test"


def shard_envs(base: dict[str, str]) -> list[dict[str, str]] | None:
    """One environment per API shard, each with its own test database (created if missing);
    None if there is no server."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    owner, app = make_url(base["EXAM_TEST_OWNER_URL"]), make_url(base["EXAM_TEST_APP_URL"])
    names = [f"{owner.database}_shard{n}" for n in range(1, SHARDS + 1)]
    if not all(re.fullmatch(r"[a-z0-9_]+", n) for n in names):
        raise SystemExit("the test database name may only use a-z, 0-9 and _")
    engine = create_engine(owner, isolation_level="AUTOCOMMIT",
                           connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as conn:
            have = set(conn.scalars(text("SELECT datname FROM pg_database")))
            for name in names:
                if name not in have:
                    conn.execute(text(f'CREATE DATABASE "{name}"'))
    except Exception as exc:
        print(f"PostgreSQL test server not reachable ({type(exc).__name__})", flush=True)
        return None
    finally:
        engine.dispose()
    return [{**base,
             "EXAM_TEST_OWNER_URL": owner.set(database=n).render_as_string(hide_password=False),
             "EXAM_TEST_APP_URL": app.set(database=n).render_as_string(hide_password=False)}
            for n in names]


def collected(path: str, env: dict[str, str]) -> list[str]:
    """Test ids pytest collects from ``path`` (stops here if collection fails)."""
    p = subprocess.run([sys.executable, "-m", "pytest", path, "--collect-only", "-q", "-p",
                        "no:cacheprovider"], cwd=ROOT, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    ids = [x.strip() for x in p.stdout.splitlines() if x.startswith(path + "::")]
    if p.returncode or not ids:
        raise SystemExit(f"could not collect {path}:\n{p.stdout}{p.stderr}")
    return ids


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frontend", action="store_true")
    ap.add_argument("--require-pg", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")  # npm prints symbols the Windows console lacks
    base = {**os.environ, "PYTHONIOENCODING": "utf-8",
            "EXAM_TEST_OWNER_URL": os.environ.get("EXAM_TEST_OWNER_URL", OWNER),
            "EXAM_TEST_APP_URL": os.environ.get("EXAM_TEST_APP_URL", APP)}
    envs = shard_envs(base)
    if envs is None and args.require_pg:
        return 1
    api_ids = collected(API_PG, base)
    size = -(-len(api_ids) // SHARDS)
    shards = [api_ids[i:i + size] for i in range(0, len(api_ids), size)]
    pytest = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--durations=4"]
    engine_files = [p.relative_to(ROOT).as_posix() for p in sorted(ROOT.glob("tests/unit/test_engine_*.py"))]
    ignore = [f"--ignore={x}" for x in ("tests/tenancy", API_PG, *engine_files)]
    parts: list[tuple[str, list[str], dict[str, str], Path]] = [
        ("engine", [*pytest, *engine_files], base, ROOT),
        ("rest", [*pytest, "tests", *ignore], base, ROOT),
        ("tenancy", [*pytest, "tests/tenancy"], base, ROOT),
        *((f"api {n}", [*pytest, *ids], envs[n - 1] if envs else base, ROOT)
          for n, ids in enumerate(shards, 1)),
        ("ruff", [sys.executable, "-m", "ruff", "check", "."], base, ROOT),
        ("mypy", [sys.executable, "-m", "mypy", "packages/docx_engine/src", "--ignore-missing-imports"], base, ROOT),
    ]
    if args.frontend:
        npm = shutil.which("npm") or "npm"
        parts += [(f"web {s}", [npm, "run", s], base, ROOT / "frontend")
                  for s in ("typecheck", "test", "audit:source", "build")]

    def run(part: tuple[str, list[str], dict[str, str], Path]) -> tuple[str, int, float, str]:
        name, cmd, env, cwd = part
        t0 = time.monotonic()
        p = subprocess.run(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace")
        return name, p.returncode, time.monotonic() - t0, p.stdout

    t0 = time.monotonic()
    totals = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=min(len(parts), max(2, (os.cpu_count() or 4) - 2))) as pool:
        for name, code, secs, out in pool.map(run, parts):
            lines = [x for x in out.strip().splitlines() if x.strip()]
            summary = next((x for x in reversed(lines) if re.search(r"\d+ (passed|failed|skipped)", x)), "") \
                if "pytest" in parts[[p[0] for p in parts].index(name)][1] else (lines[-1] if lines else "")
            for n, word in re.findall(r"(\d+) (passed|failed|skipped|error)", summary) if "passed" in summary or "failed" in summary else []:
                totals[word] += int(n)
            print(f"{'PASS' if code == 0 else 'FAIL'}  {name:<18} {secs:5.1f} s  {summary.strip()}", flush=True)
            if code:
                failed.append(name)
                print(out, flush=True)
            for x in lines:
                if x.startswith("SKIPPED") or re.match(r"[ \d.]+s (call|setup|teardown)", x):
                    print("      " + x[:160], flush=True)
    print(f"pytest total: {totals['passed']} passed, {totals['failed']} failed, {totals['error']} errors, "
          f"{totals['skipped']} skipped; wall {time.monotonic() - t0:.1f} s")
    if failed:
        print("FAILED: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
