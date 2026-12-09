# NeuroVision AI Architecture

## Application boundaries

NeuroVision AI uses a modular monolith for educational and research workflows. The FastAPI backend is the application boundary. A planned React and TypeScript frontend will consume the versioned HTTP API and display segmentation outputs with research-use limitations.

## Backend foundation

The API entry point is `backend.app.main:app`. The application factory accepts explicit settings for isolated tests. Environment configuration is validated when the application is constructed. The API prefix is fixed at `/api/v1`. The health endpoint reports API liveness. FastAPI provides OpenAPI and Swagger UI. The foundation starts independently of ML libraries and artifacts.

## Model integration

The in-memory model registry indexes typed adapters by model ID and owns their loaded instances. The baseline adapter declares immutable metadata and reuses `BrainTumorPredictor`. The FastAPI lifespan loads an optional trusted checkpoint once per worker, checks epoch and threshold, and releases the registry instance on shutdown. The backend still initializes the architecture without ImageNet downloads. The standalone predictor retains its original defaults.

`GET /api/v1/models` describes registered models, including unavailable entries. `GET /api/v1/ready` reads readiness from the baseline entry and returns 503 when it is unloaded. Model initialization errors are logged server-side. Liveness remains independent of model readiness. Future inference should run outside the event loop with concurrency bounded by measured resources.

## MRI upload validation

`POST /api/v1/segmentation/validate` buffers and counts a bounded multipart body before handing it to Starlette's multipart parser. The parser accepts one upload and closes the framework-managed spool after reading, including parser failure paths. The endpoint passes bytes to the reusable TIFF validator on a worker thread. The validator checks the TIFF header, directory, strip layout and byte ranges, and expected dimensions, samples and dtype before native decoding. It checks the resulting array again with the registry's baseline input contract. OpenCV `IMREAD_UNCHANGED` preserves the channel order used by the standalone predictor. The endpoint returns structural metadata without performing inference.

The per-file default is 512 KiB and the request limit adds 64 KiB for multipart framing. This application-level cap does not cover upstream buffering, aggregate memory across requests, native decoder isolation, or connection timeouts. The upload flow uses no user-provided filenames for I/O and stores no uploaded MRI files as application artifacts. TIFF structure cannot establish the meaning or order of MRI sequences. See the [README](README.md) for response and error details.

## FE-000 landing

The Vite frontend in `frontend/` serves a standalone editorial landing page and workspace preview. Its anatomy module loads separately on viewport entry and renders generic reference geometry with React Three Fiber and Three.js. ScrollTrigger maps native document progress to camera movement. The page uses a same-origin static poster until the scene is ready and when interactive rendering is unavailable. Landing navigation and content have no FastAPI dependency. See [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) and [anatomy attribution](frontend/public/anatomy/NOTICE.txt).

## Planned persistence

PostgreSQL will store case and analysis metadata, model versions, and controlled artifact references. Store large MRI images, model checkpoints, and prediction artifacts in separate storage. Introduce migrations and access and retention controls when the persistence phase starts. A public demonstration will use permitted research samples.

## Implementation sequence

The API foundation, model lifecycle, registry, and upload validation are implemented. Deliver segmentation inference next. Add frontend, persistence, and public deployment in separate increments. Benchmark CPU latency, memory, and cold starts before choosing worker counts or hosting. The existing Windows/CUDA research requirements are separate from backend runtime dependencies.
