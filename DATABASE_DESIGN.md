# Research persistence architecture

NeuroVision is an educational research prototype. DB-001 provides the optional PostgreSQL foundation. DB-002A implements the four core tables in revision `0002_research_domain`, following `0001_foundation`. DB-002B adds the imaging hierarchy in `0003_imaging_domain`. DB-002C adds the immutable model catalog and historical analysis domain in revision `0004_analysis_domain`. Persistence development and testing use synthetic records only. Participant API exposure and any use of authorized research records require separate review.

## Implemented DB-002A relationships

```mermaid
erDiagram
    USERS ||--o{ PROJECT_MEMBERSHIPS : holds
    RESEARCH_PROJECTS ||--o{ PROJECT_MEMBERSHIPS : grants
    RESEARCH_PROJECTS ||--o{ RESEARCH_PARTICIPANTS : owns
```

All four tables use application-generated UUIDv4 primary keys stored as PostgreSQL `uuid`. Required `created_at` and `updated_at` columns are `timestamptz` with transaction-time defaults. Local PostgreSQL sessions use UTC. SQLAlchemy maintains `updated_at` on updates. Future direct SQL writers must set it in the same transaction and treat `created_at` as write-once. There are no timestamp triggers.

| Table | Required domain fields | Nullable lifecycle fields and constraints |
| --- | --- | --- |
| `users` | `state` defaults to `active`, with `disabled` as the other allowed value. | `deactivated_at` is required exactly when disabled. This is an internal identity with no credential fields. A future mapping will bind an external issuer and subject to the local UUID. |
| `research_projects` | Unique, nonempty `code` without surrounding spaces, nonblank display `label`, and `state` defaulting to `active`. | `archived_at` is required exactly when state is `archived`. |
| `project_memberships` | Restrictive `project_id` and `user_id` foreign keys, one row per pair, and an `owner`, `researcher`, or `viewer` role. | A null `revoked_at` denotes active membership. Grant creates the row, revocation sets the timestamp, and reactivation clears it on the same row. Role changes update the row. Historical changes will need audit events. |
| `research_participants` | Restrictive `project_id` foreign key, nonempty `pseudonym` without surrounding spaces, unique per project, and `provenance` constrained to `synthetic`. SQLAlchemy supplies a random pseudonym by default. `state` defaults to `active`. | `archived_at` is required for `archived` and `deletion_pending`. Only `deletion_pending` requires `deletion_pending_at`, at or after archival. Archive retains the row and reserves the pseudonym. |

Unique constraints provide indexes for project code, project memberships by `(project_id, user_id)`, and participant lookup by `(project_id, pseudonym)`. The latter two cover their project foreign keys. The additional `(user_id, project_id)` index covers user-side lookups and the user foreign key. Constraints and indexes are named. Project codes and pseudonyms use case-sensitive equality. Parent deletes are restricted while dependent rows exist. Lifecycle checks validate row shape. They do not enforce transition order across writes, hide archived records, or prevent a privileged deletion or reassignment.

## Implemented DB-002B imaging hierarchy

Revision `0003_imaging_domain` adds four metadata tables and the participant target key `UNIQUE (project_id, id)`. Each imaging table has a UUIDv4 primary key, required `project_id`, and the same UTC `created_at` and `updated_at` conventions as the core tables. The ERD below includes this hierarchy.

| Table (ORM model) | Required fields and constraints | Optional fields |
| --- | --- | --- |
| `cases` (`ImagingCase`) | `participant_id` and `project_id` reference the participant pair. `created_by_user_id` references an internal user for attribution. `code` is nonempty, trimmed and case-sensitive, unique per project. `state` defaults to `open` and also permits `archived`. | `archived_at` is required exactly when archived. |
| `mri_studies` (`MRIStudy`) | `case_id` references the case in the same project. `ordinal` orders studies within the case. `modality` defaults to and is constrained to `MRI`. | Acquisition date, relative acquisition day, scanner, field strength and protocol are deferred pending policy and verified source data. `created_at` records database creation. |
| `mri_series` (`MRISeries`) | `study_id` references the study in the same project. `ordinal` orders series within the study. `input_profile` is a nonempty trimmed representation identifier, with `unknown` available for an unidentified representation. | Modality comes from the study. The LGG composite TIFF is represented by one series profile with its existing channel-order contract. Individual channels have no separate series records. |
| `mri_slices` (`MRISlice`) | `series_id` references the series in the same project. `ordinal` is the stable ordering position within a series. The representation profile comes from the series. | `width` and `height` are in pixels and `channel_count` is a count. Each is independently nullable for unknown and must be positive when known. Baseline shape and channel constraints stay in model validation. |

Study, series and slice ordinals are nonnegative, unique within their parent and may have gaps. They represent logical order independent of acquisition time or physical position. Use explicit `ORDER BY ordinal` for ordered reads.

Every hierarchy FK uses `(project_id, parent_id)` and references a named unique `(project_id, id)` on participants, cases, studies or series. The participant retains its restrictive project FK, so each descendant reaches exactly one existing project. Composite FKs enforce relationship integrity. Access requires a separate authorization boundary. All FKs use `ON DELETE RESTRICT`. The case creator may be a user outside the project at the schema level. A future service must verify the creator's membership when accepting a write.

The unique `(project_id, code)` index supports project-to-case lookup. The `(project_id, participant_id)` index supports participant-to-case lookup and its FK. Each unique `(project_id, parent_id, ordinal)` index supports the corresponding case-to-study, study-to-series or series-to-slice lookup and FK. The ordinal in the third position also supports ordered reads after filtering by both parent-key columns. A separate creator ID index supports the attribution FK. PostgreSQL's unique parent-pair indexes support FK target checks. The schema adds no duplicate lookup or ordinal indexes.

Archive a case through `open` to `archived` by setting `archived_at` in the same update. Reopen through `archived` to `open` by clearing it. Checks enforce allowed values and timestamp presence on each row. Ancestor archival leaves descendant records and states intact. Future write services should block ordinary writes under an archived ancestor and require active ancestors for reopening. Future authorization and visibility rules will govern archived reads. Case codes and child ordinals stay reserved while rows exist, including during archive. Studies, series and slices have no independent lifecycle states in this metadata milestone. The restrictive FKs block deleting referenced parents. Privileged SQL can delete unreferenced rows, so historical retention also requires grants and a separately authorized, audited purge policy that checks holds, reconciles artifacts and deletes child-first. There is no purge or retention automation.

### Geometry extension

Add geometry only from verified sources with provenance. The proposed extension stores in-plane pixel spacing as a row/column pair in millimetres, keeps slice thickness and between-slice spacing distinct in millimetres, and records per-slice orientation and position with an explicit coordinate frame and axis convention. Keep unknown values nullable. Before approval, specify precision, positive and finite spacing checks, valid orientation vectors and orthogonality tolerance, position units and common frame requirements. Volume validation must check consistent dimensions and in-plane geometry, ordering by projected physical position, and missing, duplicate or irregular spacing. Geometry can live in a later versioned series/slice extension with an immutable validated input snapshot for volume runs. Physical area and volume require verified geometry. Image bytes, artifact references, acquisition metadata and volumetric ingestion remain deferred.

### Membership transactions for review

Count an owner only while their membership is unrevoked and their user is active. Create an active project and its first owner in one transaction. Serialize every membership grant, revocation, reactivation, role change, owner transfer and affected user offboarding through the same project-row lock protocol. At READ COMMITTED, acquire the project row lock before reading current memberships and checking the post-change owner count. Reject mutations that would leave an active project ownerless. For multi-project offboarding, lock affected users first and projects in ascending UUID order, re-read affected memberships under those locks, and retry deadlocks or serialization failures as whole transactions. Grant and reactivation must also lock and recheck the target user so concurrent offboarding cannot introduce an active membership for a disabled user. A future service should test competing owner removals, concurrent grants and offboarding, and an ownership transfer rolled back mid-transaction.

### Proposed database authorization before participant APIs

1. Use a controlled migration login that can assume a non-login schema-owner role for DDL. API and worker logins receive separate least-privilege grants and have no ownership, superuser, BYPASSRLS or membership in the schema-owner role. Local schema-owning development and test logins are for isolated schema work.
2. After verifying the external identity, open one transaction and set server-derived `neurovision.user_id` and `neurovision.project_id` with parameterized `set_config(..., true)`. Check both values and the active user, project and unrevoked membership before allowing a project action. Missing, empty, malformed or unauthorized context denies access. Custom settings rely on trusted server SQL. RLS does not protect against compromise of that SQL execution boundary.
3. Enable and force RLS on project-owned tables. Write explicit per-command policies with `USING` for visible target rows and `WITH CHECK` for new values, including project match and role. Grant Viewers permitted reads, Researchers permitted research writes, and Owners reviewed management operations. Reserve project creation, ownership transfer and membership provisioning for narrow transaction routines. Avoid recursive membership policies with a restricted membership lookup owned by a dedicated non-login role, using a fixed search path, schema-qualified names and no PUBLIC execute grant. Finalize and test how that lookup reads membership under forced RLS before rollout.
4. Scope every checkout to one operation transaction. Set context only transaction-locally, commit or roll back and close on every path, and retain pool rollback on return. Verify physical connection reuse after success, exceptions and rollback. Disallow session-level identity settings and exercise the chosen hosted pooler before deployment.
5. Use a distinct worker login with narrow claim and result-publication routines. Claim jobs using a reviewed queue boundary, derive project scope from the claimed job, and establish fresh transaction-local context each time. Recheck authorized job state at publication. Decide whether in-flight work can finish after revocation before granting worker privileges.

Approval gates include the provider and issuer/subject lifecycle, exact role and archive visibility rules, lock protocol, membership bootstrap, worker revocation policy, audit and retention. Before participant routes ship, verify permissions under real runtime roles for missing context, foreign projects, viewer writes, revoked users, pool reuse and worker scope. DB-002A provides integrity constraints only.

## Implemented DB-002C model versions and historical analysis

Revision `0004_analysis_domain` adds three tables and the unique `mri_slices(project_id, id)` target key. Each new record has an application-generated UUIDv4 primary key and a database `timestamptz` creation time. All foreign keys restrict deletion.

```mermaid
erDiagram
    RESEARCH_PROJECTS ||--o{ ANALYSIS_RUNS : owns
    MRI_SLICES ||--o{ ANALYSIS_RUNS : input_in_same_project
    USERS ||--o{ ANALYSIS_RUNS : requests
    MODEL_VERSIONS ||--o{ ANALYSIS_RUNS : configures
    ANALYSIS_RUNS ||--o| ANALYSIS_RESULTS : publishes
```

| Table | Required fields and integrity | Nullable fields |
| --- | --- | --- |
| `model_versions` | Unique `(model_key, version)`, task type, architecture, versioned input specification, preprocessing and output schema identifiers, lowercase 64-character checkpoint SHA-256. The pair `(id, output_schema_version)` binds a run to its output contract. Identifiers are lowercase, bounded to 128 characters and use letters, digits, periods, underscores and hyphens. Architecture is a trimmed, bounded label. | Checkpoint epoch, when verified, is nonnegative. Threshold is required in the open interval (0, 1) for binary segmentation and absent for other task types. |
| `analysis_runs` | Project, slice, model version, output schema, requesting internal user, execution device (`cpu` or `cuda`), and state (defaults to `queued`). Composite foreign keys bind slice ownership to the project and output schema to the model version. | Start, finish and allowlisted failure code depend on state. |
| `analysis_results` | Unique run ID, fixed `run_state = 'succeeded'`, schema version `segmentation_metrics_v1`, typed metrics and bounded component array. The composite FK to `(id, state, output_schema_version)` requires a matching successful run and schema. | Largest component and mean positive score are null for an empty prediction. |

The run table indexes `(project_id, slice_id, created_at, id)` for slice history and project lookup, `(model_version_id, output_schema_version)` for the catalog FK, and `requested_by_user_id` for attribution lookup. Primary and unique keys provide the catalog, slice and result join indexes. Queue and idempotency indexes belong to future workflows.

### Version identity and reproducibility

Catalog rows are immutable under direct SQL. A new checkpoint, contract or inference configuration requires a new version identifier. The catalog builder uses the existing registry for the baseline model key, version, architecture, epoch and threshold. It hashes the exact bytes of a trusted, independently verified checkpoint supplied by the caller. The digest verifies file integrity against a recorded version. It supplies neither authenticity nor verification that a file matches the registry. A future privileged registration workflow must verify that correspondence before inserting the record. Migrations seed no catalog rows. Database constraints enforce identifier and digest shape. Trusted catalog writers must resolve the contract IDs and verify the digest, metadata and capability claims. Checkpoint bytes and local paths stay outside PostgreSQL.

The profile `lgg_composite_tiff_v1` denotes the existing dataset-compatible single-page TIFF decoder's 256 × 256 × 3 HWC uint8 input, in OpenCV order post-contrast, FLAIR, pre-contrast. `opencv_uint8_div255_chw_v1` resolves to OpenCV `IMREAD_UNCHANGED`, float32 conversion, division by 255, HWC-to-CHW conversion and a batch dimension. The baseline uses one 256 × 256 logit plane, sigmoid, and an inclusive threshold of 0.5. Its verified epoch is 14. The versioned metrics contract below preserves the semantics of `PredictionResponse.quantitative_analysis` and `inference_time_ms`. Catalog identifiers must retain their original meaning as new profiles are created.

The run fixes the slice UUID, model version, expected result schema and selected device. Effective baseline settings come from the immutable catalog row. Future task contracts must explicitly define any additional settings and persist effective overrides before execution. Future submission services must check the registered spec against actual artifact contents and verified imaging metadata. A compatible shape alone cannot establish channel semantics. Slice metadata may change, and the slice UUID identifies a logical record only. **Reproducibility is incomplete.** DB-002D should introduce a private immutable input artifact revision with its content SHA-256, byte size and representation, bound to the specific run. Runtime and dependency identification can be added as an execution manifest if exact environment replay is required.

Operational availability comes from the existing process registry. Retirement will mean withdrawing a version from new submissions through a separate privileged catalog availability policy while retaining historical references and the reserved version key. DB-002C adds no retirement flag or submission enforcement. The future policy must decide whether already-accepted runs may finish.

### Lifecycle and authorization

| State | Start | Finish | Failure code |
| --- | --- | --- | --- |
| `queued` | null | null | null |
| `running` | required | null | null |
| `succeeded` | required | required | null |
| `failed` | required | required | `invalid_input`, `model_unavailable` or `execution_failed` |
| `cancelled` | null when cancelled from queued, preserved when cancelled from running | required | null |

Times are finite and ordered from creation through start and finish. A run inserts as queued. A trigger allows queued → running or cancelled and running → succeeded, failed or cancelled. It freezes project, attribution, model, slice, device, creation time and schema, preserves any existing start, and rejects terminal updates and deletion. Model versions and results reject update and delete, and all three tables reject ordinary truncate. These triggers protect against DML under normal privileges. Migration owners and superusers can change DDL. Shared deployments must separate ownership from runtime and worker grants. Authorized retention will require hold checks, object reconciliation, audit and an explicitly approved, child-first maintenance procedure with controlled access to bypass protections. Downgrades are schema maintenance and discard analysis-domain rows.

Requester attribution and project-consistent FKs do not confer authorization. A future service must bind the caller to an active internal identity and check active membership, sufficient role and allowed ancestor lifecycle inside the relevant transaction. Identity provider, runtime and worker grants, RLS, offboarding and revocation races, retention and purge authority remain open.

### Result schema and validation boundaries

| Field | Required value, range and units |
| --- | --- |
| `total_image_pixels`, `positive_pixels` | Counts. Total is 65,536, with positive count from zero through total. |
| `positive_area_percentage` | Percentage (0–100), exactly 100 × positive pixels ÷ total pixels. Divide by 100 for the unitless ratio. |
| `connected_component_count`, `largest_component_pixels` | Count of all foreground components under 8-connectivity and largest area in pixels. Empty masks have zero components and a null largest size. Positive masks have at least one component and a positive largest size. |
| `maximum_model_score`, `mean_positive_model_score` | Unitless sigmoid scores from zero through one. Maximum is over the entire slice. Positive mean is over the thresholded foreground, bounded by maximum and null for empty masks. |
| `inference_time_ms` | Finite, nonnegative elapsed milliseconds for the predictor call, including predictor-side preprocessing and thresholding. Upload decoding and response PNG encoding are outside the timer. |
| `components`, `components_truncated` | Exactly the smaller of 64 or the full component count, with the flag set exactly when the count exceeds 64. Each object has seven numeric keys: `x`, `y`, `width`, `height`, `centroid_x`, `centroid_y` and `area_pixels`. Boxes use zero-based pixel coordinates and positive integer extents within the 256 × 256 grid. Centroids are in-box pixel coordinates and areas are positive integer pixel counts. The database checks descending areas, the first area's agreement with the largest size and the feasibility of reported and omitted pixel totals. |

Stable metrics use typed relational columns. Component objects alone use JSONB with an exact field set, per-field validation, a 64-entry cap and a 32 KiB size check. Future application code must use the trusted inference response for metrics, preserve tie ordering by top edge, left edge and label, and establish consistency with the real model and mask bytes. The database cannot prove connectivity, correct thresholding or pixel derivation without those bytes. Scores are uncalibrated, and empty output does not establish absence of disease. Physical area and volume need verified geometry. MRI data, masks, overlays, probability maps and base64 payloads belong outside PostgreSQL.

Future classification, multiclass and volumetric contracts should have new task-specific input and output profiles. Keep the run and publication boundary shared. Add version-specific typed dimensions and validated result details through a migration, with independent limits and units. Preserve V1 viewers and validators for existing results.

### Transaction boundary and concurrency

The unique result run ID rejects duplicate inserts under concurrency, and a deferred constraint trigger rejects commit of a succeeded run without its result. In a single transaction, transition a locked running row to succeeded, insert its result with the matching schema, then commit. Publish neither if any operation fails. Terminal transitions serialize on the run row and the trigger rejects later terminal rewrites. Failed and cancelled runs cannot accept a result. An explicit retry after failure or cancellation creates a new queued run with a new ID and preserves the earlier attempt. A future retry link can provide lineage.

A future claimant should use a transaction with `SELECT ... FOR UPDATE SKIP LOCKED` and a conditional queued-to-running update, or a single conditional update with `RETURNING`. A claim token or lease and fencing check must exclude stale workers. Execute inference outside that transaction. For cancellation and publication, lock the run and recheck state and claim ownership before committing. Cancellation may win without interrupting native computation. A losing publisher discards or reconciles its privately staged output.

DB-002D should stage, promote and verify artifacts privately and outside the final database transaction. In the final transaction, lock the run, verify claim and state, bind the verified artifact records, transition to succeeded and insert the result. Expose the result and artifacts only after commit and authorization. Reconcile any promoted objects left behind by rollback. Database result atomicity is implemented. Artifact availability, worker claims and fencing, authorization and idempotent submission require future services.

Scope a future unique idempotency key to project and requesting user. Canonicalize a versioned request payload containing immutable input artifact revision and digest, model version ID, and all effective inference options. Hash the canonical bytes, reserve the key transactionally with the submitted run, return the existing run for the same fingerprint and reject key reuse for a different fingerprint. Intentional re-execution uses a different key and run. Define key expiry with retention before implementation.
## Implemented and proposed entity relationships

```mermaid
erDiagram
    USERS ||--o{ AUTH_IDENTITIES : authenticates_via
    USERS ||--o{ PROJECT_MEMBERSHIPS : joins
    RESEARCH_PROJECTS ||--o{ PROJECT_MEMBERSHIPS : grants
    RESEARCH_PROJECTS ||--o{ RESEARCH_PARTICIPANTS : owns
    USERS ||--o{ CASES : creates
    RESEARCH_PARTICIPANTS ||--o{ CASES : groups
    CASES ||--o{ MRI_STUDIES : contains
    MRI_STUDIES ||--o{ MRI_SERIES : contains
    MRI_SERIES ||--o{ MRI_SLICES : contains
    RESEARCH_PROJECTS ||--o{ ANALYSIS_RUNS : owns
    MRI_SLICES ||--o{ ANALYSIS_RUNS : evaluated_in
    MODEL_VERSIONS ||--o{ ANALYSIS_RUNS : executes
    USERS ||--o{ ANALYSIS_RUNS : requests
    ANALYSIS_RUNS ||--o| ANALYSIS_RESULTS : produces
    MRI_SLICES o|--o{ ARTIFACT_REFERENCES : input_files
    ANALYSIS_RESULTS o|--o{ ARTIFACT_REFERENCES : output_files
    CASES o|--o{ ARTIFACT_REFERENCES : reports
    CASES ||--o{ RESEARCH_NOTES : documents
    USERS ||--o{ RESEARCH_NOTES : authors
    ARTIFACT_REFERENCES ||--o{ ARTIFACT_TASKS : reconciles
    RESEARCH_PROJECTS o|--o{ AUDIT_EVENTS : scopes
    USERS o|--o{ AUDIT_EVENTS : acts
```

## Entities, keys and lifecycle

Use application-generated UUIDs stored as native PostgreSQL `uuid` primary keys. Every table has an immutable `created_at timestamptz` in UTC. Mutable records also carry `updated_at`, maintained in the same transaction as edits. Archive, completion and deletion transitions have dedicated timestamps when applicable. Status fields use named checks and lifecycle rules. Index PostgreSQL foreign keys used for joins and deletions, reusing a composite index where its leading columns cover the foreign key. Columns are required unless identified as optional. The implemented imaging and analysis details are documented above. The table below summarizes the broader domain, including proposed entities.

| Entity | Keys, fields and constraints | Lifecycle and access |
| --- | --- | --- |
| `users` | UUID PK, state, optional deactivation timestamp. Persist the minimum local account metadata. | `active`, `disabled`. Disable access and revoke memberships on offboarding. Keep an attribution record while other rows reference it. |
| `auth_identities` | UUID PK, `user_id` FK, opaque `issuer` and `subject`, unique `(issuer, subject)`. | Unlink on deprovisioning per identity policy. The identity provider manages passwords and credentials. |
| `research_projects` | UUID PK, unique internal project code, display label, state. | `active`, `archived`. The project is the proposed access and retention boundary. |
| `project_memberships` | UUID PK, `project_id` and `user_id` FKs, unique `(project_id, user_id)`, role, optional `revoked_at`. Add `(user_id, project_id)` for project discovery. | `active`, `revoked`. Roles are Owner, Researcher and Viewer. Audit changes. |
| `research_participants` | UUID PK, `project_id` FK, server-generated pseudonym unique within a project, provenance and state. Provenance starts with `synthetic`. | `active`, `archived`, `deletion_pending`. DB-001 stores zero participant rows. No names, contact information, birth dates, external patient identifiers or reidentification key. |
| `artifact_references` | UUID PK, exactly one nullable ownership FK set among `slice_id`, `result_id`, and `case_id`, plus kind, backend identifier, server-generated storage key, SHA-256, byte size, media type and state. Unique `(backend, storage_key)`. Use partial unique indexes for single-valued input/output kinds. Check allowed kind/owner combinations. | `pending`, `available`, `failed`, `deletion_pending`, `deleted`. All access inherits the owner's project. Reports are case-owned. |
| `artifact_tasks` | UUID PK, project-scoped artifact FK, operation, state, attempt count, next attempt time and controlled error code. | Durable promotion and deletion work items. Claim and retry idempotently. |
| `research_notes` | UUID PK, `case_id` FK, `author_user_id` FK, bounded observation text, optional predecessor FK with unique successor. A composite FK with `case_id` keeps revisions within the case. Index `(case_id, created_at, id)`. | `active`, `superseded`, `redacted`. Researcher observations and note revisions are distinct from machine-generated results. |
| `audit_events` | UUID PK, optional `project_id` and `actor_user_id` FKs, action, bounded outcome code, optional opaque resource ID/type and request correlation UUID. Index `(project_id, created_at, id)` and `(actor_user_id, created_at)`. | Append-only under a dedicated writer privilege. Keep event retention independently of domain row retention and omit content, filenames and clinical metadata. Protect event identifiers as research metadata. |

A project owns many participants. Each participant can have multiple cases, each case can have multiple studies, and each study can have multiple series and each series can have multiple slices. A slice can have many historical runs and each run targets one immutable model version. A run has zero or one result. Publish a successful result with verified required artifacts. Initial runs target one immutable slice. A later volumetric migration can introduce an immutable series or volume input snapshot with ordered inputs, validated geometry and provenance. Existing slice runs retain their original input and model references. A project can grant multiple users access and a user can belong to multiple projects through memberships. Recheck project scope on both reads and writes, including file streams and routes that accept nested IDs. Creator and author identifiers provide attribution. Project membership defines access.

Use restrictive foreign keys for case, study, slice, run, model and artifact relationships. Resolve holds, disable reads, reconcile owned artifacts, and purge in child-first order through an authorized workflow. Keep expired audit references opaque and independent of domain rows. User or project erasure needs a reviewed anonymization and audit policy before implementation. Use explicit authorized transitions for archive and deletion so a direct row delete cannot silently remove analysis history. Apply retention to database backups and object versions as well as active records.

## Privacy and authorization

- Require authentication and project-level authorization before exposing participant CRUD. Owners manage memberships and archive workflows. Researchers create and edit research records, submit runs and author notes. Viewers receive read-only access to available records and permitted artifacts. Membership revocation removes subsequent access, including artifact downloads and new job actions. Review last-owner transfer, audit visibility, purge authority and in-flight work on revocation before implementation.
- Put `project_id` on project-owned rows that link independently scoped parents, including imaging descendants, runs, future artifact tasks and notes. Analysis results derive project ownership through their single immutable run reference. Define a project-scoped result target key or an equivalent checked join when DB-002D adds artifact associations. Declare `UNIQUE (project_id, id)` on referenced parents and use composite foreign keys `(project_id, parent_id)` throughout the graph. A run may reference the global immutable model catalog by ID. User IDs are attribution. Authorizing an actor requires an active membership at operation time, including on writes. Keep note predecessors in the same case and project. Apply the artifact owner exclusivity check together with composite owner FKs. Index project-scoped joins and listings.
- Propose PostgreSQL row-level security before shared persistence. Require both API checks and database policies for reads and writes. Use a separate migration owner and a runtime role without ownership, superuser or BYPASSRLS. Use transaction-local, server-derived identity and project context, deny missing context and check active membership and role. Review bootstrap and membership policy recursion, worker privileges, FORCE ROW LEVEL SECURITY, and hosted pooler behavior before implementing policies. Test missing context, cross-project reads and writes, revoked access, and reuse of a pooled connection after commit or rollback.
- Use scoped random pseudonyms. Keep direct identifiers and linkage maps outside the application. Require dataset authorization and metadata stripping before any future non-synthetic import. Treat pseudonyms and imaging derivatives as protected data.
- Exclude MRI bytes, paths, filenames, observations, credentials, participant codes and request bodies from application logs and Git. Use request UUIDs and allowlisted operational outcome codes. Review server, proxy, database and object-store logs independently. SQLAlchemy parameter hiding alone leaves SQL text and driver messages available, so sanitize errors before adding persistence routes.
- Keep the demo stateless. The foundation has no public database, participant, archive or artifact routes. Authentication, access enforcement, retention and audit writers are design work for later review.

## Protected artifact storage

Define an internal storage interface with `stage(stream)`, `promote(staged_key, final_key)`, `stat(key)`, `open(key)` and idempotent `delete(key)`. Pass only keys minted by the application, such as `artifacts/<random UUID>`. Give the caller an opaque reference UUID. Resolve ownership and access through PostgreSQL before accessing storage. Keep local data outside web roots in an ACL-restricted directory. Enforce resolved-path containment and prevent symlink/reparse-point escape. A future object-store adapter uses a private bucket and scoped service credentials. Serve downloads via an authorized application stream.

Stream with size and format limits and compute SHA-256 over the bytes. Verify the stored object against the expected digest and length before publication. Stage privately, then persist pending metadata and a durable cleanup or promotion task in a transaction. Promote idempotently using the same final key across retries, then mark the reference available. A local adapter can rename atomically on the same filesystem. Object storage can use conditional operations with verification. Keep open/read restricted to available rows. A reconciler handles abandoned staging files, pending promotions, missing objects and delete retries. Mark references `deletion_pending` before storage deletion, then finalize metadata and audit after confirmation. Review retry budgets, retention cutoffs and backup behavior before building the reconciler.

## DB-001 implementation and migration strategy

SQLAlchemy uses synchronous Psycopg sessions in the FastAPI modular monolith. The lifespan creates one lazy engine per configured process and disposes its pool at shutdown. The pool allows five connections per process with pre-ping and a bounded checkout wait. Synchronous persistence work belongs in synchronous FastAPI routes or an explicit worker thread. Create one session per request or job. Place `session.begin()` at the service transaction boundary and commit or roll back there. Session cleanup closes the session and rolls back an unfinished transaction. An internal connection probe executes `SELECT 1`. Future persistence services must translate connection and pool failures to generic error responses and handle conflicts explicitly. Liveness remains API liveness and readiness remains model readiness even during a database outage.

Alembic owns migrations. Revision `0001_foundation` establishes the revision chain and the `alembic_version` table. Revision `0002_research_domain` adds the four DB-002A tables. Revision `0003_imaging_domain` adds the hierarchy and participant target key. Revision `0004_analysis_domain` adds the analysis domain and slice target key. Its downgrade retains the core and imaging rows. The imaging downgrade removes only those additions and retains core records. Downgrading from `0002_research_domain` to `0001_foundation` drops the core domain tables. The DSN comes from the environment for online migration, while offline PostgreSQL SQL rendering requires no credentials. Use an isolated migration role and a separately scoped runtime role before shared deployment. Apply migrations as a deliberate deployment step, once per environment. Review generated DDL, run forward and rollback checks on disposable PostgreSQL databases, and pair destructive migrations with recovery plans. Avoid automatic schema creation or schema upgrades in API startup.

## Native Windows PostgreSQL setup

Use the latest PostgreSQL 17.x x64 installer linked by the [PostgreSQL Windows download page](https://www.postgresql.org/download/windows/). PostgreSQL 17 is supported through November 2029. The foundation uses standard PostgreSQL transactions, schemas and Alembic bookkeeping through SQLAlchemy 2.1.10, Psycopg 3.3.10 and Alembic 1.20.1. The live checks passed on an isolated PostgreSQL 17.12 cluster on Windows. Verification of the installed service is tracked in PROGRESS.md. [PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/)

1. Run the EDB interactive installer with Windows administrator privileges. Select PostgreSQL Server and Command Line Tools. Keep the default installation and data directories, choose port 5432, keep the default locale, and set a unique administrator password via the wizard. Store it in a password manager. Skip Stack Builder.
2. In the installed data directory, normally `C:\Program Files\PostgreSQL\17\data`, set these entries in `postgresql.conf`. In `pg_hba.conf`, restrict TCP access to the two loopback entries shown below and remove any broader TCP allow rules. Restart the PostgreSQL service from elevated PowerShell. Use the installed service name if it differs.

```ini
listen_addresses = 'localhost'
port = 5432
password_encryption = 'scram-sha-256'
timezone = 'UTC'
```

```text
host all all 127.0.0.1/32 scram-sha-256
host all all ::1/128      scram-sha-256
```

```powershell
Get-Service -Name '*postgres*'
Restart-Service -Name 'postgresql-x64-17'
Get-NetTCPConnection -State Listen -LocalPort 5432 | Select-Object LocalAddress, LocalPort
$psql = Join-Path $env:ProgramFiles 'PostgreSQL/17/bin/psql.exe'
& $psql -h 127.0.0.1 -U postgres -d postgres -W
```

3. In that administrator psql session, create separate non-superuser roles and databases. Use two distinct random passwords when prompted by `\password`. The dedicated test role owns only the disposable test database.

```sql
CREATE ROLE neurovision_dev LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_test LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\password neurovision_dev
\password neurovision_test
CREATE DATABASE neurovision_dev OWNER neurovision_dev;
CREATE DATABASE neurovision_test OWNER neurovision_test;
REVOKE CONNECT, TEMPORARY ON DATABASE neurovision_dev FROM PUBLIC;
REVOKE CONNECT, TEMPORARY ON DATABASE neurovision_test FROM PUBLIC;
\q
```

4. From the repository root, confirm `git check-ignore backend/.env.database.pgpass` lists that path. Create the file in a private editor and restrict its Windows ACL to your Windows account and trusted system administrators. Use password-manager-generated secrets. In a password field, escape literal colons and backslashes with a backslash. Keep the file contents out of shell commands, terminal output, and screen captures. Psycopg and psql read this file through libpq.

```text
127.0.0.1:5432:neurovision_dev:neurovision_dev:<REDACTED_DEV_PASSWORD>
127.0.0.1:5432:neurovision_test:neurovision_test:<REDACTED_TEST_PASSWORD>
```

```powershell
$env:PGPASSFILE = (Resolve-Path 'backend/.env.database.pgpass').Path
$env:NEUROVISION_DATABASE_URL = 'postgresql+psycopg://neurovision_dev@127.0.0.1:5432/neurovision_dev'
$env:NEUROVISION_TEST_DATABASE_URL = 'postgresql+psycopg://neurovision_test@127.0.0.1:5432/neurovision_test'
$env:NEUROVISION_DATABASE_CONNECT_TIMEOUT = '3'
& $psql -X -w -h 127.0.0.1 -U neurovision_dev -d neurovision_dev -c 'SELECT current_database(), current_user, version();'
& $psql -X -w -h 127.0.0.1 -U neurovision_test -d neurovision_test -c 'SELECT current_database(), current_user;'
$backendPython = '.\.venv-backend\Scripts\python.exe'
& $backendPython -m pip install -r backend/requirements-dev.txt -r backend/requirements-db.txt
& $backendPython -m pip check
& $backendPython -m alembic -c backend/alembic.ini upgrade head
& $backendPython -m alembic -c backend/alembic.ini current
& $backendPython -m alembic -c backend/alembic.ini check
& $backendPython -m pytest -q -rs backend/tests backend/database_tests
```

## Live verification procedure

DB-001V passed on the installed PostgreSQL 17.12 Windows service. See [PROGRESS.md](PROGRESS.md) for the provisioning, migration, transaction and outage results.

DB-002A passed 83 backend and database tests on PostgreSQL 17.12, including overlapping duplicate inserts on two sessions and the full migration round trip in `neurovision_test`. Development was then upgraded forward to `0002_research_domain`, passed `alembic check`, and had zero rows across the four tables. Eight ML integration tests passed, including CPU and CUDA parity and recovery from stopping and restarting a separate PostgreSQL 17.12 process.

DB-002C verified PostgreSQL 17.12 in the guarded disposable database. Its analysis-domain round trip retained the eight seeded core and imaging tables, and Alembic metadata checks passed. Development then advanced forward to `0004_analysis_domain` and had zero rows across all 11 domain tables. See [PROGRESS.md](PROGRESS.md) for commands and regression counts.

The existing tests cover real connectivity and pool checkout return, committed writes, transaction rollback and session close, plus online upgrade and downgrade in a rolled-back test schema. Set `NEUROVISION_TEST_DATABASE_URL` exclusively to the disposable database. The test fixture requires the dedicated neurovision_test database and role on loopback and verifies the connected database, current user and session user before running tests.

The guarded pytest cases verify `0004_analysis_domain` at head, the original foundation at `0001_foundation`, base, and metadata consistency after re-upgrade. A separate round trip seeds all four core tables at `0002_research_domain` and compares every core row after imaging downgrade and re-upgrade. Use the development URL only for forward migrations.

For outage and recovery, keep one checkpoint-loaded app and its database pool alive throughout the sequence. Make a successful probe to warm the pool, stop the dedicated local Windows service from an elevated session, and confirm the probe raises `DatabaseUnavailable` and returns all checked-out connections. Verify `/api/v1/health`, `/api/v1/ready` and `/api/v1/segmentation/predict` with the same permitted compatible TIFF before, during and after the outage. Compare analysis and image outputs across the three checkpoints. Restart the service and require a successful probe from the original engine. Restore the service in cleanup if any assertion fails. The existing connection-refusal test starts with an unreachable endpoint and covers liveness and model readiness. Actual warm-pool outage, recovery and inference continuity require the live sequence.

Run the coordinated outage test with the development DSN and passfile set. In an elevated PowerShell, use `Stop-Service postgresql-x64-17` when the test reports a warm pool and `Start-Service postgresql-x64-17` when it reports outage continuity. Ensure the service is running after the test exits.

```powershell
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
$env:NEUROVISION_VERIFY_SERVICE_OUTAGE = '1'
try {
    & .\.venv\Scripts\python.exe -m pytest -q -s backend/integration_tests/test_baseline_regression.py -k postgres_outage
} finally {
    Remove-Item Env:NEUROVISION_VERIFY_SERVICE_OUTAGE
}
```

For the coordinated outage check, set `NEUROVISION_VERIFY_SERVICE_OUTAGE=1` and use the development DSN and passfile from the runbook. Run `python -B -m pytest -q -s backend/integration_tests -k postgres_outage` with the research interpreter and backend packages on `PYTHONPATH`. Use elevated PowerShell to run `Stop-Service -Name postgresql-x64-17` at the warm-pool prompt and `Start-Service -Name postgresql-x64-17` at the outage-verified prompt. Start the service if the test is interrupted after stopping it. The case covers TIFF validation and checks the UUID and timing fields separately so that it can compare all stable response fields across the three phases.

## Decisions for review

1. Choose the identity provider, service and worker identities, role permissions for downloads and audit reads, last-owner transfer, and the effect of revocation on in-flight work.
2. Set retention periods for records, runs, notes, audit, backups and object versions. Decide hold authority, audit attribution after erasure, and how a restore reapplies pending deletions before serving reads. Archive preserves history. Hard purge requires an authorized, hold-aware workflow with verified object deletion and ordered metadata removal.
3. Choose the private storage backend, key and encryption policies, reconciliation schedule, retry limits and escalation. A completed upload must remain private until metadata is available. Interrupted promotion and deletion need retry and reconciliation. Define how missing objects and stale backups are handled.
4. Review volume geometry and future model input and output contracts. Approve fingerprint canonicalization and idempotency expiry before implementing submission.
5. Define transactional checks for the last active owner and membership changes concurrent with worker claims. Composite foreign keys enforce consistent project ownership. API authorization and database policies also need to prevent cross-project reads and unauthorized writes. Review RLS bootstrap, worker identity and pool context reset.
6. Define privileged model availability and retirement policy and whether accepted runs can publish after membership revocation. Assign authority for note redaction, audit reads, holds and purge.
