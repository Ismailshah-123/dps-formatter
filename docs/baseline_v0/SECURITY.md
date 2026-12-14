# Security Requirements and Threat Model

## 1. Assets
Confidential exam questions, school templates, user credentials, job metadata, audit events, and output papers before authorized printing.

## 2. Threats
- Unauthorized staff access or shared accounts.
- Insecure direct object references to another user's job.
- Malicious or malformed DOCX/ZIP/XML files, zip bombs, path traversal, parser exploits.
- Oversized files, CPU/memory exhaustion, repeated uploads.
- Leaking paper content in logs, traces, analytics, error reports, or third-party services.
- Session theft, CSRF, brute-force login, XSS, SQL injection.
- Temporary files left behind after failures.
- Accidental document-content changes during formatting.
- Insecure deployment, default credentials, exposed database/storage.
- Compromised dependencies or secrets committed to Git.

## 3. Required controls
### Identity and access
- No public/anonymous use.
- Unique accounts; least privilege and role-based access.
- Argon2id password hashing using a maintained library.
- Secure session cookies: HttpOnly, Secure in production, SameSite, appropriate expiry; rotate session on login and privilege changes.
- CSRF protection for cookie-authenticated mutations.
- Rate limit login and uploads; generic authentication errors.
- Enforce job ownership on every read, download, and delete endpoint.
- Admin bootstrap via one-time CLI command or environment secret; never hard-code credentials.

### File safety
- Accept `.docx` only in MVP; extension is not sufficient validation.
- Verify DOCX ZIP signature and required package entries.
- Reject macro-enabled formats, encrypted files, malformed archives, suspicious path entries, excessive ZIP entries, oversized decompressed content, and unexpected package parts according to allowlist policy.
- Run malware scanning where configured; production should fail closed if scanning is a required control but unavailable.
- Never execute document macros, external links, embedded objects, or scripts.
- Do not fetch external resources referenced by documents.
- Store files outside web root with restrictive permissions and generated names.
- Use safe `Content-Disposition` attachment filenames; never trust submitted filenames as filesystem paths.
- Run processing in a restricted worker/container with time, memory, and CPU limits where feasible.
- Do not render/preview untrusted documents in the browser in MVP.

### Application and infrastructure
- Validate all inputs; parameterized ORM queries.
- CSRF and output encoding; avoid unsafe HTML rendering.
- TLS in deployment; secure headers and restrictive CORS.
- Secrets in environment/secret manager; `.env` excluded from Git.
- Pin dependencies, scan for vulnerabilities, use lockfiles, and keep a dependency update process.
- No debug mode in production; no stack traces/secrets in client responses.
- Database and file volume not publicly exposed; backups encrypted and access-controlled.
- Audit login outcomes, upload, processing result, download, deletion, profile change, and admin actions without logging paper content.
- Dependency/security scanning and a documented incident response contact/process.

## 4. Privacy and retention
- Use authorized school material only.
- Do not send exam papers to LLM APIs, OCR services, analytics, or third-party storage unless the school explicitly authorizes it after reviewing terms and data handling.
- Default: ephemeral files deleted after the configured short retention period; choose and document the actual value with school owner. Provide a manual delete function.
- Avoid storing originals longer than necessary.
- Logs should retain metadata only and follow a documented retention schedule.
- Make retention visible to users and operators.

## 5. Security tests
- Anonymous upload/download rejected.
- User A cannot view/download/delete User B's job.
- Invalid/renamed file and malformed ZIP rejected.
- Zip bomb/oversized archive blocked.
- Path traversal filename harmless.
- Rate limit enforced.
- CSRF rejected.
- Session cookie flags verified in production configuration.
- Secrets absent from repository and logs.
- Error messages don't expose stack traces or document text.
- Cleanup removes source/output after expiry and on failure.
- Database/storage not reachable from public internet.

## 6. Release gate
Do not call the system production-ready until controls above have been implemented and tested in the actual deployment environment. A design document alone is not proof of security.
