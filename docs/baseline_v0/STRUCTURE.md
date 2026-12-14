# Repository Structure

Suggested monorepo structure. Claude may adjust names only if the final structure remains documented and the responsibilities stay clear.

```text
exam-centre-formatter/
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── Makefile
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app creation and lifespan
│   │   ├── core/
│   │   │   ├── config.py           # Validated settings
│   │   │   ├── security.py         # Password hashing, sessions/tokens, auth helpers
│   │   │   ├── logging.py          # Redacted structured logging
│   │   │   └── errors.py           # Safe public error responses
│   │   ├── api/
│   │   │   ├── deps.py             # Auth and authorization dependencies
│   │   │   └── routes/
│   │   │       ├── auth.py
│   │   │       ├── jobs.py         # Upload, status, download, delete
│   │   │       └── health.py
│   │   ├── schemas/
│   │   │   ├── auth.py
│   │   │   └── jobs.py
│   │   ├── services/
│   │   │   ├── upload_validation.py
│   │   │   ├── docx_inspection.py
│   │   │   ├── formatting_service.py
│   │   │   ├── content_fingerprint.py
│   │   │   ├── validation_service.py
│   │   │   ├── storage_service.py
│   │   │   ├── retention_service.py
│   │   │   └── audit_service.py
│   │   ├── formatting/
│   │   │   ├── profiles.py         # Versioned, explicit school formatting rules
│   │   │   └── docx_rules.py       # Deterministic python-docx rules
│   │   └── db/
│   │       ├── models.py
│   │       ├── session.py
│   │       └── migrations/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       ├── security/
│       └── fixtures/               # Synthetic papers only
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── app/                    # Login, upload, job status, result
│   │   ├── components/
│   │   ├── lib/api.ts
│   │   └── types/
│   └── tests/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SECURITY.md
│   ├── CONTENT_PRESERVATION.md
│   ├── FORMATTING_PROFILE.md
│   ├── OPERATIONS.md
│   ├── TEST_PLAN.md
│   ├── USER_GUIDE.md
│   └── DECISIONS.md
└── scripts/
    ├── create_admin.py
    └── run_retention_cleanup.py
```

## File responsibility rule
Every non-trivial module must begin with a short module docstring/comment explaining its purpose, key inputs/outputs, security considerations, and which feature/page/endpoint depends on it. Public functions need type hints and meaningful docstrings. Keep `docs/FILE_MAP.md` updated as the repository grows.
