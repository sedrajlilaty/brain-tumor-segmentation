# NeuroVision AI Architecture

## Application boundaries

NeuroVision AI uses a modular monolith for educational and research workflows. The FastAPI backend is the application boundary. The React and TypeScript frontend serves the Neural Observatory and the FE-001 application workspace. The workspace integrates API discovery, readiness, TIFF validation, prediction, and pixel-based analysis.

## Backend foundation

The API entry point is `backend.app.main:app`. The application factory accepts explicit settings for isolated tests. Environment configuration is validated when the application is constructed. The API prefix is fixed at `/api/v1`. The health endpoint reports API liveness. FastAPI provides OpenAPI and Swagger UI. The foundation starts independently of ML libraries and artifacts.

## Model integration

The in-memory model registry indexes typed adapters by model ID and owns their loaded instances. The baseline adapter declares immutable metadata and reuses `BrainTumorPredictor`. The FastAPI lifespan loads an optional trusted checkpoint once per worker, checks epoch and threshold, and releases the registry instance on shutdown. The backend still initializes the architecture without ImageNet downloads. The standalone predictor retains its original defaults.

`GET /api/v1/models` describes registered models, including unavailable entries. `GET /api/v1/ready` reads readiness from the baseline entry and returns 503 when it is unloaded. Model initialization errors are logged server-side. Liveness remains independent of model readiness.

## MRI upload validation

`POST /api/v1/segmentation/validate` buffers and counts a bounded multipart body before handing it to Starlette's multipart parser. The parser accepts one upload and closes the framework-managed spool after reading, including parser failure paths. The endpoint passes bytes to the reusable TIFF validator on a worker thread. The validator checks the TIFF header, directory, strip layout and byte ranges, and expected dimensions, samples and dtype before native decoding. It checks the resulting array again with the registry's baseline input contract. OpenCV `IMREAD_UNCHANGED` preserves the channel order used by the standalone predictor. The endpoint returns structural metadata without performing inference.

The per-file default is 512 KiB and the request limit adds 64 KiB for multipart framing. This application-level cap does not cover upstream buffering, aggregate memory across requests, native decoder isolation, or connection timeouts. The upload flow uses no user-provided filenames for I/O and stores no uploaded MRI files as application artifacts. TIFF structure cannot establish the meaning or order of MRI sequences. See the [README](README.md) for response and error details.

## Segmentation inference and analysis

`POST /api/v1/segmentation/predict` uses the same multipart reader and TIFF validator as validation. A worker thread decodes the upload once and passes the OpenCV array to the registered predictor. Path-based and array-based calls share normalization, model execution under `torch.inference_mode()`, sigmoid, and thresholding. The predictor rejects non-finite logits and scores. The serving pipeline checks the output shape, binary mask values, and score range before building the response. Model failures are logged with the request UUID and the route returns a controlled error.

Admission reserves one of the worker's prediction slots before reading the upload. The default is one slot per process, with immediate 429 and `Retry-After: 1` when full. A shielded job keeps the slot until thread execution finishes even when the request task is cancelled. Decode, model execution, analysis, and artifact encoding run off the event loop. FastAPI serializes the typed response after the slot is released. Validation has its own request flow and the prediction limit applies per worker. Multiple processes each load a model and have separate memory and capacity.

Analysis uses 8-connected foreground components and zero-based pixel coordinates. It reports global mask and score measurements and up to 64 component detail rows, with truncation explicitly indicated. PNG encoding preserves the mask, FLAIR, and overlay pixels. The probability visualization is separately quantized to grayscale uint8. The HTTP response uses base64 JSON and holds transient data only. The [README](README.md) defines the wire contract and [PROGRESS.md](PROGRESS.md) records the local benchmark.

## FE-000 landing

The Vite frontend in `frontend/` serves a standalone editorial landing page and workspace preview. Its anatomy module loads separately on viewport entry and renders generic reference geometry with React Three Fiber and Three.js. ScrollTrigger maps native document progress to camera movement. The page uses a same-origin static poster until the scene is ready and when interactive rendering is unavailable. Landing navigation and content have no FastAPI dependency. See [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) and [anatomy attribution](frontend/public/anatomy/NOTICE.txt).

## FE-001 application routing and API boundary

React Router uses browser history and one shared layout for internal routes. Vite resolves browser refreshes and direct requests to the application entry. Any future static host must provide the same history fallback for application paths and reserve the API prefix. The landing mounts the Neural Awakening field. The Anatomy Explorer reuses the brain viewer with a standalone camera and same-origin assets.

A central fetch client defaults to same-origin `/api/v1`. Vite proxies that prefix in development and preview. Set `VITE_API_BASE_URL` at build time to use a different API base, including its version prefix. Cross-origin requests require a server that permits the frontend origin. Set `NEUROVISION_API_PROXY_TARGET` at Vite startup to change the local upstream.

The internal layout owns one service status check on entry and on manual refresh. Liveness, checkpoint readiness, and registry discovery have distinct state. Only `GET /ready` with HTTP 200 and the expected body establishes baseline readiness. An expected 503 means the API is alive but the model is unavailable. Each request uses an abort signal and finite deadline. Requests are cancelled on layout exit. Validation and prediction use multipart `file` payloads and typed response guards. The client performs no automatic retries. A cancelled prediction fetch ends the browser wait while the backend follows its existing worker rules.

See the [local run and verification commands](DESIGN_SYSTEM.md#run-the-application-with-fastapi).

## FE-002 Neural Rail

The internal shell owns the desktop rail toggle and renders the bottom navigation at mobile widths. Both read the active destination from React Router. The indicators use equal-sized rows or columns, so they can animate by index and follow layout changes without measuring elements. The shell keeps the workspace mounted while visiting internal routes. Leaving for the Observatory ends the shell session. Route entrance motion targets the content container and leaves the service status and rail in place.

## Optional PostgreSQL foundation

DB-001 adds a lifespan-owned SQLAlchemy engine, sessions and explicit Alembic migrations. The engine connects on demand. Liveness, model readiness and transient MRI inference are independent of PostgreSQL. DB-002A through DB-002C introduce core research, imaging and immutable model and run history in revisions 0002 through 0004. DB-002D binds each run to a verified TIFF registration for its project and slice. A successful run commits with its immutable result and all four available, verified PNG references. DB-002D-R1 prevents linked outputs from leaving availability during the publishing transaction, including after an early deferred constraint check. Subsequent transactions may advance artifact retention independently of historical run success. PostgreSQL also holds case-scoped notes and typed append-only audits. The application still serves the approved transient workflow. Persistent execution, private storage access, authentication, grants and RLS are separate work. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

Destructive verification requires the dedicated loopback test role and database. The suite checks the connected database and authenticated role before writing. Shared persistence requires a separate migration owner and explicitly granted runtime roles subject to project authorization policies.

## Proposed identity and security boundary

AUTH-001A proposes a same-origin FastAPI backend for frontend with OIDC login and opaque server-side sessions. Auth0 is the proposed managed issuer, with Keycloak as a self-hosted fallback. External issuer and subject map to internal user UUIDs. PostgreSQL project memberships govern permissions, with application checks and additional row-level security under a restricted runtime role. The proposed public demo uses fixed synthetic inputs or precomputed outputs. Private artifacts and persistent analysis require project authorization and separate storage and worker boundaries. See [AUTH_DESIGN.md](AUTH_DESIGN.md) for the architecture review and release gates.

## Implementation sequence

The local Backend MVP implements liveness, readiness, discovery, upload validation and segmentation with quantitative analysis. CPU and CUDA parity, local HTTP behavior and single-request performance are verified. The frontend checkpoint is approved. DB-002D defines durable storage states and database publication constraints. Future services must verify stored bytes, reconcile partial storage operations, implement persistent worker claims and require project authorization. Deployment still needs portable ML packaging, transport controls, load verification and distribution review.

## FE-002 workspace state and camera framing

The workspace uses the existing fetch client and holds the selected file and results in React memory. One active request owns each state transition. Replacement, removal, cancellation, and unmount abort the browser request, and responses from superseded requests are ignored. A disconnected browser can leave work running until the server job completes. The instrument renders and downloads the returned PNGs, while zoom, pan, opacity, comparison, and component bounds are view state. No persistence is introduced.

The cortical reference camera computes its fit from the asset's vertex sphere and the measured WebGL canvas. Resting and automatic views reserve framing clearance. Explicit zoom and Focus can move inside that clearance.


## Implemented authentication boundary

AUTH-001B adds a same-origin FastAPI BFF behind the versioned authentication routes. OIDC discovery, code exchange and ID-token verification live in a provider adapter. Internal identity binding and PostgreSQL session operations receive only verified issuer and subject. Provider authentication is optional for local inference. Auth routes fail closed when disabled or unavailable. The production environment gates authentication startup until MFA policy approval. Project access control, RLS, security verification and React integration follow in AUTH-001C through AUTH-001F. See [AUTH_DESIGN.md](AUTH_DESIGN.md#auth-001b-authentication-foundation).

AUTH-001C adds a typed application authorization package. Verified sessions produce internal principals, while current PostgreSQL user, membership, role and project state determine each project operation inside its business transaction. Explicit permissions are deny-by-default and resource policies add project lineage, archival, ownership and analysis-state checks. Membership role changes and revocations serialize per project, preserve the last active Owner and append an audit event atomically. No research CRUD route is exposed. AUTH-001D1 verified [isolated database identities and ACLs](AUTH_DESIGN.md#auth-001d1-isolated-role-matrix). Operational grants, transaction context and RLS remain pending for AUTH-001D2.
