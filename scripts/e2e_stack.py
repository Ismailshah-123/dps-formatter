"""Live end-to-end check against a running Docker Compose stack (web + api + worker +
PostgreSQL + Redis + real ClamAV), using synthetic papers only.

What it proves, through the same nginx origin a browser uses:
  1. one-time setup needs the installation token; owner signs in and enrols TOTP MFA
  2. owner creates a centre and invites N teachers; each activates via the one-time link
  3. EICAR test file is rejected by ClamAV; a non-DOCX is rejected by validation
  4. N teachers upload concurrently -> worker formats -> verifier passes -> each downloads;
     downloaded text is compared paragraph-by-paragraph with what was uploaded, fonts
     are checked, and the SHA-256 matches the API record
  5. cross-user isolation: a teacher cannot see another teacher's job
  6. audit chain verifies intact
Prints a JSON summary with latencies. Exit code 0 only if every check passed.

Usage: python scripts/e2e_stack.py --base http://localhost:3000 --token "$EXAM_BOOTSTRAP_TOKEN"
       [--users 8 --papers 3] [--email-domain dps.edu.pk]
--email-domain: when EXAM_ALLOWED_EMAIL_DOMAINS is set (school-only sign-in), give one of the
allowed domains; synthetic addresses become <name>-<run>@<domain>. No e-mail is sent unless
SMTP is configured.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import io
import json
import secrets
import statistics
import struct
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import httpx
from docx import Document
from docx.shared import Pt

PASSWORD = "Synthetic-E2E-Passw0rd!"
EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def totp(secret: str) -> str:
    key = base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", int(time.time() // 30)), hashlib.sha1).digest()
    o = digest[-1] & 0x0F
    return str((struct.unpack(">I", digest[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000).zfill(6)


def synthetic_paper(tag: str) -> tuple[bytes, list[str]]:
    paras = [f"SYNTHETIC TEST PAPER {tag}", "Section A: Multiple choice",
             "Q1. Which gas do plants absorb? (a) Oxygen (b) Carbon dioxide (c) Nitrogen (d) Helium",
             "Q2. 7 \u00d7 8 = ____", "Total marks: 20"]
    doc = Document()
    for i, text in enumerate(paras):
        run = doc.add_paragraph().add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(11 + i % 3)
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Q"
    table.cell(0, 1).text = "Marks"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), paras


class Client:
    def __init__(self, base: str) -> None:
        self.c = httpx.Client(base_url=base, timeout=60, follow_redirects=False)

    def _h(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.c.cookies.get("exam_csrf", "")}

    def get(self, path: str, **kw):
        return self.c.get(path, **kw)

    def post(self, path: str, json_body=None, **kw):
        return self.c.post(path, json=json_body, headers=self._h(), **kw)

    def patch(self, path: str, json_body):
        return self.c.patch(path, json=json_body, headers=self._h())

    def upload(self, name: str, data: bytes):
        return self.c.post("/api/v1/jobs/upload", headers=self._h(),
                           files={"file": (name, data, "application/octet-stream")})


def check(cond: bool, label: str, results: list) -> None:
    results.append({"check": label, "passed": bool(cond)})
    print(("PASS " if cond else "FAIL ") + label, flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:3000")
    ap.add_argument("--token", required=True)
    ap.add_argument("--users", type=int, default=8)
    ap.add_argument("--papers", type=int, default=3)
    ap.add_argument("--email-domain", default="")
    args = ap.parse_args()
    results: list[dict] = []
    slug = f"e2e-{secrets.token_hex(3)}"

    def mail(name: str) -> str:
        return f"{name}-{slug}@{args.email_domain}" if args.email_domain else f"{name}@{slug}.example"

    owner = Client(args.base)
    r = owner.post("/api/v1/auth/bootstrap", {"organization_name": "Synthetic E2E School",
                   "organization_slug": slug, "centre_name": "Main", "owner_name": "E2E Owner",
                   "owner_email": mail("owner"), "password": PASSWORD})
    check(r.status_code == 403, "bootstrap without installation token is refused", results)
    r = owner.post("/api/v1/auth/bootstrap", {"organization_name": "Synthetic E2E School",
                   "organization_slug": slug, "centre_name": "Main", "owner_name": "E2E Owner",
                   "owner_email": mail("owner"), "password": PASSWORD,
                   "bootstrap_token": args.token})
    check(r.status_code == 201, "bootstrap with installation token", results)
    owner.post("/api/v1/auth/login", {"organization_slug": slug, "email": mail("owner"),
                                      "password": PASSWORD})
    secret = owner.post("/api/v1/auth/mfa/setup").json()["secret"]
    r = owner.post("/api/v1/auth/mfa/verify", {"code": totp(secret)})
    check(r.status_code == 200, "owner enrols TOTP MFA", results)
    centre = owner.post("/api/v1/centres", {"name": "Exam Hall"}).json()["id"]

    teachers: list[Client] = []
    for i in range(args.users):
        inv = owner.post("/api/v1/users", {"email": mail(f"t{i}"), "display_name": f"Teacher {i}",
                                           "assignments": [{"role": "teacher", "centre_id": centre}]}).json()
        token = inv["activation_url"].split("#token=")[1]
        t = Client(args.base)
        t.post("/api/v1/auth/activate", {"token": token, "password": PASSWORD})
        ok = t.post("/api/v1/auth/login", {"organization_slug": slug, "email": mail(f"t{i}"),
                                           "password": PASSWORD}).status_code == 200
        if not ok:
            check(False, f"teacher {i} activation + sign-in", results)
        teachers.append(t)
    check(len(teachers) == args.users, f"{args.users} teachers invited, activated and signed in", results)

    # ClamAV and validation gates.
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as z:
        z.writestr("eicar.com", EICAR)
    r = teachers[0].upload("virus.docx", synthetic_paper("V")[0][:0] + zbuf.getvalue())
    check(r.status_code == 400, f"non-DOCX zip rejected by package validation ({r.status_code})", results)
    good, _ = synthetic_paper("EICAR")
    with zipfile.ZipFile(io.BytesIO(good)) as src, zipfile.ZipFile(zbuf := io.BytesIO(), "w") as dst:
        for item in src.infolist():
            dst.writestr(item, src.read(item.filename))
        dst.writestr("word/media/eicar.txt", EICAR)
    r = teachers[0].upload("infected.docx", zbuf.getvalue())
    code = r.json().get("error", {}).get("code") if r.status_code >= 400 else None
    check(code == "MALWARE_SCAN_BLOCKED", f"real ClamAV blocks a DOCX carrying EICAR ({r.status_code} {code})", results)

    # Concurrent upload -> process -> verify -> download.
    def workflow(idx: int) -> dict:
        t = teachers[idx]
        out = {"uploads": [], "ok": True}
        for p in range(args.papers):
            data, paras = synthetic_paper(f"U{idx}-P{p}")
            t0 = time.monotonic()
            r = t.upload(f"Synthetic paper {idx}-{p}.docx", data)
            up_ms = (time.monotonic() - t0) * 1000
            if r.status_code != 201:
                out["ok"] = False
                out["error"] = f"upload {r.status_code} {r.text[:200]}"
                continue
            job_id = r.json()["job_id"]
            deadline = time.monotonic() + 180
            status = "uploaded"
            while time.monotonic() < deadline:
                j = t.get(f"/api/v1/jobs/{job_id}").json()
                status = j["status"]
                if status in {"complete", "failed", "needs_manual_review"}:
                    break
                time.sleep(0.5)
            done_ms = (time.monotonic() - t0) * 1000
            if status != "complete":
                out["ok"] = False
                out["error"] = f"job ended {status}"
                continue
            dl = t.get(f"/api/v1/jobs/{job_id}/download")
            doc = Document(io.BytesIO(dl.content))
            texts = [x.text for x in doc.paragraphs if x.text]
            fonts_ok = all(run.font.name == "Calibri" and run.font.size == Pt(12)
                           for x in doc.paragraphs for run in x.runs)
            same_hash = hashlib.sha256(dl.content).hexdigest() == j["output_sha256"]
            ok = dl.status_code == 200 and texts == paras and fonts_ok and same_hash \
                and j["report"]["passed_check_count"] == j["report"]["check_count"]
            out["ok"] &= ok
            out["uploads"].append({"job_id": job_id, "upload_ms": round(up_ms), "to_ready_ms": round(done_ms),
                                   "text_identical": texts == paras, "calibri_12": fonts_ok, "hash_ok": same_hash})
        return out

    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        outcomes = list(pool.map(workflow, range(args.users)))
    wall = time.monotonic() - t0
    all_up = [u for o in outcomes for u in o["uploads"]]
    check(all(o["ok"] for o in outcomes) and len(all_up) == args.users * args.papers,
          f"{args.users} concurrent users x {args.papers} papers: upload -> format -> verify -> download, "
          "text identical, Calibri 12, hash matches", results)
    for o in outcomes:
        if not o["ok"]:
            print("  error:", o.get("error"), flush=True)

    # Isolation between teachers.
    other_job = outcomes[1]["uploads"][0]["job_id"] if len(outcomes) > 1 and outcomes[1]["uploads"] else None
    if other_job:
        r = teachers[0].get(f"/api/v1/jobs/{other_job}")
        check(r.status_code == 404, "teacher cannot see another teacher's paper", results)
        r = teachers[0].get(f"/api/v1/jobs/{other_job}/download")
        check(r.status_code == 404, "teacher cannot download another teacher's paper", results)
    summary = owner.get("/api/v1/jobs/summary?days=1").json()
    check(summary["ready"] == args.users * args.papers, f"dashboard ready count = {summary['ready']}", results)
    # Release approval workflow through the live worker.
    owner.patch("/api/v1/organization", {"require_release_approval": True})
    inv = owner.post("/api/v1/users", {"email": mail("approver"), "display_name": "E2E Approver",
                                       "assignments": [{"role": "approver", "centre_id": centre}]}).json()
    approver = Client(args.base)
    approver.post("/api/v1/auth/activate", {"token": inv["activation_url"].split("#token=")[1], "password": PASSWORD})
    approver.post("/api/v1/auth/login", {"organization_slug": slug, "email": mail("approver"), "password": PASSWORD})
    data, _ = synthetic_paper("REL")
    rel_id = teachers[0].upload("Release Check.docx", data).json()["job_id"]
    deadline = time.time() + 60
    while time.time() < deadline and teachers[0].get(f"/api/v1/jobs/{rel_id}").json()["status"] != "complete":
        time.sleep(0.3)
    blocked = teachers[0].get(f"/api/v1/jobs/{rel_id}/download")
    notes = approver.get("/api/v1/notifications").json()
    queue = approver.get("/api/v1/jobs?release=mine").json()["items"]
    decided = approver.post(f"/api/v1/jobs/{rel_id}/release", {"decision": "approve", "note": "E2E check"})
    released = teachers[0].get(f"/api/v1/jobs/{rel_id}/download")
    kinds = [n["kind"] for n in teachers[0].get("/api/v1/notifications").json()["items"]]
    check(blocked.status_code == 409 and blocked.json()["error"]["code"] == "RELEASE_PENDING"
          and any(n["kind"] == "release.pending" for n in notes["items"]) and [q["job_id"] for q in queue] == [rel_id]
          and decided.status_code == 200 and released.status_code == 200 and "release.approved" in kinds,
          "release approval: blocked until an approver releases; notifications delivered", results)
    owner.patch("/api/v1/organization", {"require_release_approval": False})
    # Layout profile from the owner's template: page setup + single header + cleanup.
    prof = owner.post("/api/v1/profiles", {"name": "E2E shared layout", "template": "dps_shared_layout_v1"}).json()
    vid = prof["versions"][0]["id"]
    owner.post(f"/api/v1/profiles/{vid}/approve")
    owner.post(f"/api/v1/profiles/{vid}/activate")
    data, paras = synthetic_paper("LAY")
    title = "Mid-Year Synthetic Exam 2026-27 Class X"
    r = teachers[0].c.post("/api/v1/jobs/upload", headers=teachers[0]._h(),
                           files={"file": ("Layout Check.docx", data, "application/octet-stream")},
                           data={"profile_version_id": vid, "header_title": title})
    lay_id = r.json().get("job_id")
    deadline = time.time() + 60
    detail: dict = {}
    while lay_id and time.time() < deadline:
        detail = teachers[0].get(f"/api/v1/jobs/{lay_id}").json()
        if detail["status"] not in ("uploaded", "scanning", "inspecting", "analyzing", "formatting", "verifying"):
            break
        time.sleep(0.3)
    lay_ok = False
    if detail.get("downloadable"):
        out = Document(io.BytesIO(teachers[0].get(f"/api/v1/jobs/{lay_id}/download").content))
        sec = out.sections[0]
        checks_ok = {c["id"]: c["passed"] for c in detail["report"]["checks"]}
        lay_ok = ([p.text for p in out.paragraphs] == paras
                  and (sec.page_width.twips, sec.page_height.twips, sec.left_margin.twips) == (12240, 20160, 1134)
                  and sec.header.paragraphs[0].text.startswith(title + " Page ")
                  and all(checks_ok.get(k) for k in ("I2", "L1", "L2", "L3", "L4", "L7")))
    check(lay_ok, "layout profile from template: Legal page, single header with title, text identical, L checks pass",
          results)
    check(owner.get("/api/v1/audit/verify").json()["intact"], "audit chain intact", results)
    r = owner.post("/api/v1/auth/logout")
    check(r.status_code == 200 and owner.get("/api/v1/auth/me").status_code == 401, "logout ends the session", results)

    lat = sorted(u["to_ready_ms"] for u in all_up) or [0]
    report = {
        "organization": slug, "users": args.users, "papers_per_user": args.papers,
        "jobs": len(all_up), "wall_seconds": round(wall, 1),
        "upload_ms_median": round(statistics.median(u["upload_ms"] for u in all_up)) if all_up else None,
        "upload_to_ready_ms": {"median": round(statistics.median(lat)), "p95": lat[int(len(lat) * 0.95) - 1] if lat else None,
                               "max": lat[-1]},
        "checks_passed": sum(r["passed"] for r in results), "checks_total": len(results),
    }
    print(json.dumps(report, indent=2))
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
