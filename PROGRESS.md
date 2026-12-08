# NeuroVision AI — Development Progress

## Current Status

Current phase: FastAPI Backend MVP

Next backend increment: continue the Backend MVP roadmap with model registry and MRI upload validation.

The machine learning baseline is implemented, trained, evaluated, and validated for its documented research task.

## Completed Milestones

| Milestone | Status |
|---|---|
| Data exploration | Completed |
| Structural data audit | Completed |
| Patient-level split | Completed |
| Dataset manifest | Completed |
| Custom Dataset | Completed |
| Data augmentation | Completed |
| DataLoader | Completed |
| Model architecture | Completed |
| Loss functions | Completed |
| Evaluation metrics | Completed |
| Training pipeline | Completed |
| Training optimization | Completed |
| Independent test evaluation | Completed |
| Patient-level evaluation | Completed |
| Failure analysis | Completed |
| Inference engine | Completed |
| Inference consistency test | Completed |
| GitHub repository | Completed |
| Context engineering | Completed |
| Backend | BE-001 foundation and BE-002 baseline lifecycle verified |
| Frontend | Not started |
| Database | Not started |
| Public deployment | Not started |
| Additional AI models | Not started |

## Validated Baseline

Model: U-Net with ResNet18 encoder

Experiment: baseline_resnet18_v1

Best checkpoint epoch: 14

| Metric | Value |
|---|---:|
| Validation Dice | 0.883771 |
| Test Micro Dice | 0.836690 |
| Test Macro Dice | 0.828295 |
| Test IoU | 0.7192 |
| Test Precision | 0.8548 |
| Test Recall | 0.8193 |
| Test Accuracy | 0.9956 |

## Latest Verified Test

Inference consistency between standalone prediction and dataset-based evaluation:

- Probability maps match: True
- Maximum probability difference: 0.0
- Binary masks match: True
- Evaluation pixels: 1418
- Inference pixels: 1418
- Sample Dice: 0.9324894515

The inference implementation was pushed to GitHub according to the developer.

## Current Documentation Tasks

- [x] Create documentation files.
- [x] Write AGENTS.md.
- [x] Write PROJECT_CONTEXT.md.
- [x] Complete ARCHITECTURE.md.
- [x] Complete ROADMAP.md.
- [x] Complete PROGRESS.md.
- [x] Complete DECISIONS.md.
- [x] Review documentation against source code.
- [x] Initialize Codex project context.

## Backend Foundation Scope

Task ID: BE-001

Title: Initialize FastAPI Backend Foundation

Scope:

- Inspect the repository.
- Verify existing model and inference interfaces.
- Create a minimal backend package.
- Add FastAPI application entry point.
- Add versioned health endpoint.
- Add environment-based configuration.
- Add backend dependency specification.
- Add basic automated tests.
- Document startup instructions.

Out of scope:

- Modifying trained model behavior.
- Model retraining.
- Database implementation.
- Authentication.
- Frontend implementation.
- Cloud deployment.
- Additional AI models.

Acceptance criteria:

- The FastAPI application starts successfully.
- GET /api/v1/health returns HTTP 200.
- OpenAPI documentation is accessible.
- Automated health endpoint tests pass.
- Existing ML modules remain unchanged.
- No secrets or patient data are committed.
- Implementation results are documented.

## Known Technical Limitations

- The baseline misses some reference-positive slices.
- The model supports dataset-compatible TIFF inputs only.
- External generalization has not been established.
- The model does not classify tumor type or grade.
- Spatial metadata is insufficient for validated physical volume measurements.
- Free hosting feasibility has not been benchmarked.
- The current inference consistency test covers one sample.
- The standalone predictor defaults to ImageNet initialization. The backend adapter was verified against the local checkpoint with outbound socket connections blocked during model loading.
- Portable serving dependencies and CPU latency, RAM/VRAM, and cold-start benchmarks remain pending.

## Development Log

### DOC-001 — Documentation Repair

Completed on 2026-12-08. Restored the roadmap to `ROADMAP.md`, documented the approved application architecture, corrected baseline milestone and inference descriptions, and retained historical evaluation results. Reviewed the documentation diff against the repository audit.

### BE-001 — Initialize FastAPI Backend Foundation

Completed on 2026-12-08. The separate backend package provides validated environment settings, versioned API liveness, and automatic OpenAPI documentation. FastAPI provides the standard HTTP error responses.

- Installed and verified in the isolated Python 3.13.15 environment: FastAPI 0.165.2, Uvicorn 0.56.0, Pydantic 2.14.4, pytest 9.2.0, and HTTPX 0.29.0. `pip check` found no broken requirements.
- `python -B -m pytest -q backend/tests` passed 11 tests, including invalid environment values and startup with ML imports blocked in a directory containing only the backend package. Starlette emitted one deprecation warning about HTTPX with TestClient.
- Uvicorn was started on `127.0.0.1:8000`. PowerShell HTTP checks returned 200 for `/api/v1/health`, `/docs`, and `/openapi.json`. The health response was `{"status":"ok"}`, Swagger UI HTML was served, and the OpenAPI schema contained `GET /api/v1/health`. The verification listener was stopped.
- Reviewed the Git diff and confirmed that the ML modules and root requirements have no changes. The pre-existing evaluation notebook change was preserved.

### BE-002 — Baseline Model Lifecycle and Readiness

Completed on 2026-12-08. FastAPI lifespan optionally loads the trusted local baseline checkpoint once per worker and releases the predictor reference on shutdown. Readiness reports HTTP 200 after loading or HTTP 503 when disabled or unavailable. Liveness stays available on a model load failure.

- The serving adapter initializes the existing model architecture without ImageNet downloads and uses the complete checkpoint. The existing training and standalone prediction defaults, preprocessing, and segmentation threshold behavior are preserved.
- `python -B -m pytest -q backend/tests` passed 16 tests in the isolated backend environment, with the existing Starlette TestClient deprecation warning.
- A separate process with `HF_HUB_OFFLINE=1` and connections blocked in the loader successfully loaded the local best checkpoint on CPU via the real FastAPI lifespan. Health and readiness returned HTTP 200 through TestClient. Epoch 14 and threshold 0.5 matched the baseline, and a synthetic forward returned finite logits of shape `[1, 1, 256, 256]`.
- Model registry, uploads, serving resource benchmarks, and deployment packaging remain pending.

## Development Log Template

### Task ID and Title

Date:

Status:

Files created:

Files modified:

Implementation summary:

Architectural decisions:

Commands executed:

Tests executed:

Actual test results:

Known limitations:

Git commit:

Next recommended task:

## Update Rules

- Update this file after every completed implementation task.
- Record actual results rather than expected results.
- Keep unfinished tasks explicitly marked.
- Do not mark a feature complete without relevant verification.
- Record unresolved blockers.
- Preserve previous development history.
