# NeuroVision AI — Development Progress

## Current Status

Current phase: Frontend FE-001

Next frontend increment: application routing and API integration.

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
| Frontend | FE-000 and FE-000R approved and complete |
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

### FE-000 — The Neural Observatory

Implemented on 2026-12-09 in `frontend/`. The Obsidian & Jade landing uses a viewport-loaded cortical viewer and four editorial chapters. Workspace links open an in-page preview. MRI upload, analysis, and backend integration belong to later frontend milestones. [Design specification](DESIGN_SYSTEM.md).

The viewer uses the two Nilearn-distributed FreeSurfer fsaverage5 pial surfaces. The GLB weighs 492,788 bytes for 40,960 triangles. The static WebP weighs 33,538 bytes. The production entry JavaScript and lazy scene JavaScript weigh 204,688 and 1,038,811 bytes before HTTP compression. The mesh and its illustration are distributed with the upstream FreeSurfer agreement and source checksums. [Anatomy credits](frontend/public/anatomy/NOTICE.txt).

TypeScript checking and the Vite production build passed. Playwright in local headless Chrome verified the desktop, tablet, and mobile layouts, keyboard orbit, click-to-focus, reset, touchscreen pinch, fullscreen, spotlight activation, workspace navigation, reduced motion, and a failed mesh request. WebGL-disabled Chrome displayed the static poster.

| Chrome profile | Canvas ready from navigation | Median WebGL frame interval | 95th percentile |
| --- | ---: | ---: | ---: |
| Desktop 1440 × 900 | 1,682 ms | 8.3 ms | 8.7 ms |
| Tablet 820 × 1180 | 871 ms | 8.3 ms | 8.4 ms |
| Mobile 390 × 844 | 889 ms | 8.3 ms | 8.6 ms |
| Desktop with 4× CPU throttle | — | 8.3 ms | 8.4 ms |

The browser check samples 65 intervals between animation frames with WebGL draw submissions. These localhost measurements capture browser scheduling and submission cadence on headless Chrome with an AMD Radeon D3D11 renderer. Tablet and mobile sizes are emulated, and physical device performance, network delivery, and GPU execution time remain unmeasured. The throttled sample stayed at its 1.5 render scale.

Review screenshots and recordings are stored locally.

#### Dependency and license verification

On Node.js 24.20.0 and npm 11.19.0 for Windows, the official registry returned a successful ping. npm generated a version 3 lockfile in an empty directory. Its 201 package records have official registry URLs and SHA-512 integrity values. The browser-only `npm ci --legacy-peer-deps` workflow skips automatic peer installation and includes the platform-specific optional build binaries. The final clean install added 151 packages and reported zero known vulnerabilities. TypeScript, ESLint, Vite, the Playwright production checks, and `npm ls --all` passed from that installation. The production brain submitted WebGL draws at all three test viewport sizes. [Lockfile](frontend/package-lock.json).

npm reports an ESLint 9 deprecation and an esbuild lifecycle policy warning. The platform-specific package supplied the esbuild binary used by the successful build. Vite also reports the size of the lazy scene chunk at approximately 1.04 MB before compression and 295 kB gzip.

The two downloaded Nilearn surfaces matched the recorded SHA-256 values, and the preparation script reproduced the shipped GLB byte for byte. The bundled FreeSurfer license matched the upstream file. The GLB and WebP are labeled as derivatives and carry the asset notice and Part B terms in the distribution. [Anatomy notice](frontend/public/anatomy/NOTICE.txt).

FE-000 visual approval completed on 2026-12-09.

### FE-000R — Premium visual refinement

The opening stages the larger satin-lit fsaverage5 cortex directly on the atmospheric background. Discovery uses a scroll-linked turn and close-up within the desktop sticky stage. Intelligence includes a synthetic slice comparison, and Workspace includes a research concept preview with the same illustration. The existing mesh, poster, and license files ship with the production build. The synthetic assets come from `frontend/verification/prepare-synthetic-slice.py`.

Neural Awakening uses a cached dormant Canvas 2D layer, a seeded graph of curved fibers, proximity highlights, bounded moving pulses, and a local background-click ripple. Touch and reduced-motion profiles show static artwork. The field stops on viewport exit and document hiding, and the existing brain controls stay available.

The baseline and refined production builds were sampled on localhost in headless Chrome on Windows. The samples cover 65 animation-frame intervals that had WebGL draw submissions. They represent browser scheduling and submission cadence. Tablet and mobile profiles are emulated.

| Profile | Ready before | Ready after | Median / p95 before | Median / p95 after |
| --- | ---: | ---: | ---: | ---: |
| Desktop, dormant field | 1,547 ms | 1,488 ms | 8.3 / 8.6 ms | 8.3 / 8.6 ms |
| Desktop, active field | 1,547 ms baseline | 1,488 ms initial load | 8.3 / 8.6 ms baseline | 8.3 / 8.6 ms |
| Tablet | 909 ms | 887 ms | 8.3 / 8.7 ms | 8.3 / 8.7 ms |
| Mobile | 823 ms | 864 ms | 8.3 / 8.6 ms | 8.3 / 8.7 ms |
| 4× desktop CPU throttle | — | — | 8.3 / 8.4 ms | 8.3 / 8.4 ms |

Initial JavaScript went from 203.34 kB to 210.28 kB before compression and from 64.26 kB to 67.09 kB gzip. The lazy scene remains 1,040.63 kB before compression, or 295.26 kB gzip in the refined build. Vite still flags that chunk. The cortical GLB is 492,788 bytes, the fallback WebP is 33,538 bytes, and the two synthetic illustrations total 58,074 bytes.

The lockfile is byte-identical to the accepted FE-000 lockfile. The previous clean install passed with `--legacy-peer-deps`, and an empty isolated directory also installed the same 151 packages with plain `npm ci` using the official tarball cache. npm's dependency inventory reported a valid tree. TypeScript, ESLint, Vite, and the production Playwright checks passed. New verification covers proximity activation, rendered pulse motion, static touch and reduced-motion behavior, offscreen deactivation, and keyboard input on the teaching comparison.

Viewport screenshots and recordings are stored locally. FE-000R visual approval completed on 2026-12-09.

### FE-000R — Tablet responsive layout fix

Tablet portrait stacks the editorial copy above a dedicated brain stage. Tablet landscape uses separate columns for the copy and stage. The full-bleed background continues behind both. Tablet controls have a 44 × 44 CSS pixel minimum, and the tablet layout removes the desktop sticky spacer beneath the stage.

The tablet fit derives from the cortical vertices' centered bounding sphere and the actual canvas aspect ratio. It keeps the default silhouette within the viewport across orbit angles and bounds automatic scroll zoom. Explicit focus and zoom retain a closer view. The responsive overrides apply from above 740 through 1100 CSS pixels.

The Playwright viewport matrix covers 768 × 1024, 820 × 1180, 1024 × 768, 1024 × 1366, 1280 × 800, 1440 × 900 and 390 × 844. The test measures the rendered silhouette against the canvas bounds and arrival text, checks idle framing and horizontal overflow, and exercises tablet touch focus, reset, quarter-turn poses and an in-session portrait-to-landscape resize. Chrome touch emulation covers the target sizes.

`npm.cmd --prefix frontend run lint`, `npm.cmd --prefix frontend run build` (including TypeScript), and `node frontend/verification/check.mjs --tablet-captures` all passed. The existing Vite size warning for the lazy scene remains. The dependency lockfile is byte-identical to the accepted lockfile.

Tablet viewport captures are stored locally. Final tablet visual approval completed on 2026-12-09.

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
