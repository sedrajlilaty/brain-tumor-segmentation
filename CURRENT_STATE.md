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

## GIT-009P publication checkpoint (2026-12-15)

Repository identity verified on main at f124d93dab37e32d65a10a251aa5c511f2914c45 before publication. Developer approved conditional AUTH-001D2 acceptance and publication. Backend/live PostgreSQL regression: 317 passed, zero failed/errors/skipped, two warnings in 75.69 seconds. Focused security context: 10 passed; corrected HTTP provenance: 1 passed (overlap with the broad run not established). API, worker and maintenance schema checks each returned USAGE=true, CREATE=false and exit zero. Both pip checks passed; protected notebook hashes matched. ML integration is BLOCKED by WinError 4551 on torch/lib/c10_cuda.dll under Smart App Control; no ML parity claim. Actual PostgreSQL outage moves to AUTH-001D5. Next milestone: ENV-001 runtime recovery, then full ML regression and baseline parity before new ML work or deployment. Preserve both notebook modifications, three legacy scripts and the older unrelated PROGRESS.md hunks. Production route, persisted-session, database-enforced isolation and worker/publication gates remain open.

## AUTH-001D2 current work

HEAD verified at f124d93dab37e32d65a10a251aa5c511f2914c45 on main, synchronized with origin/main. Protected notebook hashes match the documented values. Human membership mutations now initialize transaction-local metadata. Exact next action: complete focused tests and restricted-role verification design; do not apply grants or mutate isolated/development databases without approval. Preserve pre-existing PROGRESS.md and notebook changes and the three untracked legacy PowerShell helpers.


## AUTH-001D2-R1 state (2026-12-14)

Expected HEAD f124d93dab37e32d65a10a251aa5c511f2914c45 on main, origin/main synchronized. Context helper and PostgreSQL integration tests are present. Offline verification passed 177 tests with 134 live DB skips; ML verification passed 7 with one service outage skip. Exact next action: configure the previously authorized guarded neurovision_test URL and passfile in a controlled session, then run focused live security tests; obtain separate authorization for any isolated AUTH-001D1 login commands. Do not begin AUTH-001D3. Preserve prior notebook and PROGRESS.md changes and the three legacy PowerShell helpers.

## AUTH-001D2-R2 state (2026-12-14)

Repository root, origin, main branch and HEAD f124d93dab37e32d65a10a251aa5c511f2914c45 verified. Preserve both modified notebooks, the pre-existing edits in AUTH_DESIGN.md, CURRENT_STATE.md, PROGRESS.md and authorization/service.py, and three untracked legacy scripts. Developer evidence: focused live context tests passed; backend/database 303 passed plus eight setup errors, then those eight passed explicitly with unique basetemp and disabled cache. Combined 311/311 across two runs. Earlier inference 7 passed and one outage test skipped. R2 added four focused tests in the existing security context files. Three R2 collection attempts failed before execution because Windows Application Control blocked SQLAlchemy extension loading. This process has no guarded database URL or passfile configuration. Exact next action: run R2 focused tests in the developer's working .venv-backend session with unique basetemp and disabled cache, configure only the authorized neurovision_test connection and existing passfile for live tests, then perform the read-only restricted-role psql checks in AUTH_DESIGN.md. Full HTTP provenance and controlled database outage/recovery remain unverified. No AUTH-001D3, staging, commit or push.

## AUTH-001D2-R3 state (2026-12-14)

Root, remote, main and HEAD f124d93dab37e32d65a10a251aa5c511f2914c45 verified. R3 corrected asynchronous test execution and invalidation/cleanup test expectations. Focused execution in this process: 2 passed, 8 skipped because guarded database configuration is absent, one dependency warning. SQLAlchemy 2.1.10 and Psycopg 3.3.10 Python implementation imported with libpq 170012; pip check passed. The installed SQLAlchemy package has no .pyd, .dll or .so files. Exact next action: run the focused live suite with the previously authorized guarded neurovision_test URL and private passfile in the developer's configured session, then perform read-only restricted-role checks. Preserve both notebooks, existing documentation/service edits and three legacy scripts. Full HTTP provenance, actual outage recovery and restricted-role checks remain open. No AUTH-001D3, staging, commit or push.



## AUTH-001D2-R4 state (2026-12-14)

Root, canonical remote, main and HEAD f124d93dab37e32d65a10a251aa5c511f2914c45 verified. Accepted developer evidence: corrected focused live suite 10 passed, zero failed/errors/skipped, one warning, 3.10 seconds; Windows pure-Python dependency recovery and consistency verified. Added an isolated HTTP provenance test and a connection-refusal fault test. Locally, 3 unit tests passed; the isolated live HTTP case skipped for absent guarded URL; backend pip check passed. Protected notebook hashes still match recorded values. Exact next action: run the new live HTTP test, three read-only isolated-login schema USAGE queries, then one consolidated backend/DB and ML regression with both pip checks and notebook hashes in the guarded developer session. If a real PostgreSQL outage is required, obtain separate approval for a coordinated interruption; no service shutdown was performed. Production domain route integration and arbitrary-SQL custom GUC forgery remain limitations. Preserve all pre-existing notebook and documentation/service edits and three untracked legacy scripts. No AUTH-001D3, staging, commit or push.

## AUTH-001D2-R4 HTTP provenance diagnostics (2026-12-14)

Developer evidence: live `test_http_session_to_transaction_and_denials` failed once, zero skips, one warning, 1.75 seconds. Failure is `AuthorizationUnavailable` at `backend/app/authorization/service.py:36`. The production `from None` suppresses the displayed chain; `__context__` may still hold the SQLAlchemy error. The underlying class, SQLSTATE and origin are not yet identified. Temporary sanitized chain reporting was added only in `backend/database_tests/test_http_security_provenance.py`; production exception handling is unchanged. This process has no guarded `NEUROVISION_TEST_DATABASE_URL` and did not open the private passfile. Exact next action: run only the instrumented HTTP provenance file in the developer `.venv-backend` session with unique `--basetemp` and `-p no:cacheprovider`, then report AUTH-001D2-R4-DIAG lines. Do not treat hypotheses as root cause. No AUTH-001D3, RLS, grants, staging, commit or push. Preserve both notebooks, existing documentation/service edits and three legacy PowerShell helpers.

## AUTH-001D2-R4 HTTP provenance fixture correction (2026-12-14)

Verified diagnostic chain: `AuthorizationUnavailable` wrapping `sqlalchemy.exc.ProgrammingError` / `psycopg.errors.UndefinedTable`, SQLSTATE `42P01`, at `AuthorizationService.resolve` line 40, translated at `service.py:36`. There is no `backend/database_tests/conftest.py`. The HTTP test previously requested only the `database` identity fixture. Successful authorization tests (`test_authorization_database.py`) also request `research_schema`, which creates an ephemeral schema, upgrades it to Alembic head, yields the schema name, and `DROP SCHEMA ... CASCADE` on teardown without permanently changing the public `neurovision_test` revision. They bind `search_path` with `sessionmaker` `after_begin`. Unqualified ORM names (`users`, `project_memberships`, `research_projects`) therefore resolved against public/default search_path, which is not migrated for this isolated HTTP case. Production query construction and exception sanitization are unchanged. The HTTP test now reuses `research_schema` plus the same `after_begin` search_path listener, provisions a synthetic owner in that schema, and asserts unauthenticated denial, spoofed-header rejection, cross-project `HiddenResource`, authorized membership, and transaction-local actor/scope. Diagnostics remain until the live test passes. Exact next action: rerun only this file in the guarded `.venv-backend` session. Do not run the full regression suite yet. No AUTH-001D3, grants, RLS, staging, commit or push.

## AUTH-001D2 final verification preparation (2026-12-15)

Repository root, origin, main and HEAD `f124d93dab37e32d65a10a251aa5c511f2914c45` verified. Developer-run corrected isolated HTTP test passed: 1 passed, 0 failed/skipped, 1 warning in 2.58 seconds. The `research_schema` fixture, transaction-local `search_path` listener and synthetic membership remain; temporary R4 diagnostic printing was removed. Source inspection confirms the fixture drops its ephemeral schema after checking pool return, the listener is removed in `finally`, the service owns commit/rollback, and production `AuthorizationUnavailable() from None` remains. Exact next action: developer runs the consolidated read-only role checks and backend, ML, dependency, notebook and diff verification listed in AUTH_DESIGN.md, then reports results. Guarded `neurovision_test` URL and private passfile are unavailable in this process. Preserve both modified notebooks, existing service/documentation edits and three legacy PowerShell helpers. AUTH-001D2 remains pending; no AUTH-001D3, grants, RLS, service interruption, staging, commit or push.
