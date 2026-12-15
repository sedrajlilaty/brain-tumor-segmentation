# NeuroVision AI — Architecture Decision Records

## ADR-001 — Patient-Level Dataset Splitting

Status: Implemented

Decision:

Split the dataset by patient rather than individual MRI slices.

Rationale:

Slices belonging to the same patient may contain highly correlated information. Slice-level splitting could introduce data leakage and inflate evaluation metrics.

Consequences:

- Improved evaluation integrity.
- Unequal slice counts between splits are expected.
- Patient-level distribution must be monitored.

## ADR-002 — U-Net with ResNet18 Encoder

Status: Implemented

Decision:

Use U-Net with an ImageNet-pretrained ResNet18 encoder as the initial segmentation baseline.

Rationale:

- Suitable starting architecture for biomedical segmentation.
- Manageable computational requirements.
- Supports transfer learning.
- Compatible with available GPU resources.

Consequences:

- The model processes individual 2D slices.
- MRI-specific transfer learning benefits require further investigation.
- More advanced architectures may improve performance but require separate experiments.

## ADR-003 — Combined BCE and Dice Loss

Status: Implemented

Decision:

Use equally weighted BCEWithLogitsLoss and DiceLoss.

Rationale:

The dataset exhibits substantial foreground-background pixel imbalance.

Dice loss encourages foreground overlap, while BCE provides pixel-level supervision.

Consequences:

- Loss weights are initial baseline settings.
- Alternative losses require validation-based experiments.
- Empty-mask behavior remains a research consideration.

## ADR-004 — Preserve OpenCV Channel Ordering

Status: Implemented

Decision:

Preserve the OpenCV-loaded channel order used during baseline training.

Rationale:

The TIFF channel reversal was verified experimentally. Changing channel order after training would introduce training-serving skew.

Consequences:

- Preprocessing must remain consistent.
- The input contract must document the MRI sequence ordering.
- Future models may use different preprocessing under separate model versions.

## ADR-005 — Baseline Preservation

Status: Accepted

Decision:

Treat baseline_resnet18_v1 as a preserved reference model.

Rationale:

The model has documented training, validation, independent test evaluation, failure analysis, and inference validation.

Consequences:

- New experiments must use separate identifiers and artifact locations.
- Baseline checkpoints must not be overwritten.
- Changes to preprocessing require explicit approval.
- Test-informed improvements require a new independent evaluation strategy.

## ADR-006 — Modular Monolith

Status: Accepted

Decision:

Build the initial application as a Modular Monolith.

Alternatives:

- Microservices.
- Single unstructured application.

Rationale:

The current application does not justify distributed infrastructure. Modular boundaries provide maintainability without unnecessary operational complexity.

Consequences:

- Simpler local development.
- Easier deployment and debugging.
- Components may be extracted into services later if required.

## ADR-007 — FastAPI Backend

Status: Accepted

Decision:

Use FastAPI for the application API.

Rationale:

- Python ecosystem compatibility.
- Integration with the existing inference engine.
- Typed request and response validation.
- Automatic OpenAPI documentation.

Consequences:

- BE-001 provides API liveness under a fixed versioned prefix. BE-002 loads the optional baseline checkpoint once per worker and exposes model readiness separately.
- Blocking inference must be managed appropriately.
- Model memory and process concurrency require careful configuration.

## ADR-008 — React and TypeScript Frontend

Status: Implemented

Decision:

Use React, TypeScript, and Vite.

Rationale:

The platform requires interactive visualization, complex application state, and reusable UI components.

Consequences:

- Frontend and backend contracts must remain synchronized.
- Browser rendering performance must be evaluated for multi-slice and 3D visualization.

## ADR-009 — PostgreSQL Persistence

Status: Accepted. Foundation and metadata domains through DB-002D are implemented.

Decision:

Use PostgreSQL with SQLAlchemy and Alembic.

Rationale:

The platform requires structured relationships between cases, MRI studies, model versions, analysis runs, and annotations.

Consequences:

- Database migrations are required.
- Large binary artifacts must be stored separately.
- Authentication and authorization are required before enabling persistent user data.

## ADR-010 — Independent AI Model Adapters

Status: Implemented for Baseline V1

Decision:

Integrate future AI models through independent adapters and a model registry.

Rationale:

Segmentation, classification, quality assessment, and other tasks may require different datasets, preprocessing, architectures, and output formats.

Consequences:

- Each model requires a documented input and output contract.
- Models cannot be assumed to accept identical MRI inputs.
- Future model additions should not require rewriting existing inference logic.

## ADR-011 — Free Public Deployment Target

Status: Under investigation

Decision:

Target a publicly accessible, low-cost or free research demonstration.

Alternatives:

- CPU-hosted inference.
- Browser-based ONNX inference.
- Managed AI hosting.
- Local-only full-stack deployment with a separate public demo.

Rationale:

The project should provide a shareable portfolio demonstration without unnecessary recurring costs.

Consequences:

- Hosting limits must be benchmarked.
- Free plans may have cold starts, memory limits, or usage restrictions.
- Public deployment may use fewer features than the local application.
- Model and sample distribution permissions must be verified.

## ADR-012 — Incremental Development with Codex

Status: Accepted

Decision:

Use ChatGPT for research, architecture, technical mentoring, and review.

Use Codex inside VS Code for repository-aware implementation and testing.

Rationale:

Repository-based context provides continuity across development sessions while reducing manual code transfer.

Consequences:

- Documentation must remain synchronized with implementation.
- Codex tasks must have explicit scope and acceptance criteria.
- Git commits and pushes require developer approval.
- The repository is the primary source of implementation truth.

## ADR-013 — Research-Only Application

Status: Accepted

Decision:

Present NeuroVision AI as an educational and research platform, not a clinical diagnostic system.

Rationale:

The current models have not undergone clinical validation or regulatory assessment.

Consequences:

- No unsupported medical conclusions.
- No clinical treatment recommendations.
- Public demonstrations use permitted research samples.
- Model limitations must be visible to users.
- Empty masks must not be presented as proof of disease absence.

## ADR-014 — Infrastructure Introduced on Demand

Status: Proposed

Decision:

Do not introduce Redis, Celery, Kubernetes, or distributed services during the initial MVP unless a demonstrated requirement exists.

Rationale:

Premature infrastructure increases complexity, maintenance costs, and deployment difficulty.

Consequences:

- Initial inference may use controlled synchronous execution.
- Background processing can be introduced when batch workloads justify it.
- Scalability decisions must be supported by measurements.

## ADR-015 — Bounded Dataset-Compatible TIFF Uploads

Status: Implemented

The validation endpoint accepts a single multipart upload with a configurable file cap and a fixed multipart framing allowance. Count the complete request under that cap before parsing to prevent unbounded parser spooling, including for chunked bodies. Preflight the classic single-page RGB strip layout and verify dimensions, channel count, sample depth, and strip ranges before OpenCV decodes with `IMREAD_UNCHANGED`.

This decision keeps dataset-supported padded final strips and LZW TIFF exports within the API profile. The app buffers a bounded request in memory and uses framework-managed temporary storage only if the multipart spool rolls over. Upstream transport and concurrency limits and native decoder isolation remain deployment concerns. Structural validation cannot verify MRI sequence semantics.

## ADR-016 — In-Process Prediction Admission

Status: Implemented

Reserve a configurable prediction slot per worker before reading a multipart upload. Use one by default and reject saturation with 429 and `Retry-After: 1`. Hold the slot through thread completion even if the request is cancelled. Reuse the lifespan-owned predictor for all admitted jobs. This caps admitted prediction work per process and allows clients to retry without a server-side inference backlog. Process counts multiply model copies and capacity. Transport protection remains a server or proxy concern.

## ADR-017 — Pixel Measurements and PNG Response

Status: Implemented

Return fixed-resolution base64 PNG artifacts in a typed JSON response. Quantize the score visualization to uint8 grayscale and compute score summaries from the original sigmoid map. Use 8-connectivity and retain global totals over the full mask, with the 64 largest component records returned in deterministic order. Bounding boxes and centroids use zero-based pixel coordinates. The contract provides pixel measurements and research-use context without requiring spatial metadata or persistent artifacts.

## ADR-018 — Client Routing and Service Status

Status: Implemented

Use React Router in declarative browser mode for shared internal navigation, direct URLs, and active route semantics. Keep API access in an environment-configured fetch client with explicit wire contracts and runtime response checks. The shell shares one cancellable status check with its pages. It refreshes on entry and on explicit request. TanStack Query provides shared caching, mutations, and background refetch controls. This increment has one status consumer tree and a manual refresh policy, so a small React hook is sufficient.

## ADR-019 — Optional PostgreSQL foundation

Status: Foundation implemented and technically approved.

Use one lazily connecting SQLAlchemy engine per configured API process with bounded pooling and short connection timeouts. Use explicit service-level transactions and close each request session. Validate the PostgreSQL DSN with Pydantic and keep credentials out of Alembic configuration. Apply migrations as an explicit step. The first revision introduces only Alembic bookkeeping. The stateless MRI workflow and liveness and readiness contracts remain independent of persistence.

Propose pseudonymous, project-owned research metadata in PostgreSQL and private binary artifacts behind generated storage keys. Keep analysis runs and results historical and separate from researcher notes. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md) for the proposed ERD, storage recovery and unresolved controls.

## ADR-020 — Project isolation and live PostgreSQL verification

Status: DB-001 and DB-001V are technically approved. Installed-service verification is complete on PostgreSQL 17.12. Domain authorization and privacy decisions remain proposed.

Use separate native loopback-only PostgreSQL development and disposable test databases with separate non-superuser roles. Run destructive Alembic verification only against the disposable test database. Shared deployment requires distinct migration and runtime privileges.

The local test suite verifies the configured target and both server-side role identities before running write or migration tests. Before exposing persistence or adding dependent workflows, review membership concurrency, RLS bootstrap, worker identity, enforcement of immutable provenance, and purge and audit authority.

Use UUIDs, UTC timestamps, project-scoped relationships and synthetic participant pseudonyms. Require authentication and Owner, Researcher or Viewer authorization before participant CRUD. Propose composite project foreign keys and PostgreSQL row-level security with transaction-local context. Each analysis run references immutable inputs and a model version. Research notes, model results and content-free audits have separate lifecycles. Keep artifacts private and use durable promotion and deletion tasks. Add a series level to the proposed imaging hierarchy while keeping the initial run contract slice-based.

Identity integration, policy implementation, purge authority, retention periods, and backup and artifact reconciliation behavior require review. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

## ADR-021 — Core research ownership

Status: DB-002A technically approved.

Use a minimal local user identity and resolve project ownership through memberships. Store one revocable membership per project and user with a checked role. Preserve the membership row on revocation. Archive projects and participants with lifecycle timestamps and reserve archived participant pseudonyms within their projects. Require restrictive foreign keys and constrain participant provenance to synthetic.

Keep project and participant identifiers case-sensitive. Use application-generated UUIDv4 identifiers and random participant pseudonyms, database creation timestamps, and SQLAlchemy-maintained update timestamps. Require service transactions for first-owner creation, last-owner protection and offboarding. Reserve descendant composite foreign keys for the imaging hierarchy.

Review external identity mapping, lifecycle permissions, membership locking, RLS bootstrap and worker scope before enabling participant APIs. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

## ADR Template

### ADR-XXX — Decision Title

Status:

Context:

Decision:

Alternatives considered:

Rationale:

Consequences:

Validation:

Date:

## ADR-022 — Project-scoped imaging hierarchy

Status: DB-002B technically approved.

Use `cases`, `mri_studies`, `mri_series` and `mri_slices` in revision `0003_imaging_domain`. Scope case codes to the project as required by DB-002B. Keep the approved creator attribution and use restrictive composite project/parent FKs throughout the imaging hierarchy. Reserve each identifier through archival and retain descendant records. Use study-level modality, series-level representation profile and nullable slice dimensions and channel count. Defer acquisition timing pending privacy approval and geometry pending verified metadata and a validated coordinate contract.

Composite FKs enforce ownership consistency. Runtime and worker grants, identity binding, RLS, archive visibility, retention and authorized purge remain design decisions. Review these before persisted research data is exposed. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md) for the schema and geometry extension.

## ADR-023 — Immutable model identity and atomic result publication

Status: DB-002C technically approved.

Store one catalog row per model key and version with versioned input, preprocessing and output contract identifiers, verified settings and a checkpoint SHA-256. Keep catalog identity independent of readiness and future retirement policy. A run fixes the catalog version, output schema, logical slice and requested device. The requesting user is attribution. Composite foreign keys enforce project and schema consistency.

Use direct-SQL lifecycle and immutability triggers, a unique result per run, a foreign key to successful runs, and a deferred check that successful runs have a result. Use typed baseline metrics and bound the sole JSONB collection to the existing component schema. Cancelled and failed attempts remain historical. A retry creates a new attempt. DB-002D adds exact input provenance and output publication constraints.

Keep worker claiming and fencing, transactional authorization, submission idempotency and artifact publication boundaries in the future service design. Identity-provider binding, runtime and worker roles, RLS, retention, offboarding and authorized purge require separate review. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

## ADR-024 ? Private artifact provenance and publication

Status: Implemented in DB-002D and technically approved after DB-002D-R1.

Use an immutable, slice-owned TIFF registration as the run input, with composite project ownership and database checks at queueing and claim. Require all four role-specific run-owned PNGs for a committed segmentation result. Lock artifact rows during eligibility checks and retain direct-SQL protection of historical metadata and links. Reject migration when legacy runs lack proven input identities.

DB-002D-R1 retains deferred result and output checks and adds an immediate lifecycle guard in `0006_publication_integrity`. PostgreSQL stamps the immutable result with its epoch-qualified top-level transaction ID. A linked output can leave availability only after the publication transaction ends. This covers early constraint checks and savepoints while leaving later retention transitions available. The correction keeps the already-applied 0005 and rejects legacy publications with unavailable outputs for review.

Use the artifact lifecycle row as durable reconciliation state. Storage services will verify bytes and retry operations using the reserved key. Keep provider integration and execution fencing outside this milestone. Keep notes editable until archival and keep typed, body-free audit events append-only. Review authenticated actor binding, runtime grants, RLS, audit readers, retention, holds and purge before exposure. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

## ADR-025 ? External identity and project authorization

Status: Proposed for approval on 2026-12-11.

Use Auth0 OIDC through a same-origin FastAPI backend for frontend with opaque server-side sessions. Use self-hosted Keycloak if hosted identity requirements cannot be met and operating capacity is available. Bind issuer and subject to internal user UUIDs. Enforce current project memberships through service-level action checks and PostgreSQL RLS with restricted runtime and worker roles. Keep persistent access gated until authorization, live database and browser verification are complete. Provider selection, lifecycle policies, public demo restrictions and restore readiness require review. See [AUTH_DESIGN.md](AUTH_DESIGN.md).

### AUTH-001C project authorization

Implement project authorization as typed explicit permissions plus independent resource policies. Treat membership roles as project-local and deny unknown roles or permissions. Resolve the current active user and nonrevoked membership from PostgreSQL for every operation; do not retain authorization decisions across requests. Hide missing and cross-project resources, reserve archived history reads for Owners, and block ordinary archived writes. Serialize membership mutations with a transaction-scoped project advisory lock, preserve the last active Owner, and record the membership audit event in the same transaction. Keep domain endpoints, global administration, RLS, grants and worker authority outside this milestone.


## AUTH-001B provider and application session decisions

Approve Auth0 Free for development and controlled protocol tests. Approve no subscription. Keep Keycloak as a candidate for a reviewed MFA-capable deployment. The production authentication gate remains enforced. Authlib plus joserfc handle OIDC client operations and token verification. A database-backed authorization transaction supports multiple backend processes and callback replay protection. Exact provisioned issuer and subject bindings keep provider identities separate from internal UUIDs. The app owns opaque revocable sessions and the logout boundary. See [AUTH_DESIGN.md](AUTH_DESIGN.md#auth-001b-authentication-foundation).

## ADR-026 � AUTH-001D2 conditional acceptance and runtime gate

Status: Conditionally accepted by developer, 2026-12-15.

Decision: Publish the transaction-local human security context within its defined scope. Defer ML runtime recovery and complete integration regression to ENV-001, and actual PostgreSQL service outage and recovery verification to AUTH-001D5. Require production protected-route and persisted-session end-to-end authorization, database-enforced project isolation in AUTH-001D3, and worker authority and publication integrity in AUTH-001D4 before production security readiness. Custom GUC values remain application metadata, not database-enforced identity, because arbitrary SQL under the shared runtime role can forge them.

Validation: Developer-confirmed backend/live PostgreSQL regression 317 passed, zero failed/errors/skipped, two warnings; focused context 10 passed and corrected HTTP provenance 1 passed with overlap unverified. Three schema role checks returned USAGE=true, CREATE=false and zero exit. Both pip checks and protected notebook hashes passed. ML integration is BLOCKED by Windows Smart App Control on unsigned torch/lib/c10_cuda.dll (WinError 4551). ENV-001 must restore a trusted reproducible runtime, preserve baseline checkpoint and inference contract, verify import/device availability, run complete ML regression, verify inference parity and document recovery before new ML development, real inference integration or public deployment.
