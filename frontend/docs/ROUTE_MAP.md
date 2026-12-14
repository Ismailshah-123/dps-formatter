| Route | Purpose | Current state | Production dependency |
|---|---|---|---|
| `/` | Dashboard | UI scaffold; no live metrics | Tenant-scoped summary API |
| `/upload` | DOCX intake | Browser-local selection only | Authenticated upload API |
| `/jobs` | History | Demo fixture rows | Paginated jobs API |
| `/profiles` | Formatting rules | Calibri 12 pt + TBD rules | Versioned profile API |
| `/settings` | Administration | Placeholder/local state | Auth, audit, retention and settings APIs |

Routes are not currently protected by authentication. Do not use with confidential papers before server-side auth and authorization are implemented.
