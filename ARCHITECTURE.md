# NeuroVision AI Architecture

## Application boundaries

NeuroVision AI uses a modular monolith for educational and research workflows. The FastAPI backend is the application boundary. A planned React and TypeScript frontend will consume the versioned HTTP API and display segmentation outputs with research-use limitations.

## Backend foundation

The API entry point is `backend.app.main:app`. The application factory accepts explicit settings for isolated tests. Environment configuration is validated when the application is constructed. The API prefix is fixed at `/api/v1`. The health endpoint reports API liveness. FastAPI provides OpenAPI and Swagger UI. The foundation starts independently of ML libraries and artifacts.

## Model integration

Each model will have an independent adapter with a documented input contract, preprocessing, output schema, and model version. A model registry will map versioned model identifiers to their adapters and managed lifecycle. The baseline adapter reuses `BrainTumorPredictor` and preserve the validated input and threshold behavior.

BE-002 loads an optional server-configured checkpoint once per worker during the FastAPI lifespan. The adapter reuses the predictor and lets checkpoint weights provide the encoder initialization. The standalone predictor still defaults to ImageNet initialization.

`GET /api/v1/ready` reports whether the configured model loaded. With a missing configuration or load failure, readiness returns 503 and API liveness remains available. Model initialization errors are logged server-side. Future inference should run outside the event loop with concurrency bounded by measured resources.

## Planned persistence

PostgreSQL will store case and analysis metadata, model versions, and controlled artifact references. Store large MRI images, model checkpoints, and prediction artifacts in separate storage. Introduce migrations and access and retention controls when the persistence phase starts. A public demonstration will use permitted research samples.

## Implementation sequence

Deliver API foundation, model lifecycle and readiness, then upload validation and segmentation. Add frontend, persistence, and public deployment in separate increments. Benchmark CPU latency, memory, and cold starts before choosing worker counts or hosting. The existing Windows/CUDA research requirements are separate from backend runtime dependencies.
