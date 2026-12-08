# NeuroVision AI Architecture

## Application boundaries

NeuroVision AI uses a modular monolith for educational and research workflows. The FastAPI backend is the application boundary. A planned React and TypeScript frontend will consume the versioned HTTP API and display segmentation outputs with research-use limitations.

## Planned backend foundation

The planned API entry point is `backend.app.main:app`. The application factory will accept explicit settings for isolated tests. Environment configuration will be validated when the application is constructed. The API prefix will be fixed at `/api/v1`. The health endpoint will report API liveness. FastAPI will provide OpenAPI and Swagger UI. The foundation will start independently of ML libraries and artifacts.

## Planned model integration

Each model will have an independent adapter with a documented input contract, preprocessing, output schema, and model version. A model registry will map versioned model identifiers to their adapters and managed lifecycle. The baseline adapter will reuse `BrainTumorPredictor` and preserve the validated input and threshold behavior.

## Planned persistence

PostgreSQL will store case and analysis metadata, model versions, and controlled artifact references. Store large MRI images, model checkpoints, and prediction artifacts in separate storage. Introduce migrations and access and retention controls when the persistence phase starts. A public demonstration will use permitted research samples.

## Implementation sequence

Deliver API foundation, model lifecycle and readiness, then upload validation and segmentation. Add frontend, persistence, and public deployment in separate increments. Benchmark CPU latency, memory, and cold starts before choosing worker counts or hosting. The existing Windows/CUDA research requirements are separate from backend runtime dependencies.
