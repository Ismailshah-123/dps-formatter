# Known limitations (2026-12-20, milestone 6)

What the product does not do, or has not been proven to do. Exact test evidence is in the
milestone reports; this list replaces the Day 29 version, whose "not verified" items (Docker,
PostgreSQL, Redis, ClamAV, upload to download, backup and restore) have been run since then.

## Deployment
- **Never run on the school server yet.** Everything was tested on one Windows 11 computer with
  Docker Desktop. It still needs the real DPS e-mail domain, the school IP ranges, a real
  certificate, and one full run on the school network.
- **One server, one API process.** The sign-in rate limiter lives in the memory of the API
  process. Do not start a second API container without moving it to Redis.
- **Papers are stored on the server's disk**, encrypted with `EXAM_SECRET_KEY`. There is no
  key-management service. Losing `.env` means losing the stored papers: back it up separately.
- **No monitoring or alerts.** `/health/ready` and the container health show problems, but nobody
  is told automatically. Someone has to look, or the school has to connect its own monitoring.
- E-mail was tested with a local mail sink only, not with a real provider.
- No outside penetration test has been done.

## Processing
- The engine runs inside the worker process. One paper may take at most
  `EXAM_JOB_TIMEOUT_SECONDS` (300 s); then the worker restarts itself. The other papers continue.
  The paper that hung is reported as failed about ten minutes after it started, and an
  administrator can retry it (three attempts in total).
- After a worker crash in the middle of a paper, that paper is failed and reported, not retried
  automatically: an unfinished output file may exist and is cleaned up by the retry.
- Papers held as "needs manual review" (mostly text boxes and content controls) cannot be
  downloaded. Whether an approver may release them is an open question for the owner.

## Formatting
- Only approved rules run. Not built: question numbering and indentation, Urdu font and size
  (needs the school's choice), section page breaks (kept exactly as typed).
- Floating pictures wider than the page are reported, not resized: labels and arrows drawn over
  a diagram would no longer line up, which would change what the question shows.
- The checks prove that text, order, equations and pictures are unchanged. They do not prove how
  the page looks. Word is not installed on the test computer; visual checks used LibreOffice with
  fonts of the same width. Open each paper in Word before printing.
- Warnings about blank pages are estimates, because the engine does not lay out pages.
- Never say "100% unchanged". Say "automated content checks passed".

## AI
AI is off, is not connected to the worker, and cannot change a document.
