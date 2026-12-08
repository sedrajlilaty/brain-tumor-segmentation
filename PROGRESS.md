# NeuroVision AI — Development Progress

## Current Status

Current phase: FastAPI Backend MVP

Next backend increment: implement the segmentation inference endpoint after milestone approval.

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
| Backend | BE-001 through BE-003B verified |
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

#### BE-002 prediction regression verification

Completed on 2026-12-08. Compared the standalone predictor using its original ImageNet initialization path with the offline backend adapter. Both loaded the same trusted Baseline V1 best checkpoint at epoch 14 with threshold 0.5. The deterministic selection used validation only: three reference-positive and three reference-negative slices from six distinct patients. No training or tuning was performed.

| Device | Max absolute probability difference, reference-positive | Max absolute probability difference, reference-negative | Predicted positive pixels per class |
|---|---|---|---|
| CPU | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | Positive: 644, 186, 67. Negative: 0, 0, 0. |
| CUDA | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | Positive: 644, 186, 67. Negative: 0, 0, 0. |

Comparisons were performed within each device. Probability maps used absolute tolerance `1e-6` and zero relative tolerance to allow small float32 score differences while enforcing an absolute bound across the sigmoid range. Preprocessed tensors, binary masks, positive-pixel counts, and overlay pixels matched exactly. The training factory and standalone predictor both passed `encoder_weights="imagenet"`; the offline adapter passed `None`.

Three readiness requests per device used one real model load per lifespan. A weak reference confirmed the predictor was released after shutdown. Missing and corrupt checkpoints returned controlled HTTP 503 responses, and liveness remained available on load failure. Offline loading was exercised with Hugging Face offline mode and socket connections blocked inside the adapter's loader.

- Lightweight suite: `python -B -m pytest -q backend/tests` in `.venv-backend` — 16 passed, with the existing Starlette TestClient deprecation warning.
- Artifact-dependent suite: `python -B -m pytest -q -s -rs backend/integration_tests` in the ML environment with the backend packages on `PYTHONPATH`, `HF_HUB_OFFLINE=1`, and `OMP_NUM_THREADS=1` — 4 passed, zero skips. The standalone path used the local ImageNet cache.
- This verification covers the selected local validation slices and local CPU/CUDA runtimes. Cross-device equivalence, broader dataset coverage, and serving resource benchmarks were outside this regression check.

### BE-003A and BE-003B — Model Registry and MRI Upload Validation

Completed on 2026-12-08. The backend now exposes `GET /api/v1/models` and `POST /api/v1/segmentation/validate`. Both endpoints are documented in OpenAPI. The registry owns the baseline instance and keeps model listing and readiness aligned. The upload endpoint validates TIFF structure and decoded content before any future inference use. Added `python-multipart==0.0.34`, `opencv-python==5.1.0.95`, and `numpy==2.5.5` to the backend runtime dependencies.

- Before editing, `python -B -m pytest -q backend/tests` passed 16 tests. After implementation, the lightweight suite passed 35 tests with the existing Starlette TestClient deprecation warning. `python -m pip check` found no broken requirements.
- `python -B -m pytest -q -s -rs --tb=short backend/integration_tests` passed 4 tests with zero skips in the local ML runtime. All six validation images decoded to exactly the same arrays as in the standalone predictor on CPU and CUDA. Within each device the maximum probability difference was 0.0 for every sample, and preprocessed tensors, masks, counts, and overlays matched. The TIFF header audit accepted all 3929 local dataset images and the largest file was 203102 bytes.
- Local Uvicorn with the trusted CPU checkpoint returned HTTP 200 for health, readiness, models, Swagger UI, OpenAPI, and a valid upload. Rejected uploads returned 400 (empty), 413 (too large), 415 (wrong format), and 422 (wrong channel count). The verification server was stopped.
- Live `origin/main` matched the local tracking ref at `9e9f528` and includes the DOC-001, BE-001, and BE-002 commits. The pre-existing evaluation notebook modification was preserved.
- The TIFF profile and application-level resource limits are documented in the README. The next milestone is segmentation inference. Public serving resource benchmarks and transport limits remain pending.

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
