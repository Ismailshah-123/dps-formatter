"""The 10-user release gate (docs/10_USER_RELEASE_GATE.md), run for real and measured.

Purpose: prove the eight scenarios of the gate against a live, disposable Docker stack (nginx,
API, worker, PostgreSQL, Redis, real ClamAV), with two schools, ten staff users working at the
same moment and synthetic papers only:
  1  ten users sign in at the same time; each session is its own user
  2  every user uploads different papers; nobody sees or receives another user's paper
  3  no duplicate processing (one claim and one completion per paper)
  4  worker restart, worker crash, Redis outage, a paper that hangs, scanner outage, API
     container replaced: nothing is lost, nothing is produced twice, a paper that cannot finish
     is reported to its uploader, and the site comes back by itself
  5  one user's sign-out does not touch the others
  6  roles are enforced on direct API requests, not only hidden in the menu
  7  downloads are refused unless the paper is complete and verified
  8  p50/p95 times, error rate, queue wait, worker throughput and database connections
The limits in LIMITS were written before the first run; change them only by decision, not to
make a run pass.
Safety: the script creates its own Compose project (separate containers, network and volumes)
and deletes it at the end. It only accepts project names starting with ``exam-gate``, so it can
never restart, change or delete the school's stack. It needs about 1.5 GB of free memory:
on a small computer stop the normal stack first (``docker compose stop``).
Usage: python scripts/release_gate.py [--email-domain dps.edu.pk] [--out report.json] [--no-build] [--keep]
Exit code 0 only if every check passed. Used by: release checks; not part of the product.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import secrets
import statistics
import subprocess
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from docx import Document
from e2e_stack import PASSWORD, Client, totp

ROOT = Path(__file__).resolve().parents[1]
USERS_PER_SCHOOL = 5
PAPERS = 4
LIMITS = {  # decided before the first run (2026-12-20)
    "login_p95_ms": 3000, "upload_p95_ms": 2000, "status_p95_ms": 500, "download_p95_ms": 1000,
    "upload_to_ready_p95_ms": 10000, "server_errors": 0, "db_connections_max": 30,
}
DONE = {"complete", "failed", "needs_manual_review"}


class Stack:
    """The disposable Compose project."""

    def __init__(self, project: str, port: int) -> None:
        if not project.startswith("exam-gate"):
            raise SystemExit("the project name must start with exam-gate (this stack is deleted at the end)")
        self.project, self.base = project, f"http://localhost:{port}"
        self.env = {**os.environ, "WEB_PORT": str(port), "MSYS_NO_PATHCONV": "1"}

    def compose(self, *args: str, check: bool = True, **kw) -> subprocess.CompletedProcess[str]:
        p = subprocess.run(["docker", "compose", "-p", self.project, *args], cwd=ROOT, env=self.env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
        if check and p.returncode:
            raise RuntimeError(f"docker compose {' '.join(args[:3])} failed: {p.stderr[-800:]}")
        return p

    def sql(self, query: str) -> list[list[str]]:
        out = self.compose("exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "exam", "-AtF", "\t",
                           "-c", query).stdout
        return [x.split("\t") for x in out.splitlines() if x.strip()]

    def worker(self, fmt: str) -> str:
        return self.inspect("worker-docx", fmt)

    def inspect(self, service: str, fmt: str) -> str:
        cid = self.compose("ps", "-aq", service).stdout.strip()
        return subprocess.run(["docker", "inspect", "-f", fmt, cid], capture_output=True, text=True).stdout.strip()


class TimedClient(Client):
    """Records (kind, status, milliseconds) of every request."""

    log: list[tuple[str, int, float]] = []

    def __init__(self, base: str) -> None:
        super().__init__(base)

        def record(response) -> None:
            response.read()
            path = response.request.url.path
            kind = ("login" if path.endswith("/auth/login") else "upload" if path.endswith("/upload")
                    else "download" if path.endswith("/download")
                    else "status" if path.startswith("/api/v1/jobs/") and response.request.method == "GET"
                    else "other")
            TimedClient.log.append((kind, response.status_code, response.elapsed.total_seconds() * 1000))
        self.c.event_hooks = {"response": [record]}


def paper(paragraphs: int) -> bytes:
    """A synthetic paper whose first line holds the placeholder TAGTAG (see ``tagged``)."""
    doc = Document()
    doc.add_paragraph("SYNTHETIC GATE PAPER TAGTAG")
    for i in range(1, paragraphs):
        doc.add_paragraph(f"Q{i}. Invented question number {i} for testing only.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def tagged(template: bytes, tag: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(template)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml":
                data = data.replace(b"TAGTAG", tag.encode("ascii"))
            dst.writestr(item, data)
    return out.getvalue()


def pct(values: list[float], q: float) -> int:
    v = sorted(values)
    return round(v[min(len(v) - 1, max(0, round(q * len(v) + 0.5) - 1))]) if v else -1


def wait_for(test, seconds: float, step: float = 0.25):
    """The first true value of ``test()`` within ``seconds``, else its last value."""
    end = time.monotonic() + seconds
    while not (value := test()) and time.monotonic() < end:
        time.sleep(step)
    return value


class Gate:
    def __init__(self, stack: Stack, token: str, domain: str) -> None:
        self.s, self.token, self.domain = stack, token, domain
        self.results: list[dict] = []
        self.t0 = time.monotonic()
        self.pool = ThreadPoolExecutor(max_workers=2 * USERS_PER_SCHOOL)
        self.light, self.medium, self.large = paper(12), paper(500), paper(6000)

    def check(self, ok: bool, label: str, detail: str = "") -> None:
        self.results.append({"check": label, "passed": bool(ok), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'} [{time.monotonic() - self.t0:5.1f} s] {label}"
              + (f" ({detail})" if detail else ""), flush=True)

    # ------------------------------------------------------------------ set-up
    def school(self, name: str) -> dict:
        slug = f"gate-{name.lower()}-{secrets.token_hex(3)}"

        def mail(who: str) -> str:
            return f"{who}-{slug}@{self.domain}" if self.domain else f"{who}@{slug}.example"
        owner = TimedClient(self.s.base)
        r = owner.post("/api/v1/auth/bootstrap", {
            "organization_name": f"Synthetic Gate {name}", "organization_slug": slug, "centre_name": "Main",
            "owner_name": "Gate Owner", "owner_email": mail("owner"), "password": PASSWORD,
            "bootstrap_token": self.token})
        r.raise_for_status()
        owner.post("/api/v1/auth/login", {"organization_slug": slug, "email": mail("owner"), "password": PASSWORD})
        secret = owner.post("/api/v1/auth/mfa/setup").json()["secret"]
        owner.post("/api/v1/auth/mfa/verify", {"code": totp(secret)}).raise_for_status()
        centres = [owner.post("/api/v1/centres", {"name": n}).json()["id"] for n in ("North", "South")]
        users = []
        for i in range(USERS_PER_SCHOOL):
            role, centre = ("centre_manager", centres[1]) if i == 0 else ("teacher", centres[0])
            inv = owner.post("/api/v1/users", {"email": mail(f"u{i}"), "display_name": f"Gate {name}{i}",
                                               "assignments": [{"role": role, "centre_id": centre}]}).json()
            users.append({"school": name, "slug": slug, "email": mail(f"u{i}"), "role": role,
                          "tag": f"{name}{i}", "client": TimedClient(self.s.base),
                          "token": inv["activation_url"].split("#token=")[1]})
        return {"slug": slug, "owner": owner, "users": users}

    # ------------------------------------------------------------------ papers
    def send(self, user: dict, template: bytes, name: str) -> dict:
        t = time.monotonic()
        r = user["client"].upload(f"{name}.docx", tagged(template, f"{user['tag']}-{name}"))
        body = r.json()
        return {"user": user, "name": name, "code": r.status_code, "id": body.get("job_id"),
                "queue": body.get("queue_status"), "sent": t, "paragraphs": template}

    def status(self, job: dict) -> str:
        return job["user"]["client"].get(f"/api/v1/jobs/{job['id']}").json().get("status", "?")

    def finish(self, job: dict, seconds: float = 60) -> dict:
        """Poll like the browser, download, and check it is this user's own paper, unchanged."""
        if job["code"] != 201:
            return {**job, "status": f"upload {job['code']}", "ok": False}
        job["status"] = wait_for(lambda: (s := self.status(job)) in DONE and s, seconds, 0.4) or self.status(job)
        job["ready_ms"] = (time.monotonic() - job["sent"]) * 1000
        job["ok"] = False
        if job["status"] == "complete":
            c = job["user"]["client"]
            detail = c.get(f"/api/v1/jobs/{job['id']}").json()
            data = c.get(f"/api/v1/jobs/{job['id']}/download").content
            texts = [p.text for p in Document(io.BytesIO(data)).paragraphs]
            source = tagged(job["paragraphs"], f"{job['user']['tag']}-{job['name']}")
            job["ok"] = (hashlib.sha256(data).hexdigest() == detail["output_sha256"]
                         and texts == [p.text for p in Document(io.BytesIO(source)).paragraphs])
        return job

    def once_each(self, jobs: list[dict], attempts: int = 1) -> tuple[bool, str]:
        """One claim (or ``attempts``) and exactly one completion per paper, from the database."""
        ids = ",".join(f"'{j['id']}'" for j in jobs)
        rows = self.s.sql(
            "SELECT j.processing_attempts, count(a.id) FROM jobs j LEFT JOIN audit_events a ON a.target_id = j.id::text "
            f"AND a.action = 'job.processing_completed' WHERE j.id IN ({ids}) GROUP BY j.id, j.processing_attempts")
        good = sum(r == [str(attempts), "1"] for r in rows)
        return good == len(jobs), f"{good}/{len(jobs)} papers: {attempts} claim(s), 1 result"

    def ready(self) -> dict:
        return self.schools[0]["owner"].get("/health/ready").json()

    # ------------------------------------------------------------------ scenarios
    def run(self) -> dict:
        with ThreadPoolExecutor(2) as two:
            self.schools = list(two.map(self.school, "AB"))
        self.users = [u for s in self.schools for u in s["users"]]
        list(self.pool.map(lambda u: u["client"].post(
            "/api/v1/auth/activate", {"token": u["token"], "password": PASSWORD}).raise_for_status(), self.users))
        TimedClient.log.clear()
        numbers = self.normal_load()
        self.isolation_and_roles()
        self.worker_restart()
        self.worker_crash()
        self.redis_outage()
        self.hanging_paper()
        self.sign_out()
        self.scanner_outage()
        return numbers

    def normal_load(self) -> dict:
        gate = threading.Barrier(len(self.users))

        def sign_in(u: dict) -> bool:
            gate.wait()
            r = u["client"].post("/api/v1/auth/login", {"organization_slug": u["slug"], "email": u["email"],
                                                        "password": PASSWORD})
            return r.status_code == 200 and u["client"].get("/api/v1/auth/me").json()["email"] == u["email"]
        good = list(self.pool.map(sign_in, self.users))
        self.check(all(good), "1  ten users sign in at the same moment, each as themselves", f"{sum(good)}/{len(good)}")

        sampler = subprocess.Popen(
            ["docker", "compose", "-p", self.s.project, "exec", "-T", "postgres", "psql", "-U", "postgres", "-Atq"],
            cwd=ROOT, env=self.s.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        samples: list[str] = []
        reader = threading.Thread(target=lambda: samples.extend([sampler.communicate(
            "SELECT count(*), count(*) FILTER (WHERE state <> 'idle') FROM pg_stat_activity "
            "WHERE usename = 'exam_app' \\watch i=0.2 c=30\n")[0]]), daemon=True)
        reader.start()

        def work(u: dict) -> list[dict]:
            return [self.finish(self.send(u, self.light, f"load-{n}")) for n in range(PAPERS)]
        t = time.monotonic()
        jobs = [j for js in self.pool.map(work, self.users) for j in js]
        wall = time.monotonic() - t
        self.jobs = jobs
        self.check(all(j["ok"] for j in jobs), "2  every user gets exactly their own papers back, text identical",
                   f"{sum(j['ok'] for j in jobs)}/{len(jobs)}")
        self.check(*self._label("3  no duplicate processing", self.once_each(jobs)))
        reader.join(timeout=15)
        counts = [tuple(map(int, x.split("|"))) for x in "".join(samples).split() if "|" in x]
        ids = ",".join(f"'{j['id']}'" for j in jobs)
        waits = self.s.sql(
            "SELECT extract(epoch FROM min(a.created_at) FILTER (WHERE a.metadata_json->>'to' = 'scanning') - j.created_at) * 1000, "
            "extract(epoch FROM min(a.created_at) FILTER (WHERE a.metadata_json->>'to' = 'complete') "
            "- min(a.created_at) FILTER (WHERE a.metadata_json->>'to' = 'scanning')) * 1000 "
            f"FROM jobs j JOIN audit_events a ON a.target_id = j.id::text WHERE j.id IN ({ids}) GROUP BY j.id, j.created_at")
        wait, proc = [float(r[0]) for r in waits], [float(r[1]) for r in waits]
        log = list(TimedClient.log)
        out = {"users": len(self.users), "schools": 2, "papers": len(jobs), "wall_seconds": round(wall, 1),
               "papers_per_minute": round(len(jobs) / wall * 60),
               "requests": len(log), "server_errors": sum(s >= 500 for _, s, _ in log),
               "queue_wait_ms": {"p50": pct(wait, .5), "p95": pct(wait, .95)},
               "worker_ms_per_paper": {"p50": pct(proc, .5), "p95": pct(proc, .95)},
               "upload_to_ready_ms": {"p50": pct([j["ready_ms"] for j in jobs], .5),
                                      "p95": pct([j["ready_ms"] for j in jobs], .95)},
               "db_connections": {"max": max((c[0] for c in counts), default=-1),
                                  "max_active": max((c[1] for c in counts), default=-1), "samples": len(counts)}}
        for kind in ("login", "upload", "status", "download"):
            ms = [m for k, _, m in log if k == kind]
            out[f"{kind}_ms"] = {"n": len(ms), "p50": pct(ms, .5), "p95": pct(ms, .95),
                                 "mean": round(statistics.mean(ms)) if ms else -1}
        over = [f"{k} p95 {out[f'{k}_ms']['p95']}" for k in ("login", "upload", "status", "download")
                if not 0 <= out[f"{k}_ms"]["p95"] <= LIMITS[f"{k}_p95_ms"]]
        if out["upload_to_ready_ms"]["p95"] > LIMITS["upload_to_ready_p95_ms"]:
            over.append("upload to ready")
        if out["server_errors"] > LIMITS["server_errors"]:
            over.append("server errors")
        if not 0 < out["db_connections"]["max"] <= LIMITS["db_connections_max"]:
            over.append("database connections")
        self.check(not over, "8  times, errors and database connections within the limits",
                   ", ".join(over) or f"upload to ready p95 {out['upload_to_ready_ms']['p95']} ms, 0 server errors")
        return out

    @staticmethod
    def _label(label: str, result: tuple[bool, str]) -> tuple[bool, str, str]:
        return result[0], label, result[1]

    def isolation_and_roles(self) -> None:
        a, b = self.schools
        firsts = {u["tag"]: next(j for j in self.jobs if j["user"] is u) for u in self.users}
        allowed = refused = 0
        for u in self.users:
            for tag, job in firsts.items():
                codes = [u["client"].get(f"/api/v1/jobs/{job['id']}{x}").status_code for x in ("", "/download")]
                if tag == u["tag"]:
                    allowed += codes == [200, 200]
                else:
                    refused += codes == [404, 404]
        n = len(self.users)
        owners = [x["owner"].get(f"/api/v1/jobs/{firsts[t]['id']}").status_code for x, t in ((a, "B1"), (b, "A1"))]
        self.check(allowed == n and refused == n * (n - 1) and owners == [404, 404],
                   "2  no user or owner can open another user's or school's paper by its address",
                   f"{refused}/{n * (n - 1)} refused, owners of the other school {owners}")
        teacher, manager = a["users"][1]["client"], a["users"][0]["client"]
        job = firsts["A1"]["id"]
        draft = a["owner"].post("/api/v1/profiles", {"name": "Gate draft", "template": "dps_senior_v1"}).json()["versions"][0]["id"]
        tries = [("GET", "/users", None), ("POST", "/users", {"email": f"new-{a['slug']}@{self.domain or 'example.com'}", "display_name": "Not allowed",
                                     "assignments": [{"role": "org_admin"}]}),
                 ("GET", "/audit/events", None), ("POST", "/centres", {"name": "Not allowed"}),
                 ("PATCH", "/organization", {"require_release_approval": True}),
                 ("POST", "/profiles", {"name": "Not allowed", "template": "dps_senior_v1"}),
                 ("POST", f"/profiles/{draft}/approve", None), ("POST", f"/profiles/{draft}/activate", None),
                 ("POST", f"/jobs/{job}/retry", None)]

        def code(c: Client, method: str, path: str, body) -> int:
            path = "/api/v1" + path
            return (c.get(path) if method == "GET" else c.patch(path, body) if method == "PATCH" else c.post(path, body)).status_code
        teacher_codes = [code(teacher, *t) for t in tries]
        # A centre manager may draft a profile for their own centre, so that one is left out.
        manager_codes = [code(manager, *t) for t in tries if t[1] != "/profiles"]
        anonymous = [code(TimedClient(self.s.base), *t) for t in tries]
        no_csrf = teacher.c.post("/api/v1/jobs/upload", files={"file": ("x.docx", b"x")}).status_code
        owner_ok = a["owner"].get("/api/v1/users").status_code
        self.check(set(teacher_codes) == {403} and set(manager_codes) == {403} and set(anonymous) <= {401, 403}
                   and no_csrf == 403 and owner_ok == 200,
                   "6  roles are enforced on direct API requests",
                   f"teacher {teacher_codes}, manager {manager_codes}, signed out {sorted(set(anonymous))}, no CSRF token {no_csrf}")

    def worker_restart(self) -> None:
        jobs = list(self.pool.map(lambda u: self.send(u, self.medium, "restart"), self.users))
        running = sum(self.status(j) not in DONE for j in jobs)
        before = self.s.worker("{{.State.StartedAt}}")
        self.s.compose("restart", "worker-docx")
        jobs = list(self.pool.map(self.finish, jobs))
        once, detail = self.once_each(jobs)
        self.check(running > 0 and before != self.s.worker("{{.State.StartedAt}}") and once and all(j["ok"] for j in jobs),
                   "4a worker restarted while papers wait: all finish, none twice",
                   f"{running} unfinished at the restart; {detail}")

    def worker_crash(self) -> None:
        victim = self.send(self.users[1], self.large, "crash")
        others = [self.send(u, self.light, "after-crash") for u in self.users[2:4]]
        caught = wait_for(lambda: self.status(victim) in {"formatting", "validating"}, 15, 0.1)
        early = victim["user"]["client"].get(f"/api/v1/jobs/{victim['id']}/download")
        self.check(early.status_code == 409 and early.json()["error"]["code"] == "OUTPUT_NOT_READY",
                   "7  download refused while the paper is not verified", f"HTTP {early.status_code}")
        self.s.compose("kill", "-s", "KILL", "worker-docx")
        self.s.compose("up", "-d", "--no-deps", "--no-build", "worker-docx")
        others = list(self.pool.map(self.finish, others))
        stuck = self.status(victim)
        # The lease normally runs out after ten minutes; move its end to now instead of waiting.
        self.s.sql(f"UPDATE jobs SET processing_lease_expires_at = now() WHERE id = '{victim['id']}' AND status = 'formatting'")
        failed = wait_for(lambda: self.status(victim) == "failed", 40, 0.5)
        client = victim["user"]["client"]
        reason = (client.get(f"/api/v1/jobs/{victim['id']}").json().get("report") or {}).get("reason_code")
        told = [n["kind"] for n in client.get("/api/v1/notifications").json()["items"] if n["job_id"] == victim["id"]]
        self.check(bool(caught) and stuck == "formatting" and all(j["ok"] for j in others) and bool(failed)
                   and reason == "STALE_LEASE_EXPIRED" and told == ["job.failed"],
                   "4b worker killed inside a paper: other papers finish, its uploader is told",
                   f"caught in processing: {bool(caught)}, then {stuck}, {reason}, notice {told}")
        retry = self.schools[0]["owner"].post(f"/api/v1/jobs/{victim['id']}/retry").status_code
        done = self.finish(victim)
        once, detail = self.once_each([victim], attempts=2)
        self.check(retry == 202 and done["ok"] and once, "4c an administrator's retry finishes the crashed paper once", detail)

    def redis_outage(self) -> None:
        started = self.s.worker("{{.State.StartedAt}} {{.RestartCount}}")
        self.s.compose("stop", "-t", "5", "redis")
        down = self.ready()
        jobs = list(self.pool.map(lambda u: self.send(u, self.light, "outage"), self.users))
        waiting = [self.status(j) for j in jobs]
        self.s.compose("start", "redis")
        t = time.monotonic()
        jobs = list(self.pool.map(self.finish, jobs))
        recovery = time.monotonic() - t
        once, detail = self.once_each(jobs)
        same = started == self.s.worker("{{.State.StartedAt}} {{.RestartCount}}")
        self.check(down["status"] == "degraded" and down["queue"] == "down"
                   and {j["code"] for j in jobs} == {201} and {j["queue"] for j in jobs} == {"pending_dispatch"}
                   and set(waiting) == {"uploaded"} and once and all(j["ok"] for j in jobs) and same,
                   "4d Redis outage: uploads are accepted, wait, and all finish once",
                   f"{detail}; done {recovery:.0f} s after Redis came back; worker did not crash: {same}")

    def hanging_paper(self) -> None:
        code = ("import re\nfrom apps.worker_docx.heartbeat import job_time_limit\n"
                "with job_time_limit(2):\n    re.match(r'(a+)+$', 'a' * 60 + 'b')\n")
        p = self.s.compose("run", "--rm", "--no-deps", "-T", "--entrypoint", "python", "worker-docx", "-c", code,
                           check=False, timeout=60)
        healthy = wait_for(lambda: self.s.worker("{{.State.Health.Status}}") == "healthy", 30, 1)
        self.check(p.returncode == 142 and bool(healthy) and self.ready()["worker"] == "up",
                   "4e a paper that hangs is stopped by the time limit; worker reports healthy",
                   f"exit code {p.returncode} (142 = time limit)")

    def sign_out(self) -> None:
        self.users[2]["client"].post("/api/v1/auth/logout")
        # A session that expires on the server must end too, again only for its own user.
        self.s.sql("UPDATE auth_sessions SET expires_at = now() - interval '1 minute' WHERE user_id = "
                   f"(SELECT id FROM users WHERE email = '{self.users[7]['email']}')")
        codes = [u["client"].get("/api/v1/auth/me").status_code for u in self.users]
        want = [401 if i in (2, 7) else 200 for i in range(len(self.users))]
        self.check(codes == want, "5  sign-out and expiry end one user's session only", str(codes))

    def scanner_outage(self) -> None:
        self.s.compose("stop", "-t", "2", "clamav")
        r = self.users[1]["client"].upload("No scanner.docx", tagged(self.light, "noscan"))
        self.check(r.status_code >= 400 and self.ready()["scanner"] == "down",
                   "4f without the virus scanner uploads are refused",
                   f"HTTP {r.status_code} {r.json().get('error', {}).get('code')}")
        self.api_replaced()
        intact = [s["owner"].get("/api/v1/audit/verify").json()["intact"] for s in self.schools]
        dead = self.s.compose("exec", "-T", "redis", "redis-cli", "XLEN", "examformatter:jobs:dead:v1").stdout.strip()
        self.check(intact == [True, True] and dead == "0", "   audit chains intact, no message given up",
                   f"dead letters: {dead}")


    def api_replaced(self) -> None:
        """Called while the scanner is down: the API must become healthy without it."""
        fmt = '{{(index .NetworkSettings.Networks "' + self.s.project + '_app").IPAddress}}'
        old = self.s.inspect("api", fmt)
        self.s.compose("stop", "api")
        exit_code = self.s.inspect("api", "{{.State.ExitCode}}")
        self.s.compose("rm", "-f", "api")
        holders: list[str] = []
        try:
            for n in range(6):  # fill free addresses until the old one is taken: the API must move
                holders.append(f"{self.s.project}-address-holder-{n}")
                subprocess.run(["docker", "run", "-d", "--rm", "--name", holders[-1], "--network",
                                f"{self.s.project}_app", "redis:7", "sleep", "120"], capture_output=True)
                got = subprocess.run(["docker", "inspect", "-f", fmt, holders[-1]], capture_output=True, text=True)
                if got.stdout.strip() == old:
                    break
            self.s.compose("up", "-d", "--no-deps", "--no-build", "api")
            t = time.monotonic()
            healthy = wait_for(lambda: self.s.inspect("api", "{{.State.Health.Status}}") == "healthy", 40, 0.5)
            took = time.monotonic() - t
            new = self.s.inspect("api", fmt)
            me = wait_for(lambda: self.users[1]["client"].get("/api/v1/auth/me").status_code == 200, 10, 0.5)
        finally:
            subprocess.run(["docker", "rm", "-f", *holders], capture_output=True)
        self.check(bool(healthy) and bool(me) and old != new and exit_code in ("0", "143"),
                   "4g API container replaced without a scanner: healthy again, site and sessions work",
                   f"healthy after {took:.0f} s, address changed: {old != new}, old one exited {exit_code}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="exam-gate")
    ap.add_argument("--port", type=int, default=3100)
    ap.add_argument("--email-domain", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-build", action="store_true",
                    help="use images already tagged <project>-api, -migrate, -worker-docx and -web")
    ap.add_argument("--keep", action="store_true", help="leave the stack running afterwards")
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")
    env_file = dict(x.split("=", 1) for x in (ROOT / ".env").read_text(encoding="utf-8").splitlines()
                    if "=" in x and not x.lstrip().startswith("#"))
    stack = Stack(args.project, args.port)
    t = time.monotonic()
    ok = False
    report: dict = {}
    try:
        stack.compose("up", "-d", "--no-build" if args.no_build else "--build")
        probe = Client(stack.base)

        def up() -> bool:
            try:
                return probe.get("/health/ready").json().get("status") == "ok"
            except Exception:
                return False
        if not wait_for(up, 180, 1):
            raise RuntimeError("the stack did not become ready: " + stack.compose("ps").stdout)
        print(f"stack ready after {time.monotonic() - t:.0f} s", flush=True)
        gate = Gate(stack, env_file["EXAM_BOOTSTRAP_TOKEN"].strip(), args.email_domain)
        try:
            report = gate.run()
        finally:
            report.update(limits=LIMITS, checks=gate.results, gate_seconds=round(time.monotonic() - gate.t0))
        ok = all(r["passed"] for r in gate.results)
    finally:
        if not args.keep:
            stack.compose("down", "-v", "--remove-orphans", check=False)
    print(json.dumps({k: v for k, v in report.items() if k != "checks"}, indent=2))
    print(f"{sum(r['passed'] for r in report['checks'])} of {len(report['checks'])} checks passed")
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
