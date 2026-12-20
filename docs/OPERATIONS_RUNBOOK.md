# Operations runbook (controlled school deployment)

Purpose: install, run, back up and restore the Docker Compose deployment.
Applies to: `docker-compose.yml`, `.env.example`, `scripts/backup.sh`, `scripts/restore.sh`.

## 1. Server
* Linux host with Docker Engine 24+ and the Compose plugin. Minimum 2 vCPU, **4 GB RAM**
  (ClamAV alone uses ~1 GB), 20 GB disk. Measured peak with 8 users x 3 papers: api 82 MiB,
  worker 60 MiB, postgres 50 MiB, clamav ~1 GiB.
* Only the web container publishes a port (`WEB_PORT`, default 3000). Put it behind an
  HTTPS reverse proxy (Caddy, nginx, IIS ARR) with a real certificate; never expose port 3000
  directly to the internet. Set `EXAM_PUBLIC_APP_URL` to the https address and keep
  `EXAM_COOKIE_SECURE=true`.
* The proxy must forward `X-Real-IP`; login rate limits use it.

## 1b. HTTPS (built in)
* `docker-compose.https.yml` adds an nginx TLS front door (ports 443 and 80 -> redirect), stops
  publishing the plain port, forces Secure cookies and HSTS, and trusts client IPs only from the
  TLS proxy. Start with:
  `docker compose -f docker-compose.yml -f docker-compose.https.yml up -d`
* Certificates go in `./certs` as `fullchain.pem` + `privkey.pem` (key readable by uid 101).
  Use a real certificate (school IT or Let's Encrypt on the host). For a LAN-only pilot,
  `scripts/make_selfsigned_cert.sh <server-name-or-ip>` creates one (browsers warn until trusted).
* Verified 2026-12-11 with a self-signed certificate: HTTP 301 to HTTPS, HTTP/2, HSTS once,
  TLS 1.1 refused, cookies `Secure; HttpOnly; SameSite=Lax`, live E2E 13/13 over HTTPS.

## 1c. E-mail (optional)
Set `EXAM_SMTP_HOST`, `EXAM_SMTP_PORT`, `EXAM_SMTP_USERNAME`, `EXAM_SMTP_PASSWORD`,
`EXAM_SMTP_FROM` (and `EXAM_SMTP_SECURITY=starttls|ssl`) in `.env`. Invitations, reset links
and paper notifications are then e-mailed; staff can opt out of notification e-mails under
My account. The worker never sends mail (it has no network); notices are queued in the database
and the API sends them every 20 s, retrying up to 5 times. Without SMTP everything still works
and administrators copy invitation links by hand.

## 2. First start
1. `cp .env.example .env`, fill every value (`openssl rand -base64 48` for secrets). `chmod 600 .env`.
2. `docker compose up -d --build` and wait until `curl localhost:3000/health/ready` shows
   `"database":"up","queue":"up","scanner":"up"`.
3. Open the site, choose **Set up organisation**, paste `EXAM_BOOTSTRAP_TOKEN`, create the owner,
   then enrol MFA with an authenticator app. Bootstrap is refused without the token.
4. Create centres in Settings, then invite staff from Staff. Each invite produces a one-time
   activation link (valid `EXAM_ACTIVATION_HOURS`, default 72 h) that the admin passes to the
   person; there is no e-mail sending yet.

## 3. Daily operation
* Readiness: `/health/ready` shows `database`, `queue`, `scanner` and `worker`, each `up` or
  `down`; the status is `degraded` if any side service is down. It answers within two seconds
  even then.

  | Down | What staff notice | What to do |
  |---|---|---|
  | `scanner` | Uploads are refused | `docker compose up -d clamav`; it needs about half a minute |
  | `queue` | Uploads are accepted and wait | `docker compose up -d redis`; the papers then finish by themselves |
  | `worker` | Uploads are accepted and wait | `docker compose ps worker-docx`, then `docker compose restart worker-docx` |

* `docker compose ps` shows the worker as `unhealthy` when its loop has stopped or it cannot reach
  Redis for about a minute. Stopping it (`docker compose stop`) lets the paper in progress finish.
* One paper may take at most `EXAM_JOB_TIMEOUT_SECONDS` (default 300). After that the worker
  restarts itself and continues with the other papers.
* A paper that could not be finished is marked failed and its uploader gets a notice. An
  administrator can press Retry on the paper page (three attempts in total).
* Papers expire after the organisation retention period (Settings, default 168 h); the worker
  deletes original and formatted files and marks the job expired.
* Logs are JSON on stdout (`docker compose logs api worker-docx`); they contain ids and codes,
  never paper text.
* ClamAV signatures update through `freshclam` inside the clamav container; it needs outbound
  access to database.clamav.net.

## 4. Backup and restore
* Backup (online): `scripts/backup.sh [dir]` writes `exam.pgdump`, `private-storage.tgz` and
  `SHA256SUMS` (mode 600). Papers inside are AES-GCM encrypted with `EXAM_SECRET_KEY`: store a
  copy of `.env` separately and securely, or the backup cannot be read.
* Restore (destructive): `scripts/restore.sh <dir> --yes` checks the checksums, stops api/worker/web,
  recreates the database, restores the paper store, and restarts.
* Verified 2026-12-11: backup, deliberate damage (10 job rows edited, 20 stored files deleted),
  restore. Afterwards the job table digest and the SHA-256 digest of all 152 stored files matched
  the pre-backup state, RLS still forced on 11 tables, and the live end-to-end check passed 12/12.
* Suggested schedule: nightly backup kept 14 days, plus a copy off the server.

## 5. Upgrades
`docker compose build && docker compose up -d`. The `migrate` service runs Alembic before the API
starts. Take a backup first. Papers being formatted finish before the worker stops, and signed-in
staff stay signed in. Before a release, run `scripts/release_gate.py` (`10_USER_RELEASE_GATE.md`).
