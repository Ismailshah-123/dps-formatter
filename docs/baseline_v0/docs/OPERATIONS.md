# Operations and Deployment

## Production checklist
- [ ] Private host and private database; no public database/storage ports.
- [ ] TLS enabled and redirect HTTP to HTTPS.
- [ ] Production secrets configured outside source control.
- [ ] Admin created through one-time secure command.
- [ ] Debug mode disabled.
- [ ] Secure cookie flags enabled.
- [ ] Upload and processing limits configured.
- [ ] Malware scanning configured and tested if required by policy.
- [ ] Retention duration approved and cleanup verified.
- [ ] Logs redact all document content and credentials.
- [ ] Health/readiness checks work without revealing internals.
- [ ] Backups and restoration tested; exam files excluded unless explicitly approved.
- [ ] Dependency/security scans run.
- [ ] Sample document tested end-to-end.
- [ ] Rollback plan documented.

## Rollback
Keep the previous application image/configuration available. If formatting or preservation checks fail, disable uploads, preserve audit metadata, remove unsafe outputs, revert to the previous release, and return to the manual formatting process until revalidated.

## Incident response
If a paper is exposed or altered unexpectedly: disable uploads/downloads, restrict storage access, preserve minimal audit evidence, notify the designated school owner, assess affected jobs, delete unauthorized copies as directed, rotate credentials if needed, and document corrective actions.
