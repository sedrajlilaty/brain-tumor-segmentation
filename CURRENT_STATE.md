# NeuroVision AI — Current State

## Identity

- Canonical repository: `D:\Computer Vision Projects\brain-tumor-segmentation`
- Remote: `https://github.com/sedrajlilaty/brain-tumor-segmentation.git`
- Branch: `main`
- Verified checkpoint parent: `bbccdcfcbed0968d1205eab6d75db575f7a18f67`
- Verified on: 2026-12-13

## Verified state

- AUTH-001D1 complete for isolated role provisioning, migration persistence and the audited privilege boundary. Developer-supplied evidence passed 13/13 on PostgreSQL 17.12 at `127.0.0.1:5432`. See [results](PROGRESS.md#auth-001d1-final-acceptance) and [role matrix](AUTH_DESIGN.md#auth-001d1-isolated-role-matrix). No production readiness claim.
- Completed milestones include the validated Baseline V1, backend and frontend foundations, PostgreSQL foundation and domain schema, authorization groundwork through `AUTH-001C`, and seven persisted Alembic revisions through `0007_authentication_foundation`.
- Isolated AUTH-001D1 database: PostgreSQL 17.12; 19 tables, 12 functions, 129 validated constraints, and 20 enabled triggers. Corrected owner-scoped global default ACLs and independent post-commit persistence were verified.
- Latest regression results: 305 backend/PostgreSQL tests passed; 7 ML integration tests passed and the opt-in coordinated outage test was skipped; both Python environments passed `pip check`.
- Protected notebook hashes were last verified as `1667c28759f2eb3081ef1d4bbbbb10953bc565bcf3c4e6de95bb14e4fb052d00` (`01_data_exploration.ipynb`) and `7f574ddd86d1a9e532a429067f54df509f6dfd7abba90f027470f035c090e0ab` (`04_model_evaluation.ipynb`).

## Historical wrapper failures

The developer reported 983 API checks with zero findings and both explicit denials despite wrapper failure. The other three wrapper authentications failed despite earlier interactive success. Root cause remains unconfirmed. The previous aggregate exit-code fix did not resolve the issue.

## Exact next action

GIT-008P-R1 approved publication with selective staging. Preserve the three older PROGRESS.md changes locally. AUTH-001D2 requires separate approval.

## Manual reproduction reference

Already completed. Do not rerun for closure. The offline test reads this block as text. From the repository root in a clean interactive PowerShell session with no PostgreSQL environment overrides, set the executable once. Run each subsequent line independently. Enter the matching password at each native prompt. Record only sanitized results.

```powershell
$psql = 'C:\Program Files\PostgreSQL\17\bin\psql.exe'
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_api_login -d neurovision_auth001d1_test -f .\backend\scripts\auth001d1_acl_audit.sql; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_worker_login -d neurovision_auth001d1_test -f .\backend\scripts\auth001d1_acl_audit.sql; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_maintenance_login -d neurovision_auth001d1_test -f .\backend\scripts\auth001d1_acl_audit.sql; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_migration_login -d neurovision_auth001d1_test -f .\backend\scripts\auth001d1_acl_audit.sql; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_migration_login -d neurovision_auth001d1_test -c 'BEGIN READ ONLY; SET LOCAL ROLE neurovision_auth_owner; SELECT session_user,current_user,current_database(); COMMIT;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_api_login -d neurovision_dev -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_api_login -d neurovision_test -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_worker_login -d neurovision_dev -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_worker_login -d neurovision_test -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_maintenance_login -d neurovision_dev -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_maintenance_login -d neurovision_test -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_migration_login -d neurovision_dev -c 'SELECT 1;'; $LASTEXITCODE
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_migration_login -d neurovision_test -c 'SELECT 1;'; $LASTEXITCODE
```

- Require four zero exits, each with exactly one RESULT for the requested login and isolated database, unexpected=0, 19 tables, 12 functions, 19 row types and 19 arrays, then ACL_ONLY_CLEAN. Require exactly 981 per login for this snapshot. The retired wrapper counted two extra probes per login (983). The SQL marker alone does not enforce this exact count. Generated table types are inventoried separately from independent type privileges.
- Require a zero exit and exactly `neurovision_auth_migration_login|neurovision_auth_owner|neurovision_auth001d1_test` for the transaction-local role switch.
- Require eight independent exit codes of 2 with an explicit PostgreSQL `FATAL: permission denied for database "neurovision_dev"` or corresponding `"neurovision_test"` matching that command. Require the matching DETAIL that the user lacks CONNECT privilege. Reject success, missing prompts, authentication or transport errors, wrong targets, missing or conflicting evidence and skipped steps. Never infer denial from exit code alone.
- No individual command certifies the milestone. Review all 13 results and obtain developer approval before AUTH-001D2.

## Relevant files

- `backend/scripts/auth001d1_acl_audit_offline_tests.ps1`
- `backend/scripts/auth001d1_acl_audit.sql`
- `backend/scripts/auth001d1_bootstrap.sql`
- `backend/migrations/versions/0007_authentication_foundation.py`
- `AUTH_DESIGN.md`, `DATABASE_DESIGN.md`, `ROADMAP.md`, `PROGRESS.md`, `DECISIONS.md`

## Protected working tree and approvals

- Preserve all pre-existing modified files, especially `notebooks/01_data_exploration.ipynb` and `notebooks/04_model_evaluation.ipynb`.
- Preserve the three excluded legacy PowerShell helpers locally.
