# AUTH-001A — Identity and Security Architecture

Status: Proposed for developer approval on 2026-12-11. Architecture review only.

## Executive summary

Use Auth0 as the managed OpenID Connect (OIDC) provider for the initial research deployment, with self-hosted Keycloak as the fallback. Run a same-origin backend for frontend (BFF) inside the FastAPI modular monolith. Bind verified external identities to internal UUIDs. PostgreSQL memberships determine project permissions, and row-level security (RLS) provides a second enforcement layer. Gate persistent research access on application authorization, live PostgreSQL verification, and browser session checks. Keep a separate, fixed synthetic demonstration for anonymous visitors. The platform is for education and research and is not clinically validated.

## Current security state

The checkout is at `4a6027c724a3416a05da2f8d4e88422dd0678c1f`, `feat(db): bind private artifacts and enforce publication integrity`. The GIT-005R entry in [PROGRESS.md](PROGRESS.md) records publication, the PostgreSQL 17.12 environment, 192 passing backend and database tests, and seven passing baseline integration tests. These are historical results. AUTH-001A inspected source and did not connect to the database or rerun those suites.

The FastAPI router registers health, readiness, model discovery and the two unauthenticated segmentation POSTs under `/api/v1`. No identity middleware or authenticated domain routes are registered. Validation bounds multipart bodies and checks the TIFF profile before decoding. Prediction limits concurrent work per process and returns transient PNGs and measurements as JSON. These controls leave aggregate resource use and anonymous uploads to deployment policy. The approved React/Vite client uses a central fetch client, same-origin by default via Vite's development proxy, and the dashboard has a frontend repository boundary. Neither is an authorization boundary.

The optional lifespan-owned SQLAlchemy engine uses pooled Psycopg connections and explicit service transactions are the documented convention. The request session dependency closes the session and carries no identity. Models and revisions through `0006_publication_integrity` define 15 domain tables. Users already have UUIDs and an active/disabled lifecycle. Memberships have checked roles and revocation timestamps. Composite foreign keys constrain project lineage and publication triggers protect historical provenance. The source defines no external identity binding, RLS policy, application worker identity, or private storage runtime.

## Provider evaluation

All external candidates can coexist with the existing PostgreSQL database. FastAPI performs identity integration and PostgreSQL remains the authority for membership. Provider cookies, browser SDK sessions and OAuth access tokens have different contracts. Confirm the exact token profile before accepting any bearer credential.

| Candidate | Protocol, React and FastAPI | Lifecycle, verification, recovery and MFA | Operations, privacy and cost |
| --- | --- | --- | --- |
| **Auth0** | Hosted OIDC/OAuth 2.0, React SDK available. Use a confidential Regular Web App for the BFF. FastAPI can verify ID tokens at the callback and separately verify JWT access tokens for a registered API audience if that interface is approved. | Managed accounts, verification, password recovery and MFA. Verify available factors and enforcement for the chosen plan. | Local app against an isolated development tenant. SaaS handles issuer patching, availability and signing infrastructure. Hosted identity data requires region and retention review. Actions, account exports and branded login introduce migration work. Free plan exists. Verify active-user limits, MFA, domains, email and log retention. |
| **Keycloak** | OIDC/OAuth and browser JavaScript adapter. Same BFF pattern with realm discovery, JWKS and explicit audience mapping if a separate API is registered. PostgreSQL supported for its separate identity database. | Managed by the operator through Admin Console/API. Supports verification and recovery via configured SMTP, OTP and WebAuthn. | Local container and self-hosted production with the same provider. Managed operation would require a third-party service. Operator owns TLS, upgrades, monitoring, email, signing keys and backups. No upstream subscription required for self-hosting. Budget compute, email and maintenance. Offers greater control of identity data and reduces SaaS dependency. |
| **Supabase Auth** | React can use the JS SDK. Supports upstream social sign-in and a distinct OAuth 2.1/OIDC server mode. Use the latter only after confirming the confidential-client flow, audience and discovery for this deployment. FastAPI can verify asymmetric tokens using JWKS. | Account administration, verification and recovery flows, TOTP and phone MFA; confirm plan and messaging requirements. | Hosted and Docker self-hosted. CLI stack is for development. Hosting Auth alongside Supabase services does not require migrating NeuroVision's domain DB. SDK, token profile and platform APIs increase coupling. Free hosted tier exists. Verify email delivery, quotas, inactivity behavior, retention and residency. Self-hosting adds operations. |
| **Clerk** | React SDK and prebuilt account UI. Frontend session JWTs use a Clerk-specific contract with authorized-party checks where applicable. OAuth/OIDC provider mode is a separate integration. Verify any API audience and confidential-client behavior for the selected mode. FastAPI can validate signed tokens against the documented JWKS and token profile. | Managed account administration, verification, recovery and MFA. Confirm available factors and enforcement. | Hosted service with development instances. No upstream self-hosted option identified for this proposal. Lower UI effort with Clerk components, higher coupling to its session and account UX. Free Hobby tier exists. Verify monthly retained-user limits, session controls, MFA, log retention and data location. |
| **Custom FastAPI authentication** | React and PostgreSQL are compatible, with full control of local development. OIDC/OAuth issuer support requires additional components and operational ownership. An app-local password session alone would provide neither protocol. | The team would own registration, hashing, verification, reset, MFA enrollment and recovery, account cleanup and abuse response. | Self-host or run on general hosting. No provider quota or dependence, but the highest ongoing security engineering and incident-response burden. Full responsibility for credentials, identity PII, email delivery, availability and backups. |

Official sources for verification at selection time:

- Auth0: [React integration](https://auth0.com/docs/quickstart/spa/react), [Regular Web Apps](https://auth0.com/docs/get-started/auth0-overview/create-applications/regular-web-apps), [access token validation](https://auth0.com/docs/secure/tokens/access-tokens/validate-access-tokens), [pricing](https://auth0.com/pricing).
- Keycloak: [administration and lifecycle](https://www.keycloak.org/docs/latest/server_admin/index.html), [browser adapter](https://www.keycloak.org/securing-apps/javascript-adapter), [database support](https://www.keycloak.org/server/db).
- Supabase: [OAuth server](https://supabase.com/docs/guides/auth/oauth-server/getting-started), [JWTs](https://supabase.com/docs/guides/auth/jwts), [MFA](https://supabase.com/docs/guides/auth/auth-mfa), [self-hosting](https://supabase.com/docs/guides/self-hosting), [pricing](https://supabase.com/pricing).
- Clerk: [React quickstart](https://clerk.com/docs/react/getting-started/quickstart), [session tokens](https://clerk.com/docs/guides/sessions/session-tokens), [OAuth](https://clerk.com/docs/guides/configure/auth-strategies/oauth/how-clerk-implements-oauth), [pricing](https://clerk.com/pricing).

Auth0 is proposed because a hosted, standard OIDC implementation fits the existing monolith and reduces issuer and account-recovery maintenance. Choose Keycloak if approved privacy terms, MFA requirements or budget rule out Auth0 and the team can operate an identity service. A provider change needs a verified relinking process, since subjects generally change across issuers. Before committing to either, verify regional availability, identity data retention and export/deletion terms, a usable email and recovery policy, current entitlements and total recurring cost. Send only minimal account information to the issuer. Keep project membership, MRI, participant and analysis data in NeuroVision's systems.

## Identity architecture and token handling

1. FastAPI starts OIDC Authorization Code with PKCE S256 against one configured issuer per environment. Use a confidential client, registered exact callback URL and single-use, short-lived, browser-bound state, nonce and verifier. Retain the requested destination as a validated local path. Exchange the code server-side over TLS. Use reviewed OIDC/JWT libraries. [OAuth Security BCP](https://www.rfc-editor.org/rfc/rfc9700)
2. Validate the ID token for callback authentication. Require signature, exact configured issuer, expected client audience, valid authorized party when required, verified nonce, nonempty subject, expiration and issued-at. Apply bounded clock skew, validate `nbf` when present, and check recent authentication or required assurance for step-up actions. Pin the asymmetric algorithm per issuer and token purpose, proposing RS256 for the initial profile subject to verification. Reject unsigned, symmetric, wrong-purpose and malformed credentials. Ordinary browser API calls use the app session. If a standalone bearer API is approved later, require its own access-token profile and API audience, token type where defined, client and scope requirements. An ID token cannot authorize that API.
3. Discover metadata from the configured issuer and fetch keys only from the trusted HTTPS JWKS endpoint. Match `kid` and key type to the configured algorithm. Bound cache lifetime, network timeouts and refresh concurrency. On an unknown key, allow one rate-limited refresh and reject if unresolved. A known cached key may be used within the approved cache lifetime during a transient outage. Fail closed after expiry. Support old/new key overlap and emergency invalidation, including session invalidation when a signer's compromise warrants it. Never follow token-supplied key URLs.
4. Map exact, case-sensitive `(issuer, subject)` to `users.id`. Provision atomically after approved enrollment and required email verification, with a unique mapping that handles concurrent callbacks. New identities have no membership by default. Accept invitations only through an expiring single-use grant bound to the intended identity or verified enrollment and explicit assignment. Email is optional profile/contact metadata. An email change has no effect on user UUID or roles.
5. Link accounts only via an explicitly authorized process requiring recent proof of both identities, or documented operator recovery if the old identity is unavailable. Audit links and reject conflicting bindings. Avoid provider-side auto-linking based on email. Disable a binding on confirmed provider deletion using an authenticated, replay-safe lifecycle signal where available plus reconciliation. Retain a minimal tombstone or approved equivalent to prevent accidental reassignment. Preserve attributed history. Local disabling independently blocks all sessions immediately at the next authorization boundary. Offboarding removes access even if a replacement owner must be assigned through a separately audited recovery workflow.
6. Issue an opaque, rotated session ID after login with a server-side hashed lookup and idle and absolute expiry. Check session and local account state on every protected request. Store provider tokens only if needed for an approved flow, encrypted server-side. If refresh is needed, use rotation and serialize refresh per session. Invalidate application sessions on logout, disabling or confirmed provider deletion and revoke retained provider refresh tokens where supported. Provider logout or JWT revocation propagation is provider-specific. A locally verified bearer JWT can remain valid until expiry absent introspection or a local deny decision. Define an explicit upstream reauthentication/reconciliation bound and emergency invalidation process before release.

## Project authorization

Authentication establishes a principal. Authorization evaluates an action against current membership and lifecycle. Ownership is the active project Owner role. Creator/requester fields preserve attribution. Resource visibility depends on project membership, lineage, archival state and artifact availability. Deny by default, scope object queries and list/count/search results by project, and reject client-supplied actor IDs or authority claims. Provider claims can establish authentication assurance only. Use 401 for missing/expired authentication, 403 for denied actions on visible resources, and consistent 404 responses for hidden or cross-project resources.

| Action in the selected project | Owner | Researcher | Viewer |
| --- | --- | --- | --- |
| Read project and active content | Yes | Yes | Yes |
| Edit project settings | Yes | No | No |
| List and administer membership, roles and invitations | Yes, subject to owner invariant | Own membership status only | Own membership status only |
| Read participants, cases, studies, series and slices | Yes | Yes | Yes |
| Create/edit participants, cases and imaging metadata | Yes | Yes | No |
| Read private MRI and output artifacts | Yes | Yes | Yes |
| Register new immutable input artifacts | Yes | Yes | No |
| Submit analysis and request cancellation | Yes | Submit and cancel own runs | No |
| Read permitted analysis runs and results | Yes | Yes | Yes |
| Read research notes | Yes | Yes | Yes |
| Create/edit notes | Own notes | Own notes | No |
| Read scoped, body-free audit events | Yes | No | No |
| Archive records or projects, or request deletion | Yes, audited and subject to lifecycle and retention | No | No |
| Execute irreversible purge or rewrite history | No | No | No |

Propose Owner-only archived history with an explicit read path. Studies, series and slices currently inherit archive visibility from their ancestors. Independent archiving would require an approved lifecycle extension. Block ordinary writes and artifact issuance when the project or applicable ancestors are archived. Apply legal/retention holds and separate purge approval and execution authority from project roles. Project creation is a separate approved provisioning operation that atomically creates the project and first Owner. Member-driven invitation cannot independently create projects.

Serialize membership and archive changes under a stable project guard lock. Count only nonrevoked memberships belonging to active users toward the last-owner invariant. Establish one lock order for membership writes, user disables and publish decisions. Acquire guards for affected users in UUID order, then project guards in UUID order. Role and lifecycle operations must use the same guard protocol. Use narrowly granted routines or dedicated lock rows so a read-only runtime path does not need broad UPDATE privileges just to take a lock. Define account-disable and IdP-deletion handling across all affected projects, with emergency access denial taking precedence and audited owner recovery if no active Owner remains. Re-read state after acquiring guards in the same transaction. Use short transactions and retry serialization/deadlock failures safely. Revoke a membership by updating its existing row and recording an audit event atomically. Mutations and access issuance that commit before revocation may already have taken effect. Reads authorized before revocation may already have returned bytes. Subsequent requests must reflect current access. Worker handling is specified below.

### AUTH-001C implemented application boundary

`backend/app/authorization` implements the matrix above as typed roles and explicit permissions. Unknown values fail closed. A verified opaque application session resolves only an internal principal UUID; every project operation then re-reads the active user, current nonrevoked membership, project role and project lifecycle from PostgreSQL. Cross-project and missing membership outcomes are hidden as 404, visible permission failures are 403, authentication failures are 401, and persistence failures are 503.

Resource policies independently enforce project lineage, Owner-only archived history, immutable archived records, author-only note writes, Researcher ownership for run cancellation, and the approved queued/running terminal transition graph. Archived projects permit the explicit Owner read path only and reject ordinary writes, new artifact registration, submission, cancellation and membership administration. Historical analysis remains immutable and retry requires a new run.

Membership role changes and revocations execute authorization, stable project advisory locking, locked membership reads, last-active-Owner validation, mutation and a body-free audit event in one transaction. Competing membership mutations for a project serialize. A transaction committed before revocation remains committed; later operations re-read authority. No decision is cached between requests. Account disable takes immediate precedence for new operations, although multi-project disable/recovery orchestration remains an administrative workflow for AUTH-001D/E review.

This is the application enforcement layer only. It adds no domain CRUD endpoints and no global administrator bypass. AUTH-001D1 established the isolated role boundary below. Operational grants, transaction-local actor context, `FORCE ROW LEVEL SECURITY`, worker policies and restricted-role policy tests remain pending for AUTH-001D2. Until those are implemented, a database owner or over-privileged SQL identity can bypass application checks.

## PostgreSQL RLS and connection pools

- Separate a non-login table owner, limited migration identity with controlled owner assumption, audited administrator/break-glass access, API runtime role and dedicated worker role. Runtime and workers have no ownership, superuser, `BYPASSRLS`, DDL, `TRUNCATE` or role-switch path to privileged roles. Keep credentials server-side. Restrict direct SQL access to controlled operations identities and isolate production from local/test roles.
- Enable and force RLS on project-scoped tables. Design explicit command and role policies with both row visibility and write checks, including old and new project lineage. Restrict column privileges or use narrow operations for lifecycle and authority changes. Scope users, identity mappings, sessions and global model catalog separately. Constraints and triggers remain authoritative for data integrity. Foreign key and unique checks can expose existence through errors, so normalize these and authorize before attempting writes. Inspect trigger permissions and behavior with real roles because internal integrity operations must continue to work under FORCE. Superusers and BYPASSRLS roles remain exceptional. [PostgreSQL 17 row security](https://www.postgresql.org/docs/17/ddl-rowsecurity.html)
- Start one explicit database transaction per business operation. Resolve verified application session/identity through a narrow entry point and establish the internal actor UUID using parameterized transaction-local configuration on the same connection before domain queries. Treat project ID as a filter, with membership checked independently. Missing, empty or invalid context fails closed. Each transaction establishes its own context. Set context in the outer transaction before savepoints. Full commit and rollback clear transaction-local state, and pool check-in retains rollback/reset as a backstop. Never use session-level settings for actors. Discard a connection whose cleanup is uncertain. Avoid lazy ORM reads after scope exits. Test pool reuse with one physical connection across different actors and failed requests. Transaction-local settings are application assertions. Anyone with arbitrary SQL under the runtime role can set them, so use bound queries and prohibit end-user SQL access. [PostgreSQL configuration functions](https://www.postgresql.org/docs/17/functions-admin.html#FUNCTIONS-ADMIN-SET)
- Bootstrap identity lookup and session access through fixed, narrowly granted operations. For membership lookup, provide the caller's own active membership through an independent policy path whose predicate never queries the policy-protected membership relation recursively. Owner roster access, creating the first Owner, and controlled role changes may need narrow database routines. Review the policy dependency graph including users, projects, memberships and trigger queries. Where a SECURITY DEFINER routine is essential, use a dedicated least-privilege owner, fixed trusted search path with temporary schema last, schema-qualified objects, typed arguments, strict actor checks and explicit EXECUTE grants after revoking PUBLIC. Avoid a blanket BYPASSRLS helper. Validate helper role policies under FORCE and test both direct recursion and cycles through other tables.
- Workers use a separate service principal and operation-specific database grants. Limit claims, reads and writes to the assigned run and its exact project/artifact identities, with lease/fence checks enforced in targeted database operations. A caller-supplied job ID or worker session setting alone confers no authority. Application services still check action permissions, lifecycle and audit requirements. RLS filters rows even when a query omits a project filter.

## Threat model

| Threat | Proposed controls and remaining exposure |
| --- | --- |
| Broken object authorization and cross-project traversal | Negative tests on nested IDs, lists, aggregates, results and artifacts. Scope every lookup through active membership and composite lineage, backed by RLS. Use uniform hidden-resource errors. |
| Broken function authorization and role escalation | Central deny-by-default action checks on every route, including alternate HTTP methods and bulk operations. Restrict role and actor writes. Audit ownership changes. |
| Forged, expired, wrong-issuer or wrong-audience tokens | Pinned signing policy, exact issuer/audience, expiry and purpose checks, state/nonce/PKCE and bounded key refresh. Fail closed during invalid or unavailable verification. |
| Token or session replay | Single-use callbacks, opaque rotated cookies, TLS, expiration, server revocation and log redaction. Stolen bearer material remains usable within its permitted lifetime unless revoked. |
| Revocation and last-owner races | Transaction guards and post-lock checks for conflicting writes. Recheck job authority at admission and publication. Concurrent read or signed link may have already disclosed bytes. |
| Pool identity leakage | Transaction-local context, fail-closed missing context and forced physical-connection reuse tests after commit, rollback and error paths. |
| CSRF, XSS and CORS | Same-origin UI and API, host-only secure cookie, anti-CSRF checks on mutations, exact Origin validation, restrictive CSP, safe text rendering and reviewed dependencies. XSS can still act using the victim's session. Disable cross-origin credentialed access by default. Explicit development origins only if necessary. |
| Unauthorized artifact access | Private storage, access mediated by current project membership, immutable object identities, no public listing or raw storage paths, short signed lifetimes where approved. |
| Sensitive logs | Redact credentials, tokens, cookies, signed URLs, uploads, note bodies and participant data, including proxy and exception logging. Use bounded structured event types and opaque correlation IDs. Restrict log access and retention. |
| Brute force and abuse | Provider protections and generic recovery responses, route and actor limits, gateway request limits and abuse monitoring. Bound callback/JWKS work and protect against shared-IP false positives. |
| Anonymous inference or decoder abuse | In-process limits are per process and prediction-specific. In public deployment, allow anonymous requests only for fixed, permitted synthetic samples or precomputed outputs. Gate arbitrary validation and prediction uploads behind authentication, quotas and transport/decoder controls. Keep the existing local routes and contracts during this design milestone. |
| Worker privilege escalation | Separate credentials, claim-specific database and storage access, no membership administration, validated queue inputs and fenced completion. Audit privileged lifecycle operations. |

## Frontend sessions

Reuse the approved Obsidian & Jade components for session loading, login entry, registration/invitation, project empty states and reauthentication. Use provider-hosted login and recovery with supported branding. Route guards wait for a server session bootstrap before showing protected screens. A user with no memberships sees enrollment or an empty state. A project chooser lists authorized projects and validates a deep-link selection through FastAPI. On membership changes, refetch access on entry and after forbidden responses, clear stale project state, and switch to a permitted context or the chooser. Handle expired sessions separately from permission denial. Clear sensitive data and abort in-flight requests on logout, session replacement or project change. Synchronize logout between tabs without broadcasting secrets. Avoid replaying mutations automatically after reauthentication.

Keep the fetch client as the API boundary and use same-origin requests. Send an opaque `Secure`, `HttpOnly`, host-only `SameSite=Lax` session cookie (prefer `__Host-` semantics). Use server-validated CSRF tokens and Origin checks for unsafe methods. Make logout a protected mutation, clear the cookie, and apply no-store to private responses and session endpoints. Establish a separate documented local HTTPS or narrowly scoped loopback test setup. Local and hosted environment cookies and issuers stay isolated.

| Approach | Trade-off |
| --- | --- |
| SPA bearer in local/session storage | Simple direct API integration and refresh UX. Browser script can read and export tokens and persistent storage extends exposure. |
| SPA bearer held in memory | Reduces persistence but permits active XSS to read or use credentials. Reload and multi-tab renewal add complexity. |
| Token in HttpOnly cookie | Hides token from script but adds CSRF handling. A self-contained token still needs server-side revocation or a short expiry. |
| Same-origin BFF with opaque session | Keeps IdP credentials server-side and supports immediate local session revocation. Requires durable session state, login transaction management, CSRF defenses and operational cleanup. Proposed. |

## Worker, artifact and restore boundaries

Authorize every artifact lookup before opening or signing storage access. Resolve the immutable registration and project lineage server-side. Keep source and derived objects private, use generated keys with verified digest and size, and deny overwrites or pin storage versions. Proxy downloads when rapid revocation is required. Where short-lived signed access is approved, scope it to one object and read operation. A previously issued URL can be replayed until expiry, so keep its lifetime bounded and exclude it from logs and caches.

At submission, validate live authority and commit a run bound to its exact TIFF and immutable model version. Scope submission idempotency to actor/project and operation and reject key reuse with a different payload. At claim, verify eligibility again and atomically establish a lease and monotonically advancing fence. Restrict reads and writes to the claim. Use a fresh, reserved staging key for a new attempt and conditional writes or verified reuse for idempotent retry. Heartbeats, failure and completion must match the current fence. A stale worker cannot publish.

Recheck the requester's active account, current membership, run and project eligibility at claim and under the same authorization guards as publication. Revocation prohibits future user access immediately at the next check and blocks unpublished work from committing once it wins the authorization race. Request cancellation and discard unpublished output through reconciliation. An authorized result committed before revocation remains project history. Preserve the 0006 contract by committing success, result and four verified available PNG links together. Keep later retention separate. Reconciliation retries staged promotions and deletes, checks exact storage versions, detects missing or orphaned bytes, and never reconstructs provenance by guessing. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md#mandatory-production-backup-and-restore-gate).

Production requires a tested backup/restore procedure for `publication_xid`. Its source-cluster transaction history does not travel in a logical dump. Test restore on a populated disposable destination with separate transaction-ID history, including available and retired artifacts, preserved links, invalid new publication, and valid later retention. A cross-cluster numeric collision can block a legitimate retention change, and restoring through active triggers can restamp markers. Prefer a verified physical restore preserving transaction history. Gate any logical restore on a reviewed controlled marker-handling procedure, validation of publication invariants and later retention on an isolated restored target, and database/object inventory reconciliation before reopening access. Never silently rewrite production markers. [Database restore gate](DATABASE_DESIGN.md#mandatory-production-backup-and-restore-gate)

## Future migrations

- AUTH-001B: Add an external identity relation with a unique exact issuer/subject pair, user FK and lifecycle state. Add session records for hashed opaque handles, server expiry/revocation and identity linkage. Decide whether short-lived login transaction state uses the same durable store. Preserve existing UUID attribution; require explicit mapping for preexisting users. Plan retention for tombstones and sessions.
- AUTH-001C: Add invitation persistence only if invitations are approved, with hashed expiring single-use secrets and replay protection. Review additive indexes for active membership and owner checks. Extend constrained, body-free audit event types and targets for membership, archive and actor lifecycle changes where needed. Specify a persisted workflow if deletion requests are enabled. Prove last-owner safety across disable, revocation and role changes.
- AUTH-001D: Introduce least-privilege role/grant provisioning and versioned policy/function migrations. Exercise forward deployment with rollback/fail-closed behavior and restricted-role access to all existing domain triggers. Existing rows without a verified owner/binding remain inaccessible pending remediation.
- A later worker/storage milestone may add job lease/fence and idempotency state. Preserve the publication compatibility and restore gate in any related migration.

## Security verification

| Layer | Acceptance coverage |
| --- | --- |
| Unit | Missing, invalid, expired, malformed and forged tokens; wrong issuer/audience/token type/algorithm; nonce and state mismatch/replay; known, rotated and unknown signing keys; cache expiry and refresh throttling; disabled account decisions and complete role/action policy cases. |
| API integration | Mocked OIDC login/logout, provisioning races, ambiguous linking and verified account lifecycle; expired and revoked sessions; 401/403/404 contracts; CSRF and CORS; cross-project nested IDs/list/counts; actor spoofing and privilege escalation; revoked memberships; private artifact access and download authorization; bounded anonymous demo and rejected uploads. |
| Live PostgreSQL | Disposable PostgreSQL with actual owner/migration, runtime and worker roles. Verify FORCE, least grants, missing/invalid identity, both write and read isolation, same physical connection reuse after commit/rollback/savepoint/error, no recursive policies, concurrent last-owner and disable/revoke operations, worker claims and fencing, revoke versus publication, and revision 0006 trigger compatibility. Exercise restore and later retention before production. |
| Browser | Login, registration/invite path, session bootstrap on deep link and refresh, expiry and recovery, logout across tabs, unauthorized and forbidden UI, project switching after revocation, guarded downloads, lack of exposed tokens and regression of the approved theme and local Workspace. |

## Decisions and implementation sequence

Approval is required for provider and plan, residency and lifecycle signal, invite-only enrollment versus registration, MFA and recovery, linking and owner recovery, session/reconciliation bounds, role and archived visibility rules, masking of resource existence, deletion/hold authority, artifact delivery and worker cancellation semantics, and anonymous demo mode. Production also requires the backup and restore gate above.

1. **AUTH-001B — Authentication foundation.** Implement provider adapter, account binding, lifecycle and session boundary with controlled fixtures and unit/integration coverage.
2. **AUTH-001C — Project authorization and RBAC.** Implement scoped service checks, transactional membership and owner invariants, and content-free audit. Keep persistent routes out of shared exposure.
3. **AUTH-001D — PostgreSQL RLS.** Add grants, guarded bootstrap and transaction identity, and verify restricted roles against a real PostgreSQL server.
4. **AUTH-001E — Security verification.** Gate the backend on negative, concurrency, pool and privilege tests. Cover worker/storage paths only when available, and retain separate release gates for future components.
5. **AUTH-001F — Frontend authentication integration.** Connect the guarded UX after backend verification. Run the browser acceptance matrix here, then review end-to-end release readiness. Security tests accompany each milestone. The final browser gate follows implementation because it needs the actual UI.

AUTH-001A ends at architecture review. AUTH-001B requires explicit approval.


## AUTH-001B authentication foundation

AUTH-001B uses the existing internal user UUID and an exact, pre-provisioned issuer and subject binding. Disabled users and revoked bindings fail account resolution. How an administrator proves ownership, creates a binding, and recovers accounts remains a later approved workflow. The development tenant should use an enrollment allowlist or disabled self-service sign-ups on the selected connection. Require email verification for email-based accounts as a provider enrollment policy before provisioning their bindings. The application requests only `openid` and makes identity decisions using issuer and subject. An email address, even when verified by the provider, grants no access on its own.

### Local installation and Auth0 configuration

Install `backend/requirements-auth.txt` for authentication runtime or `backend/requirements-dev.txt` for test tooling. The base backend can run with authentication disabled. Authlib 1.9.11 handles Authorization Code and PKCE client operations and ID token claim validation. joserfc 1.8.0 handles JOSE verification. The dependency file pins HTTPX 0.29.0, cryptography 51.0.1, cffi 2.1.1 and pycparser 3.12. Resolution on Python 3.13.15 used official PyPI. Authlib and Starlette emit HTTPX deprecation warnings. A later client upgrade should rerun the protocol and browser suites before changing the pinned transport.

1. Use a confidential Auth0 Regular Web Application. Enable Authorization Code, S256 PKCE, RS256 ID token signing and the Basic client secret authentication method (`client_secret_basic`). Use the application's client ID and keep its client secret in private server configuration. Disable unneeded grant types, including refresh grants for this integration.
2. Set `NEUROVISION_AUTH_ISSUER` to the exact HTTPS issuer advertised by the tenant, including its trailing slash where present. Set `NEUROVISION_AUTH_ORIGIN` to the exact browser origin without a trailing slash. Enter that origin plus `/api/v1/auth/callback` as the Allowed Callback URL. Use no wildcards. If an operator separately enables Auth0 logout, its Allowed Logout URLs must list the exact reviewed return URL. The current logout endpoint revokes the application session. The provider's SSO session can remain active.
3. Populate the server-only settings using [the example](backend/.env.auth.example) and the existing protected PostgreSQL configuration. Enable auth with `NEUROVISION_AUTH_ENABLED=1`. Serve frontend and API on the same origin. TLS is required unless explicitly testing via a loopback listener with `NEUROVISION_ENV=development` and `NEUROVISION_AUTH_ALLOW_LOCAL_HTTP=1`. The development exception also checks the request host and loopback client address.
4. Auth0 Free is approved for development. Production authentication is blocked in the application until an approved provider and plan can enforce the project MFA policy. Keycloak remains a possible fallback and needs its own live compatibility review. No tenant or subscription was created. Verify the actual tenant's enrollment, email and recovery policy, callback configuration, key rotation and MFA entitlement before deployment. See [Auth0 pricing](https://auth0.com/pricing) and [Auth0 confidential PKCE guidance](https://support.auth0.com/center/s/article/combining-pkce-and-a-client-secret-for-auth0-applications).

### API and protocol

| Request | Contract |
| --- | --- |
| `GET /api/v1/auth/login` | Returns 303 to the configured issuer. Accepts no query parameters. Creates a five-minute authorization transaction and sets a browser-binding cookie. |
| `GET /api/v1/auth/callback` | Atomically consumes the matching state and browser binding before exchange. Returns a fresh session cookie and a 303 to the fixed application root on success. Returns 400 for rejected authorization, 403 for unbound or ineligible identities and 503 for temporary provider or database errors. |
| `GET /api/v1/auth/session` | Returns the internal user UUID, absolute expiry and session-bound CSRF token for a valid session. Returns 401 for unauthenticated, expired or revoked sessions, 403 for disabled accounts and 503 for unavailable authentication. |
| `POST /api/v1/auth/logout` | Requires the exact `Origin` and `X-CSRF-Token` obtained from the session endpoint. Revokes the presented server session transactionally and clears its cookie. CSRF rejection returns 403. Failed persistence returns 503 so the caller can retry. |

Authorization starts with separate 256-bit random state, nonce, verifier and browser-binding values. Each state selects its own five-minute browser cookie. The database holds digests for state and browser binding and keeps the nonce and verifier server-side until atomic consumption or expiry cleanup. A callback clears its own cookie once consumption succeeds, including after a provider failure. Provider failure requires a new login. Discovery starts from the configured issuer and accepts HTTPS endpoints at that issuer's authority. Redirect following is disabled. Discovery, JWKS and token responses are streamed with a 64 KiB limit and require identity content encoding. The provider client enforces a four-second HTTP phase timeout, with eight-second authorization and twelve-second exchange wall-clock limits. Discovery and JWKS are cached per process for five minutes. An unknown key or bad signature can trigger one serialized refresh, with a 15-second cooldown after a forced refresh. Token headers cannot choose key URLs. The adapter verifies the RS256 signature, ID-token purpose, exact issuer, sole configured audience, any supplied authorized party, nonce, required expiration and issuance timestamps, optional temporal claims and any supplied access-token hash. It permits up to 30 seconds of skew and bounds acceptable issuance age. Only the verified issuer and subject are passed to application identity resolution. Provider tokens are discarded.

Sessions use fresh 256-bit random cookies and store SHA-256 digests. Defaults are 30 minutes idle and 12 hours absolute. Configuration may shorten each limit within the validated ranges. Activity is sampled at 30-second intervals, so an idle session can expire up to 30 seconds before a policy based on every request. An active check observes the user, binding and session in one PostgreSQL statement. Revocation committed before that statement is visible to the check. A guarded touch cannot reverse revocation or resurrect expiration. Requests already resolved are outside the future transactional authorization boundary. HTTPS cookies use the `__Host-` prefix and Secure, HttpOnly, SameSite=Lax, Path=/, host-only scope and bounded Max-Age. There is no separate remember-me policy. Auth responses use no-store and no-referrer. The ASGI middleware removes the callback query from the server scope used for access logging. Reverse proxies and tracing must also suppress callback query strings, sensitive headers and bodies. Cookies and provider tokens belong outside application log capture.

### Gates after isolated verification

Live Auth0 tenant validation is pending. Production review must approve the issuer, MFA factor enforcement, enrollment and recovery, account lifecycle synchronization, credential storage, HTTPS edge and log redaction, request rate limits and session retention. Re-enabling a disabled account should revoke its old sessions through a reviewed lifecycle operation. Login and successful session issuance prune up to 64 unlocked expired rows from their respective tables. Abandoned authorization transactions can retain the expired verifier until pruning. Idle or revoked sessions become eligible for pruning at absolute expiry. A quiet deployment needs a scheduled retention operation. Rate limits should also bound pending browser cookies and concurrent exchanges. AUTH-001C adds transactional resource authorization and membership rules, AUTH-001D adds restricted database roles and RLS, AUTH-001E verifies the authorization boundary on PostgreSQL, and AUTH-001F integrates React and verifies it in a real browser. Research data exposure waits for AUTH-001C, AUTH-001D and AUTH-001E. Public inference needs the approved synthetic or precomputed demo policy. The [mandatory publication backup and restore gate](DATABASE_DESIGN.md#mandatory-production-backup-and-restore-gate) applies to production.


### Verification on 2026-12-11

The backend preflight passed all 192 tests after verifying the two loopback PostgreSQL logins and the live development revision. After implementation, all 221 backend and PostgreSQL tests passed. Coverage used a controlled issuer with synthetic signing keys and disposable schemas on `neurovision_test`. The suite exercised PKCE, replay and nonce checks, signature and claim failures, signing-key rotation and outages, identity resolution, browser cookies, CSRF, session expiration, revocation concurrency and rollback. It verified the upgrade from 0006, fresh migration chain, metadata consistency and publication invariants, including retention after migration. Baseline ML verification passed seven tests. The coordinated PostgreSQL outage exercise was skipped. Both Python environments passed dependency checks. Live Auth0 verification remains pending.

A forward-only transaction upgraded `neurovision_dev` to `0007_authentication_foundation` after isolated verification. Alembic reported no pending operations. A separate connection confirmed 0007, the original four publication trigger definitions and enablement states, and empty authentication tables.

### Private Auth0 Free development verification

1. In your private development tenant create a **Regular Web Application**. Select OIDC-conformant operation, RS256 signing, Authorization Code and HTTP Basic client authentication (`client_secret_basic`). Use S256 PKCE and scope `openid`. Leave refresh and unrelated grants disabled. Use a single private database connection for the test application, disable self-service signup, and use only approved test accounts. Confirm email verification in Auth0 before provisioning an email-based test identity. If the tenant needs enforcement at login, configure a development Post Login Action to deny unverified email accounts. Keep Auth0 browser origins and CORS allowlists empty for this server-side integration. [Auth0 Regular Web Applications](https://developer.auth0.com/resources/labs/tools/auth0-cli-basics) · [Auth0 confidential PKCE](https://support.auth0.com/center/s/article/combining-pkce-and-a-client-secret-for-auth0-applications)
2. Register exactly `http://127.0.0.1:8000/api/v1/auth/callback` for the loopback example below. Use the same hostname throughout. The local logout API has no Auth0 return URL requirement. Leave Allowed Logout URLs empty for the application flow. If separately checking provider logout, allowlist exactly `http://127.0.0.1:8000/` as its return URL. For a local HTTPS same-origin setup, substitute the exact HTTPS origin in the Auth0 allowlists and backend configuration, and set `NEUROVISION_AUTH_ALLOW_LOCAL_HTTP=0`. [Auth0 logout allowlist](https://support.auth0.com/center/s/article/Error-invalid-request-The-post-logout-redirect-uri-querystring-parameter-XXX-is-not-defined-as-a-valid-URL-in-Allowed-Logout-URLs)
3. Use a private PowerShell session started in the repository. An existing backend virtual environment can reuse its installed requirements. Keep the client secret in a local secret manager or inject it into this process using a masked prompt. Avoid saved terminal transcripts and avoid putting it in the command line, repository, React, or diagnostic output.

   ```powershell
   .venv-backend/Scripts/python -m pip install -r backend/requirements.txt -r backend/requirements-auth.txt
   $env:NEUROVISION_ENV = 'development'
   $env:NEUROVISION_AUTH_ENABLED = '1'
   $env:NEUROVISION_AUTH_ALLOW_LOCAL_HTTP = '1'
   $env:NEUROVISION_AUTH_ORIGIN = 'http://127.0.0.1:8000'
   $env:NEUROVISION_AUTH_ISSUER = Read-Host 'Exact tenant HTTPS issuer, including trailing slash'
   $env:NEUROVISION_AUTH_CLIENT_ID = Read-Host 'Auth0 application client ID'
   $env:NEUROVISION_AUTH_CLIENT_SECRET = [System.Net.NetworkCredential]::new(
       '', (Read-Host 'Auth0 application client secret' -AsSecureString)
   ).Password
   $env:PGPASSFILE = (Resolve-Path 'backend/.env.database.pgpass').Path
   $env:NEUROVISION_DATABASE_URL = 'postgresql+psycopg://neurovision_dev@127.0.0.1:5432/neurovision_dev'
   .venv-backend/Scripts/python -B -m alembic -c backend/alembic.ini current
   .venv-backend/Scripts/python -B -m alembic -c backend/alembic.ini check
   ```

4. Confirm revision `0007_authentication_foundation` and use the exact issuer and test user's Auth0 **User ID** (the OIDC `sub`, commonly `auth0|…`). As the development database owner, use bound parameters for the following one-time provisioning statement. Bind `:issuer` and `:subject` using your SQL client's parameter mechanism. For a previously approved user, insert only the binding with that user's existing UUID. Review the binding before committing. A unique-pair conflict rejects the insert. An approved Auth0 user without this local binding should receive 403.

   ```sql
   WITH new_user AS (
       INSERT INTO users (id) VALUES (gen_random_uuid()) RETURNING id
   )
   INSERT INTO external_identities (id, user_id, issuer, subject)
   SELECT gen_random_uuid(), id, :issuer, :subject FROM new_user;
   ```

5. Start the backend with `.venv-backend/Scripts/python -B -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log`. Navigate to `http://127.0.0.1:8000/api/v1/auth/login` in a private browser profile. Confirm the outgoing request uses `response_type=code`, `scope=openid` and `code_challenge_method=S256`. Complete Universal Login. The callback should issue a session cookie and redirect to `/`. A backend-only instance may return 404 at that final URL. Inspect `GET /api/v1/auth/session` on the same origin for 200, the expected local UUID, expiry and `Cache-Control: no-store`. Keep cookies, callback URLs and response values out of screenshots and shared traces.
6. In that private profile, confirm that revisiting the already completed callback returns 400 and preserves the existing session. A second approved test identity with no binding should receive 403. Verify that a logout POST without the CSRF header returns 403 and preserves the session. From the same-origin browser console, use the following check. The browser supplies the Origin header for the POST. On success, expect 200 then 401.

   ```javascript
   const session = await fetch('/api/v1/auth/session', { cache: 'no-store' }).then(r => r.json());
   const logout = await fetch('/api/v1/auth/logout', {
     method: 'POST',
     headers: { 'X-CSRF-Token': session.csrf_token },
   });
   console.log(logout.status, (await fetch('/api/v1/auth/session', { cache: 'no-store' })).status);
   ```

7. Local logout revokes the presented application session only. The Auth0 SSO session, an upstream federated login, other devices and any in-flight login can remain active. A new login can therefore succeed without another credential prompt while Auth0 SSO remains active. Auth0-side logout and provider-side account changes currently have no back-channel effect on issued local sessions. Local disablement or binding revocation makes subsequent session checks fail. Close the private browser and stop the backend after verification. Remove the process secret with `Remove-Item Env:NEUROVISION_AUTH_CLIENT_SECRET`.

For 400, check the exact callback URI, issuer, local clock, transaction age and browser profile, then restart login. For 403, check exact subject and issuer, account state, or the origin and session CSRF pair for logout. For 503, check the database revision, libpq passfile access, provider connectivity and client authentication method. Record response status, operation and time only. Avoid copying authorization URLs, HARs, credentials or provider response bodies. The automated controlled-issuer tests verify protocol and persistence behavior in isolation. Record live tenant results separately.

### AUTH-001BV live development verification record

The private Auth0 development application and an email-verified database test account were supplied by the developer. Public OIDC discovery confirmed the exact issuer and advertised Basic client authentication. Both loopback PostgreSQL logins were verified. The development database is at `0007_authentication_foundation`, and Alembic reported no pending schema operations. The development owner provisioned the exact issuer and subject with bound parameters in one transaction. The internal user and binding were active with zero project memberships. A read-only session query established a zero-row baseline for the approved identity.

The initial browser evidence established Universal Login and an authenticated session but did not capture the replay status or database snapshots. A disclosed session-bound CSRF value was treated as an incident. After that browser returned 401, a developer-approved guarded administrative operation persisted revocation of the exact expired row and required an exact one-row match with no newer session.

For the controlled run, confirm logout of the session associated with the disclosed CSRF token before starting a fresh login. Take a read-only PostgreSQL baseline after logout. In a private browser profile, enable Preserve log in DevTools Network before navigating to the login route. Complete consent and record the original callback status (expected 303), then take a database snapshot before replaying. Reopen the exact completed callback URL privately in the same profile. Record replay status (expected 400) and check the loopback session endpoint (expected 200 for the same internal user). Take another database snapshot before logout. Compare the total session count and issuance timestamps across the two snapshots. Run the existing logout check (expected 200 and then 401) and take a final snapshot to confirm a revocation timestamp on the session issued during the run. Keep the snapshots scoped to aggregate counts and issuance and revocation timestamps for the approved identity. Avoid overlapping logins, HAR exports and screenshots of request details.

A controlled private-browser run on 2026-12-12 recorded an original callback 303, session 200, exact callback replay 400, preserved session 200, CSRF-protected logout 200 and subsequent session 401. Read-only PostgreSQL snapshots before and after replay showed one unchanged session issuance and no additional session. The final snapshot confirmed persisted revocation and no usable session. Evidence is redacted in [PROGRESS.md](PROGRESS.md#2026-12-12-auth-001bv-controlled-live-callback-verification).

A live unbound-user check requires a second approved Auth0 test account. The controlled-issuer suite covers the unbound-user rejection. AUTH-001BV is technically verified for the development tenant. AUTH-001C still requires explicit developer review and approval. Production MFA and the existing production gates remain mandatory.

### Future database access boundary

Use a migration owner, a restricted authentication runtime principal, and a separately controlled identity provisioning operation. Runtime needs to insert and consume authorization transactions and delete expired rows, read the identity and account fields needed for eligibility checks, and insert, resolve, touch, revoke and prune sessions. PostgreSQL also requires SELECT access to columns used in predicates, RETURNING and row locking. Restrict session UPDATE to activity and revocation where feasible, and prefer restricted operations for pruning and locking if direct grants would confer excessive access. Keep identity linking and account lifecycle writes outside the web runtime. Protect nonce and verifier reads, and include sensitive auth tables in backup access controls. Verify grants and pooled connections against the final implementation before deployment.

## AUTH-001D1 isolated role matrix

Accepted 2026-12-13 for `neurovision_auth001d1_test` only. All names below share the prefix `neurovision_auth_`. Each login inherits its matching NOLOGIN group. All five membership edges have ADMIN false.

| Login | Group | Database | public schema | SET via membership | dev / test CONNECT |
|---|---|---|---|---|---|
| api_login | api | CONNECT | USAGE | none | denied / denied |
| worker_login | worker | CONNECT | USAGE | none | denied / denied |
| maintenance_login | maintenance | CONNECT | USAGE | none | denied / denied |
| migration_login | migration | CONNECT | none before switch | migration or owner | denied / denied |

Schema USAGE is shown as provisioned. The standalone audit allows it for the three runtime groups without asserting its presence.

The fifth NOLOGIN role, `owner`, owns the isolated database and application objects. The migration group may SET owner without inheriting owner privileges. The separate transaction-local switch verified this elevated path. Keep migration credentials out of runtime processes.

Before any switch, all four lack administrative attributes, database CREATE/TEMPORARY, schema CREATE and audited public object privileges (table including MAINTAIN, column, sequence, function EXECUTE and independent type USAGE). Generated row and array types are inventory, with table access governed by relation ACLs. PUBLIC lost database and public schema privileges here. Owner global defaults in this database reserve function EXECUTE and type USAGE to the owner.

[Independent commands](CURRENT_STATE.md#manual-reproduction-reference) use native psql -X -W with ON_ERROR_STOP. The SQL guards identity, evaluates read-only catalog queries and emits a compact RESULT after COMMIT with failure details on findings. No password conversion, environment injection or aggregate dispatcher participates. Check the requested identity, inventory, totals, marker and exit together. Independently validate the owner tuple and every target-specific denial. Missing or conflicting evidence blocks acceptance.

### AUTH-001D2 prerequisites

Obtain explicit approval and define the operation-by-role grant matrix, trusted actor binding, fail-closed transaction context and pool cleanup. Plan versioned FORCE RLS policies including worker scope, unbound rows, ownership bypass, trigger/function access and rollback. Test allowed operations and denied cross-project, revoked, missing and stale identities with real restricted connections before exposing data. The runtime username denylist cannot establish effective privileges. D1 establishes neither policy enforcement nor production readiness.

Restricted-role integration must positively verify effective public schema USAGE under each API, worker and maintenance login.

## AUTH-001D2 transaction-local context (conditionally accepted)

Developer approved conditional acceptance and publication on 2026-12-15. The backend/live PostgreSQL regression passed 317 tests with zero failures, errors or skips and two warnings in 75.69 seconds. Focused context tests passed 10; corrected HTTP provenance passed 1, with overlap not established. API, worker and maintenance each showed public schema USAGE=true and CREATE=false with zero exit. Both Python environments passed pip check and protected notebook hashes matched. ML integration is BLOCKED by ENV-001, so inference regression has not been ruled out. Actual PostgreSQL service outage and security recovery move to AUTH-001D5. Production protected-route integration and persisted-session end-to-end authorization are still required. AUTH-001D3 must establish database-enforced project isolation; AUTH-001D4 must establish worker authority and publication integrity. Custom transaction-local GUCs can be forged by arbitrary SQL under the shared runtime role and are not database-enforced identity. This acceptance does not establish production security readiness.

### R3 Windows setup and security verification

In a fresh PowerShell process, use the existing pinned backend environment and private passfile. Do not put a password in the URL or repository. The guarded fixture accepts only `neurovision_test` as both database and user on loopback; it also checks `current_database()`, `current_user` and `session_user` before a live test. Set these values only in that process:

```powershell
$env:PATH = 'C:\Program Files\PostgreSQL\17\bin;' + $env:PATH
$env:PSYCOPG_IMPL = 'python'
$env:PGPASSFILE = '<existing private passfile path>'
$env:NEUROVISION_TEST_DATABASE_URL = 'postgresql+psycopg://neurovision_test@127.0.0.1:5432/neurovision_test'
.\.venv-backend\Scripts\python.exe -B -m pytest -q -rs -p no:cacheprovider --basetemp="outputs/pytest-auth-r3-$([guid]::NewGuid().ToString('N'))" backend/tests/test_security_context.py backend/database_tests/test_security_context_postgres.py
```

If the pinned SQLAlchemy 2.1.10 wheel must be reproduced, build only from the official source distribution with the pure Python build flag in a separate wheel directory; verify the resulting archive before installation. No dependency change is needed for the current environment:

```powershell
$env:DISABLE_SQLALCHEMY_CEXT = '1'
.\.venv-backend\Scripts\python.exe -m pip wheel --no-deps --no-binary=SQLAlchemy --no-build-isolation --wheel-dir .\outputs\sqlalchemy-pure SQLAlchemy==2.1.10
.\.venv-backend\Scripts\python.exe -c "import pathlib,zipfile; p=next(pathlib.Path('outputs/sqlalchemy-pure').glob('sqlalchemy-2.1.10-*.whl')); z=zipfile.ZipFile(p); native=[n for n in z.namelist() if n.lower().endswith(('.pyd','.dll','.so'))]; print(p.name, native); assert not native"
```

R3's unit test runs the async principal dependency through AnyIO's asyncio backend and checks spoofed headers against a mocked verified session. The invalidation test now expects `PendingRollbackError` while the invalidated transaction is active, explicitly exits that transaction, and only then reconnects. PostgreSQL may return NULL or empty string independently for each transaction-local custom GUC after rollback; each actor ID and scope must be absent independently. Current production context sets only actor ID and scope; it has no project GUC. A real PostgreSQL outage, full HTTP provenance and restricted-role effectiveness remain separate acceptance work.

### R2 acceptance boundary (2026-12-14)

Developer-provided live evidence: focused context tests passed; the backend/database
regression reported 303 passed and eight Windows pytest temporary-directory setup
errors. The eight were rerun with unique `--basetemp` and `-p no:cacheprovider`:
8 passed, one warning. Thus 311 tests passed across two executions, not one
clean run. Previous inference regression was 7 passed and one coordinated outage
test skipped. The R2 tests added here have not passed: this execution host's
Application Control blocks SQLAlchemy compiled extensions during collection,
including an escalated attempt. The process has neither the guarded test URL nor
passfile configuration. No acceptance claim follows from unexecuted tests.

The actual membership service is synchronous and owns its SQLAlchemy transaction.
If an async HTTP caller stops waiting on threadpool work, the SQL operation can
continue. The worker must exit its transaction and release or invalidate the
connection before pool return; cancelling the caller alone is not SQL cancellation.
R2 adds a thread execution test for this distinction and an invalidation/reconnect
test. A real network outage, including recovery, remains unverified without a
controlled database interruption; no service shutdown is authorized here.

`authenticated_principal` resolves the opaque cookie through the server-side
AuthStore, which checks session, account and external identity binding state.
The new spoofing test checks that identity headers cannot replace its resolved
user ID. That mocked boundary test is not a full HTTP or live-store provenance
proof. No domain HTTP route currently consumes the principal for membership
mutations, so end-to-end request-to-transaction provenance remains open. A
`Principal` instance and PostgreSQL custom GUC are not proof of identity.
Worker and maintenance have no context constructors or execution entry points;
their intended scopes must be derived from independently authenticated job or
operator authority before use. They receive no human context and no domain
grants in D2. This is an explicit deny boundary, not a verified worker workflow.

Restricted-role verification remains developer-operated against the isolated
AUTH-001D1 database. Run the exact native commands below, record the named
database and `current_user`, `t` for public schema USAGE, and zero exit for
each login. No password values or command output containing credentials should
be recorded. These read-only checks establish schema access only; a future
operation-by-role matrix and actual RLS tests require separate review.

### R1 verification status

The helper acquires the SQLAlchemy Session connection after an explicit
`Session.begin()` and checks the connection transaction. The membership service
then performs authorization reads and writes on that same Session. Session
metadata prevents a second helper initialization in that SQLAlchemy transaction;
the database GUC preflight rejects nonempty conflicting settings. The owning
service context manager commits on success and rolls back on exceptions. The
helper does not itself own the transaction and does not authenticate its
`Principal` argument. Only trusted server-side authentication resolution may
construct the principal used for a protected request. No domain endpoint uses
this context yet. Auth session storage, standalone authorization reads, and
inference remain outside this context. Worker and maintenance scopes have no
implemented entry points or operational privileges.

The live tests in `backend/database_tests/test_security_context_postgres.py`
require the guarded `neurovision_test` DSN and actual server authentication.
They assert backend PID reuse, absence of prior GUC values after commit,
rollback, and exception, overlapping actor isolation, and savepoint rejection.
They were skipped in R1 because this session had no test DSN or passfile.
Cancellation, connection invalidation, database outage, and end-to-end
client spoofing still require controlled verification. AUTH-001D2 is not
accepted.

Restricted-role read-only check, to run separately under each isolated login
after credentials and authorization are available:

```powershell
$psql = 'C:\Program Files\PostgreSQL\17\bin\psql.exe'
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_api_login -d neurovision_auth001d1_test -c "SELECT current_database(), current_user, has_schema_privilege(current_user, 'public', 'USAGE');"
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_worker_login -d neurovision_auth001d1_test -c "SELECT current_database(), current_user, has_schema_privilege(current_user, 'public', 'USAGE');"
& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_maintenance_login -d neurovision_auth001d1_test -c "SELECT current_database(), current_user, has_schema_privilege(current_user, 'public', 'USAGE');"
```

Each command must report its named database and login with `t` for USAGE and
exit zero. These are proposed commands, not executed results. No extra grants
are needed for `set_config`; migration retains its existing controlled DDL
role, API retains narrow authentication and authorization access, and worker
and maintenance receive no domain object access in this milestone.

Human membership mutations set parameterized transaction-local actor and scope
settings on the transaction's connection. The caller owns commit and rollback.
The helper cannot prove a Principal's provenance. Arbitrary SQL under the
shared runtime role can forge custom GUCs; these values are application
metadata, not database-enforced identity. No RLS or domain grants were added.

### AUTH-001D2-R4 acceptance boundary

Developer-provided corrected focused live suite: 10 passed, zero failed/errors/skipped,
one warning, 3.10 seconds. This evidence is accepted without rerunning that unchanged
suite. Developer also verified SQLAlchemy 2.1.10 pure Python, Psycopg 3.3.10 Python
implementation, libpq 17.12 and dependency consistency; Smart App Control was not
changed.

The isolated HTTP test application in `test_http_security_provenance.py` uses the real
`authenticated_principal` dependency and `AuthorizationService.transaction` and
`resolve` paths. It substitutes only a controlled session resolution result because
there is no production domain route consuming this dependency. It checks absent and
spoofed identity, rejected invalid/expired/revoked/disabled results, transaction-local
actor metadata and rejection of an unknown project. The developer-run corrected live
test passed (1 passed, 0 failed/skipped, 1 warning, 2.58 seconds). It does not prove live AuthStore
session persistence or production route wiring. The existing AuthStore tests cover
session state separately. The production integration limitation remains open.

The unit fault injection verifies a connection refusal is translated to
`AuthorizationUnavailable`, the protected body is not entered and no automatic retry
occurs. The earlier live invalidation test verifies rollback is required before a new
connection and context. Neither is an actual PostgreSQL service outage. Fresh
transaction recovery after a real outage, and non-replay of a write across such an
outage, remain unverified. No service shutdown is authorized for this milestone.

Developer-run restricted-role checklist, using the native read-only commands in this
document: run the three public schema USAGE and CREATE queries separately as API, worker and
maintenance login. For each, require exit zero, the exact isolated database and login,
and `t|f` for USAGE|CREATE. Reuse AUTH-001D1's accepted 13-command evidence for negative object/column,
administrative, protected-database and migration switch boundaries; do not repeat
the 3,924-check ACL audit. No grant or role modification is required.

Final consolidated regression, once the guarded URL and private passfile are configured
in the documented Windows environment: run `backend/tests backend/database_tests` once
with `.venv-backend`, `-p no:cacheprovider` and a unique `--basetemp`; run
`backend/integration_tests` once with `.venv` and the documented backend package path;
run `pip check` in both environments; and verify SHA-256 of both protected notebooks
against CURRENT_STATE.md. Report pass, fail, error and skip counts separately. The
coordinated outage test is opt-in and must be reported as skipped unless executed.
AUTH-001D2 final acceptance remains pending these checks and developer review. This
does not establish production security readiness or authorize AUTH-001D3.

Privilege matrix for this mechanism: migration retains DDL ownership through its controlled role switch; API needs CONNECT, public schema USAGE, and existing narrowly scoped auth and membership privileges; worker and maintenance need CONNECT and public schema USAGE only at this stage. set_config requires no new object grants. Future FORCE RLS needs separately reviewed table grants and policies. No SECURITY DEFINER function is proposed.

Restricted-role tests must positively query has_schema_privilege(current_user, 'public', 'USAGE') for API, worker, and maintenance logins. Live database tests and any grant changes require separate approval. Worker and maintenance context derivation, cancellation and connection invalidation tests, and future RLS policy design remain open for AUTH-001D3 prerequisites.
