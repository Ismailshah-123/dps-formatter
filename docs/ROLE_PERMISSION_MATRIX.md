# Role and permission matrix

Purpose: the single human-readable statement of who may do what. The code source of truth is
`apps/api/app/auth/access.py`; tests are `tests/unit/test_access_matrix.py` and
`tests/integration/test_api_pg.py`. PostgreSQL row-level security confines every query to the
caller's organisation *before* these role checks run. A user with several roles gets the union.

| Action | org_owner | org_admin | centre_manager | formatter | teacher | approver | auditor |
|---|---|---|---|---|---|---|---|
| Sign in (MFA mandatory) | yes (MFA) | yes (MFA) | yes | yes | yes | yes | yes |
| Upload a paper | any centre | any centre | own centres | own centres | own centres | no | no |
| See papers | all | all | own + own centres | own | own | own + own centres | all (metadata) |
| Download formatted paper | all | all | own + own centres | own | own | own + own centres | **no** |
| Release a verified paper (when release approval is on) | all except own | all except own | no | no | no | own centres, except own | no |
| Download while release is pending/rejected | yes (to review) | yes (to review) | no | no | no | yes (own centres, to review) | no |
| Delete a paper | all | all | own + own centres | own | own | no | no |
| Dashboard counts | organisation | organisation | visible papers | visible papers | visible papers | visible papers | organisation |
| Invite / edit / disable staff | yes (all roles) | yes (not owner) | no | no | no | no | no |
| Reset another user's MFA | yes | no | no | no | no | no | no |
| Create / rename centres | yes | yes | no | no | no | no | no |
| Organisation name, retention | yes | no | no | no | no | no | no |
| Formatting profiles (draft/approve) | yes | yes | no | no | no | no | no |
| Choose an ACTIVE profile at upload (`GET /profiles/active`: name, version, header flag only) | yes | yes | yes | yes | yes | no | no |
| Audit log + integrity check | yes | yes | no | no | no | no | yes |

Guards: nobody can change their own roles or status; the last active owner cannot be removed or
disabled; centre-scoped roles must name a centre of the same organisation.
Release approval (organisation setting, owner only): a verified paper waits until someone who may
release it, and who is not the uploader, approves it. Nobody, owners included, releases their own
upload. Known gap: a formatting-profile author can still approve their own draft.
