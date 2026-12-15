# NeuroVision AI — Development Progress

## Current Status

FE-000R2, FE-003A and FE-003AR are visually and technically approved. DB-001V live verification is complete on the installed PostgreSQL 17.12 Windows service.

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
| Backend | BE-001 through BE-006 verified locally |
| Frontend | FE-000/FE-000R published. FE-001 and FE-002 verified locally. FE-000R2, FE-003A and FE-003AR are visually and technically approved. |
| Database | DB-001, DB-001V and DB-002A through DB-002C are technically approved. Development PostgreSQL 17.12 is at the DB-002C revision. |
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
- Portable ML serving dependencies and deployment load testing remain pending. Local CPU/CUDA measurements are recorded below.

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

### BE-004 through BE-006 — Local Backend MVP

Completed on 2026-12-08. Prediction reuses the bounded TIFF upload path, the lifespan-owned Baseline V1 instance, and the standalone preprocessing and prediction implementation. The typed response contains four PNG artifacts and pixel-based analysis. The process admits one job by default, responds with 429 when full, and retains a cancelled request's slot until the worker finishes. See the README for exact PowerShell commands and API semantics.

- `python -B -m pytest -q backend/tests` passed 54 tests, with one existing Starlette TestClient deprecation warning. Tests covered request contracts, invalid and oversized inputs, score failures, PNG parity, empty and fragmented masks, capacity exhaustion, cancellation, upload cleanup, and recovery. The isolated backend environment passed `python -m pip check`.
- `python -B -m pytest -q -s -rs --tb=short backend/integration_tests` passed 7 tests with zero skips. On CPU and CUDA, all six deterministic validation slices matched the standalone input arrays, preprocessed tensors, masks, positive-pixel counts, FLAIR and overlay pixels, and quantitative analysis. On each device the six maximum absolute sigmoid-score differences were all 0.0. Predicted positive-pixel counts were 644, 186, and 67 for reference-positive slices and 0, 0, and 0 for reference-negative slices.
- Live Uvicorn on loopback returned 200 for health, readiness, models, validation, prediction, Swagger UI, and OpenAPI. Validation and prediction returned 400, 413, 415, and 422 for representative bad requests. A subsequent prediction succeeded. With the checkpoint unset, readiness and prediction returned 503 while liveness and validation returned 200. Both listeners were stopped.
- No serving dependency changes. The benchmark uses the research environment's existing psutil package. Checkpoint `9e7f31e` records BE-004 through BE-006.

#### Local benchmark measurements

Windows 11 build 26300, AMD Ryzen 5 4600H, NVIDIA GeForce GTX 1650 Ti, Python 3.13.15, PyTorch 2.15.0+cu132 with CUDA runtime 13.2, FastAPI 0.165.2, OpenCV 5.1.0, NumPy 2.5.5, and psutil 7.2.2. The process used one PyTorch intra-op thread (`OMP_NUM_THREADS=1`). Each device used one fresh process, one fixed synthetic TIFF of 196922 bytes, one first request, five warm-ups, and 50 serial warm measurements. Latencies are wall-clock measurements. P95 uses NumPy's linear percentile interpolation. The end-to-end benchmark used the full HTTP API through the in-process TestClient. Local Uvicorn verification covered real loopback HTTP separately.

| Metric | CPU | CUDA |
|---|---:|---:|
| Model cold load (ms) | 2535.493 | 2703.120 |
| First inference (ms) | 244.167 | 246.316 |
| First end-to-end request (ms) | 266.733 | 271.665 |
| Warm inference median / P95 (ms) | 229.902 / 238.203 | 10.342 / 18.356 |
| Warm end-to-end median / P95 (ms) | 241.015 / 248.993 | 22.275 / 34.347 |
| TIFF preflight and decode median / P95 (ms) | 0.516 / 0.630 | 0.505 / 0.710 |
| Response serialization median / P95 (ms) | 0.319 / 0.441 | 0.328 / 0.519 |
| First response bytes | 352562 | 352563 |
| Warm response bytes (min–max) | 352562–352563 | 352561–352563 |
| Process RSS before load / loaded / highest post-warm-request sample (MiB) | 553.78 / 916.46 / 901.63 | 572.38 / 942.73 / 1177.24 |
| Peak PyTorch CUDA allocated / reserved (MiB) | N/A | 89.54 / 118.00 |

RSS includes the interpreter, test client, imported libraries, model, and request work. The RSS values are stage snapshots and can decrease after load. These snapshots provide neither a model-only measurement nor continuous RSS high-water monitoring. CUDA allocator counters exclude driver allocations. Payload size and latency vary with the input and output content. Tests and benchmarks used one local worker. Public transport latency, multi-worker load, and hosting resource limits remain unverified.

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

### FE-001 — Frontend Foundation and Navigation

Completed locally on 2026-12-09. The approved FE-000 and FE-000R landed together at `7dc22f1e665301af1ed40e864e15c5b70899edd4` on `origin/main`. The frontend first appeared in Git as one refined working tree. Verification captures remain local.

- React Router adds five internal pages and a not-found page. The responsive Obsidian and Jade shell displays distinct backend and model status, includes research-use copy, and reserves a viewer and analysis inspector for FE-002. The Anatomy Explorer reuses the reference viewer with manual camera controls.
- The typed fetch client implements liveness, readiness, discovery, validation, and prediction contracts from local FastAPI OpenAPI. Shared status checks have finite deadlines, manual refresh, and cancellation when leaving the shell.
- `npm ci` installed 154 packages. ESLint, TypeScript, and the Vite production build passed. The existing landing Playwright suite and the new application suite passed on Chrome, including direct access, refresh, browser history, keyboard navigation, responsive layout, and offline anatomy. Mobile and tablet coverage uses browser emulation.
- Live CPU FastAPI with the trusted checkpoint returned HTTP 200 for health and readiness. Discovery returned `baseline_resnet18_v1` as ready. Without the checkpoint, health returned 200, readiness returned 503, and discovery returned the baseline as unavailable. The unused upstream produced a 502 through the Vite proxy. Browser interception covered malformed and stalled failure states only.
- A synthetic TIFF succeeded through the typed validation and prediction methods against the local backend. Both methods normalized HTTP 415 from an invalid file. Predicted artifacts were held in memory. The prediction route is present in the local BE-004 through BE-006 changes.
- Four desktop/mobile captures of the shell and workspace are stored locally in `frontend/verification/fe-001/`. The initial JavaScript bundle is 260.66 kB before compression (84.24 kB gzip). Vite continues to flag the lazy brain scene at 1,041.24 kB (295.54 kB gzip) and reports the bundler warning for the router's client directive.

[Local frontend and backend commands](DESIGN_SYSTEM.md#run-the-application-with-fastapi).

### FE-002 · Neural Rail motion

Implemented locally on 2026-12-09. The desktop rail adds cursor-relative Jade illumination, press and hover icon feedback, a shared route indicator, animated collapse, keyboard tooltips, and a hover rotation on the existing mark. The mobile bottom bar uses a shared indicator, touch press feedback, and an accessible More disclosure. Reduced-motion users retain static active, focus, and press states.

The rail follows React Router, including direct links and history. The shell keeps the workspace mounted during internal navigation and animates its visible content wrapper on route changes. There are no new dependencies or backend changes in this increment.

TypeScript and Vite passed through `npm.cmd --prefix frontend run build`. ESLint and the landing regression suite (`npm.cmd --prefix frontend test`) passed. `npm.cmd --prefix frontend run test:application -- --no-artifacts` passed with live FastAPI for model-ready and no-checkpoint configurations, the offline proxy path, and intercepted malformed and stalled responses. `node frontend/verification/rail.mjs --record` passed and saved `frontend/verification/neural-rail.webm`. Chrome decoded the 1280 × 800 recording.

This rail increment used the FE-001 empty viewer to verify sizing and DOM identity across collapse and internal routing. Mobile and tablet coverage used Chrome emulation. The developer subsequently approved the rail's design and motion.

### FE-002 — MRI workspace and bounds-based camera framing

- The approved Neural Rail now opens a functional single-slice workspace. It validates TIFFs and submits explicit predictions to FastAPI. It renders four backend PNGs, supports zoom, pan, reset, fullscreen, comparison and opacity, and reports the returned pixel measurements and component bounds. The workspace keeps state in browser memory while the internal shell is mounted.
- The old camera used fixed home and scroll distances, with viewport-based mesh scaling applied only inside the tablet breakpoint. The scaled asset has a vertex radius of 1.449 scene units. At the old desktop scroll distance of 4.12 units, the 36° vertical field of view contains a centered sphere of radius at most 1.273 units. Narrow aspect ratios constrain the horizontal angle further. The frustum could therefore cut the mesh as the view changed. The new camera fits the actual canvas, preserves the reference asset and fixed model scale, and recomputes on rail and fullscreen resizing.
- The baseline ran on the live FastAPI CPU server with the trusted epoch 14 checkpoint and threshold 0.5. Browser analysis of two authorized validation slices returned 6,949 positive pixels and two components for one slice, and zero positive pixels and zero components for the other. The synthetic cases returned 1,304 positive pixels and zero positive pixels across desktop, tablet, and mobile. Local dataset slices were used without recording their rendered images.
- Visual assets are local under `outputs/fe-002/`. There are ten before and ten after anatomical viewer captures, 30 synthetic workspace captures, a playable 1280 × 900 WebM interaction recording, and canvas framing measurements. The capture suite delays delivery of live inference requests briefly when recording the indeterminate loading state.
- Backend unit tests passed in the lightweight environment (54). Trusted-checkpoint integration tests passed in the research environment (7, including CPU and CUDA parity). An initial combined run failed the isolated startup subprocess because the research interpreter only received the serving packages in its parent process. Running the two suites in their intended environments resolved it.
- The README documents local launch and browser analysis. The design system covers workspace motion and instrumentation. The roadmap reserves Patient Registry and Case Archive for a later phase.

### FE-002R - Application refinement and Neural Analysis Studio

Implemented locally on 2026-12-09. The developer explicitly approved the frontend visual review on 2026-12-09.

- The internal shell uses bundled Geist, a viewport-anchored Neural Rail, compact page headings, and service status in the rail utility area. Mobile retains its bottom navigation and moves service status into the footer. The Observatory retains its approved composition and serif typography.
- The workspace now fits its image stage to the available viewport, with Single, Dual, and Quad views, normalized synchronized zoom and pan, a four-metric summary sourced from the API, a scrollable region inspector, and a PNG export disclosure. A layout change reuses the existing response. The in-memory analysis survives internal navigation.
- Research Lab compares the synthetic original and the hand-defined outline. The luminance histogram and statistics derive from the decoded teaching image. The Neural Monogram is the preferred local preview. The Cortical Lens and Neural Signature can be previewed in the same rail using the `brand` query parameter. Landing, monochrome, and favicon variants are review assets.
- ESLint, TypeScript, and Vite production build passed. The landing, application, Neural Rail, anatomy framing, and studio Playwright suites passed. Vite reported the existing lazy brain-scene size and React Router directive warnings.
- The desktop matrix passed at 1366 x 768, 1440 x 900, and 1920 x 1080 with expanded and collapsed inspectors in all three layouts. Document and workspace scroll dimensions matched their client dimensions. The minimum fitted image heights were 154, 216, and 301 CSS px, respectively. The suite exercised synchronized transforms, Quad fullscreen, local rail and inspector scrolling, resize, keyboard comparison, and a 200% browser-zoom-equivalent CSS viewport. Tablet and mobile were browser-emulated.
- The live workspace suite passed on desktop, tablet, and mobile. Baseline V1 returned 1,304 positive pixels for the synthetic positive slice and zero for the synthetic empty slice on all three profiles. The four PNG downloads matched the response bytes. The suite covered invalid TIFFs, admission capacity, model unavailability, cancellation and stale responses, keyboard controls, navigation state, and reduced motion.
- Commands included `npm.cmd --prefix frontend run lint`, `npm.cmd --prefix frontend run build`, `npm.cmd --prefix frontend test`, `npm.cmd --prefix frontend run test:application -- --no-artifacts`, and `node frontend/verification/<suite>.mjs` for `studio`, `workspace`, `anatomy`, and `rail --record`. Browser integration used the production Vite preview and local FastAPI.
- Review assets are local under `outputs/fe-002r/`. `before/` contains 25 captures, `after/` contains 49 captures and `measurements.json`, and `framing/` contains the cortical framing regression evidence. The capture matrix covers all five internal pages at each requested desktop size, a tablet, and a phone. The workflow and rail WebMs played in Chrome at 1280 x 900 and 1280 x 800, respectively. Review assets use synthetic MRI imagery.
- No backend, model, checkpoint, input processing, threshold, or evaluation notebook changes were made for FE-002R. No commit or push was created.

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

## 2026-12-09 · FE-002R Model Intelligence and About redesign

- Implemented the Model Intelligence observatory and About editorial route. The shared evidence components provide spacing, raised and recessed surfaces, responsive grids, numeric typography, SVG diagrams and charts, focus and press feedback, and reduced-motion-aware entrances. The routes lazy-load together. About uses the existing fsaverage5 WebP and monogram.
- Model Intelligence reads registry status and configuration from the live API. The independent v1 snapshot provides 22 measured epochs, held-out metrics, patient split and mask counts, aggregate failures, and historical serial CPU/CUDA benchmarks. The technical section exposes the MRI channel order and preprocessing contract. Snapshot provenance and regeneration are documented in DESIGN_SYSTEM.md.
- Files include `frontend/src/EvidencePages.tsx`, `EvidenceUI.tsx`, `ModelArchitecture.tsx`, `TrainingChart.tsx`, `baseline-research.v1.json`, `evidence.css`, route wiring in `Pages.tsx` and `main.tsx`, and removal of obsolete page styling from `app.css`. Verification changes include `model-about.mjs`, `export-research.py`, the shared `browser-capture.mjs`, the rail recording wrapper, and the application suite's technical disclosure step.
- Passed `npm.cmd --prefix frontend run lint`, `npm.cmd --prefix frontend run build` including TypeScript, `npm.cmd --prefix frontend test`, and `npm.cmd --prefix frontend run test:application -- --no-artifacts`. The benchmark and evaluation were read from existing artifacts. Re-exported the snapshot with `python frontend/verification/export-research.py` and confirmed identical file hashes.
- Passed `node frontend/verification/model-about.mjs` with the production preview and ready FastAPI. It checks registry success, empty and error states, exact historical results, keyboard architecture controls, hover and keyboard chart inspection, learning-rate disclosure, rail position, responsive overflow and reduced motion. Captures use Chromium at 1440 × 900, an emulated iPad and an emulated Pixel 7. Twelve full-page and viewport captures, two interaction screenshots and a WebM are under `outputs/fe-002r/model-about/`.
- Passed `node frontend/verification/rail.mjs` and the live `node frontend/verification/workspace.mjs` suite with the production preview and CPU baseline. The synthetic positive and empty outputs returned 1,304 and zero positive pixels at all three sizes. Navigation retained analysis state.
- The combined lazy research route bundle measured 7.79 kB JS and 2.79 kB CSS gzip in the Vite build. About loads the existing 33,538-byte cortical WebP. Browser timings for the new routes were not profiled and public transport performance remains unverified. Vite still reports the existing large BrainScene chunk and the React Router module-directive warning.
- Baseline model, checkpoint, training, thresholds, preprocessing, inference contracts and test records were preserved. The frontend visual approval covers this redesign.

#### Approved repository checkpoint

- Backend verification passed with 54 API and unit tests, 7 baseline regression tests including CPU and CUDA, and `pip check`.
- Frontend lint, type checking, production build, and Chrome landing, routing, anatomy, rail, workspace, studio, and Model Intelligence/About verification passed. Verification scripts now wait for the status refresh control and the reduced-motion canvas to settle, and check the current registry status label.
- The frontend build reports a large 3D chunk and a React Router bundler directive warning. The backend suite reports a TestClient deprecation warning. The evaluation notebook remains a local modification.

### DB-001 — Persistence architecture and database foundation

Implemented locally on 2026-12-09 after pushing the approved checkpoint (`9e7f31e`, `6109d11`) to `origin/main`. DB-001 is technically approved.

- Added optional PostgreSQL configuration, one lazy engine per configured process, a request-scoped session dependency, an internal connectivity probe and explicit transaction ownership. The stateless prediction routes use no database connection.
- Added the Alembic revision chain with empty domain metadata, a credential-free environment example, a loopback-only development Compose file and a standalone persistence dependency set. The project backend virtual environment was updated with SQLAlchemy 2.1.10, Alembic 1.20.1 and Psycopg 3.3.10 with its binary wheel. `pip check` passed.
- `pytest -q -rs backend/tests backend/database_tests` reported 73 passed and 3 skipped. This covered validated settings, rejected DSNs, session disposal, connection refusal, and offline migration SQL. The three live PostgreSQL tests cover connectivity, transaction commit/rollback and live migration behavior when a disposable database is provided.
- `alembic -c backend/alembic.ini heads` reported `0001_foundation`. Offline `upgrade head --sql` created and populated `alembic_version`. Offline `downgrade head:base --sql` removed the revision row. PostgreSQL, Docker and an installed WSL environment were unavailable on this Windows host. No SQLite substitute or system software installation was used.
- `pytest -q -rs backend/integration_tests` passed all seven tests, including CPU and CUDA parity, with the database configured and unreachable. Live HTTP liveness and model readiness returned `ok` and `ready` under the same condition.
- `node frontend/verification/application.mjs --no-artifacts` and `node frontend/verification/workspace.mjs --no-artifacts` passed against that live API. Desktop, tablet and mobile returned 1,304 predicted positive pixels for the positive synthetic fixture and zero for the empty synthetic fixture. The Alembic template also generated compilable Python in a temporary directory.
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md) contains the proposed entities and ERD, artifact storage and recovery design, PowerShell setup, and pending decisions on authorization, data retention and scope. Domain tables, protected storage and participant workflows await architectural approval.

### DB-001V - Architecture review and verification status

- Reviewed DB-001 and refined the proposed schema, ERD, project isolation, authorization, imaging hierarchy and artifact lifecycle in DATABASE_DESIGN.md. Recorded the proposed decisions in ADR-020 and kept the live verification milestone open in ROADMAP.md.
- PostgreSQL 17.12 is now installed. The installed Windows service is running and was observed listening on `0.0.0.0:5432`. The developer manually verified administrator access. Secure provisioning and the service-specific checks still require a loopback-only binding, the dedicated databases and roles, and the private passfile.
- Ran `pytest -q -rs backend/tests backend/database_tests` in the backend virtual environment. 73 passed, 0 failed and 3 skipped. The skipped cases are live PostgreSQL connectivity and pool return, commit/rollback and session cleanup, and online upgrade/downgrade. Offline migration SQL and the unavailable-endpoint lifespan test passed. The backend emitted the existing Starlette TestClient deprecation warning.
- Ran `pytest -q -rs backend/integration_tests` through the ML virtual environment with the backend test packages on the import path. All 7 passed with persistence disabled and all 7 passed again with a configured but unreachable loopback endpoint. Both runs included CPU and CUDA parity. No failures or skips. Backend `pip check` passed.
- Verified against an isolated PostgreSQL 17.12 Windows cluster bound to `127.0.0.1:55432` with SCRAM authentication. Both dedicated roles lacked elevated attributes and were denied CONNECT to the other's database. `pip check` passed. The backend and database suite passed all 79 tests, including live connectivity, pool return, commit, rollback, session cleanup, and transactional online migrations.
- Alembic CLI applied `0001_foundation` to the development database and passed `check`. The disposable test database passed upgrade, downgrade to zero revision rows, re-upgrade to `0001_foundation`, and `check`.
- The outage test passed across a real stop and restart of the isolated PostgreSQL process. The same checkpoint-loaded app returned identical health, readiness, validation and prediction responses before, during and after the outage. The database probe produced a controlled failure, then recovered through the original engine with zero checked-out connections. The scratch cluster and its credentials were removed. The remaining service-specific checks are tracked in ROADMAP.md. Domain persistence remains proposed.

#### Installed Windows service verification

- Verified both installed-service logins against PostgreSQL 17.12. Windows showed only `127.0.0.1:5432` listening and libpq required SCRAM-SHA-256. Each dedicated role owned its own database, lacked administrative attributes, and had neither CONNECT nor TEMPORARY on the other database. PUBLIC lacked CONNECT and TEMPORARY on both databases. The private passfile was ignored by Git and had ACL inheritance disabled. The first two fresh connections reported `Asia/Damascus` as the effective time zone.
- Applied `0001_foundation` to development. The disposable test database reached head, returned to base with zero revision rows, and returned to head. Alembic `check` passed in both databases.
- Ran the backend and database suite against the installed service with `pytest -q -rs -p no:cacheprovider --basetemp=<fresh-directory> backend/tests backend/database_tests`: 79 passed. The first full run had seven setup errors caused by Windows ACLs on pytest's default temporary directory. The rerun used a fresh directory. `pip check` passed.
- Ran `pytest -q -s -p no:cacheprovider --basetemp=<fresh-directory> backend/integration_tests` in the ML environment with the outage test enabled: 8 passed. The developer stopped and restarted the Windows service after the test prompts. The original checkpoint-loaded app returned identical health, readiness, validation and prediction responses before, during and after the outage. The probe failed with the controlled database-unavailable error during the outage, recovered through the original engine and pool, and returned all checked-out connections. CPU and CUDA parity passed.
- After restart, independent SCRAM connections confirmed UTC and `0001_foundation` in both databases. The Windows service was restored to Running. DB-001V is closed. Domain work remains subject to its separate review.

#### Initial native PostgreSQL checks

- Confirmed PostgreSQL 17.12 client and server binaries, the running `postgresql-x64-17` service, and acceptance of connections on port 5432. Windows reported wildcard IPv4 and IPv6 listeners. Loopback-only configuration and effective SCRAM rules require the administrator session. The ignored local passfile was absent when checked.
- Hardened the live tests with a dedicated loopback database and role allowlist plus server-side identity checks. Added explicit checkout and return assertions and online re-upgrade verification. Added an opt-in checkpoint-loaded integration test for service outage and recovery, including TIFF validation and stable inference response equality.
- Ran `pytest -q -rs backend/tests backend/database_tests`: 76 passed, 0 failed and 3 skipped pending the test login. Ran `pytest -q -rs backend/integration_tests`: 7 passed, 0 failed and 1 skipped pending coordinated service control. CPU and CUDA each matched the standalone predictor on six validation samples with maximum absolute probability difference 0.0. Both environments passed `pip check`. `git diff --check` passed with Windows line-ending notices. `alembic heads` reported `0001_foundation`; live database revision remains unverified.
- Pending administrator configuration, provisioning and authentication checks, followed by live access-boundary checks, transactions, pool and session cleanup, migrations and recovery. Domain schema decisions remain subject to review before DB-002.

### FE-003A — Research Command Center

Implemented locally on 2026-12-09. Visually and technically approved on 2026-12-10.

- Added `/dashboard` to the Neural Rail and to More on mobile. The dashboard combines a synthetic research overview, 7- and 14-day analysis activity, recent imaging cases and a dated timeline with live system status and shortcuts to Workspace, Model Intelligence, Research Lab and Anatomy Explorer.
- The lazy dashboard bundle uses a typed, read-only research repository with deterministic fixtures and abort-aware loading, empty and retry states. The route reuses the shell's live backend status and preserves the in-memory MRI Workspace across navigation. Future FastAPI research data can use another repository adapter once its contract is defined. Case records are read-only fixture rows pending the separate archive milestone.
- Added `frontend/src/dashboard/` and `frontend/verification/dashboard.mjs`. Updated `frontend/src/main.tsx`, `frontend/src/NeuralRail.tsx`, `frontend/src/AppShell.tsx` and `DESIGN_SYSTEM.md`. Database foundation and PostgreSQL verification changes remain pending in the working tree.
- Passed `npm.cmd --prefix frontend run lint` and `npm.cmd --prefix frontend run build`, including TypeScript. The dashboard added 3.01 kB of JavaScript and 2.27 kB of CSS gzip in its lazy bundle, plus 0.46 kB gzip for shared evidence utilities on a cold dashboard visit. The chart uses HTML and CSS with existing dependencies. Browser performance on physical devices remains unprofiled. Vite reported the existing React Router directive and large BrainScene chunk warnings.
- Passed `node frontend/verification/dashboard.mjs` at 1366 × 768, 1440 × 900 and 1920 × 1080, with emulated iPad and Pixel 7 profiles and an additional 320 px phone viewport. The suite covered document and shell overflow, synthetic labels, live FastAPI ready and unavailable responses, offline proxy behavior, injected repository loading/error/retry/empty states, chart pointer/touch/keyboard controls, reduced motion, shortcut routing and retention of a completed live MRI analysis.
- Passed `node frontend/verification/application.mjs --no-artifacts`, `node frontend/verification/rail.mjs` and `node frontend/verification/workspace.mjs --no-artifacts`. The workspace returned 1,304 positive pixels for the synthetic positive fixture and zero for the empty fixture across desktop, tablet and mobile.
- The first concurrent verification run had a dashboard prediction timeout and a landing reduced-motion screenshot mismatch. The dashboard suite passed when rerun after the workspace suite, and `npm.cmd --prefix frontend test` passed in isolation.
- Review files in `outputs/fe-003a/` include seven PNGs and `command-center.webm`. The interaction recording played in Chrome at 1280 × 800. No commit or push was created.

### FE-000R2 — Landing page composition and responsiveness

Implemented and approved by the developer on 2026-12-09. Visual review is closed.

- Replaced Arrival's stacked viewport minimum and 22 vh top padding with a height budget that accounts for the navbar. Shared the chapter grid, gutters, type scale, spacing, and chapter labels. Retained the live desktop viewer through Discovery and reused its existing reference render in stacked layouts.
- Constrained the synthetic MRI comparison by both axes and preserved the aligned image layers and native range. Promoted the live Workspace action, retained the concept preview, and updated the outdated availability copy to reflect the implemented upload and segmentation workflow. Mobile navigation keeps Anatomy and Research visible.
- At 1280 × 720 the headline top moved from 277 to 236 px, the CTA bottom moved from 640 to 537 px, and the control group ended at 641 px. At 1920 × 1080 the comparison decreased from 660 to 560 px. All five desktop profiles showed the complete first-screen hero and framed brain. The comparison ranged from 432 to 560 px across those profiles.
- `node frontend/verification/landing-composition.mjs` checked five desktop, two tablet, three mobile and two native Chrome zoom profiles. It verified zero horizontal overflow, desktop hero bounds and brain framing, mobile skip and chapter links, comparison keyboard endpoints, and navigation into the workspace. Stacked tablet and phone layouts use normal page scrolling to reach lower controls where needed.
- Before and after screenshots and full DOM rectangles are available in `outputs/fe-000r2/`. The 1280 × 800 WebM played to completion in Chrome at 6.87 seconds. Capture verification used desktop Chrome with software WebGL and touch emulation. Physical-device performance remains unmeasured.
- ESLint, TypeScript and the production build passed. Vite reported the existing React Router directive and large BrainScene chunk warnings.
- The existing landing, application, Anatomy, Neural Rail, Workspace, Studio, Model and About, and Dashboard browser suites passed. Supplemental browser checks passed for mouse drag, modifier-wheel zoom, native wheel scrolling, and two-finger pinch. Workspace returned 1,304 positive pixels for the synthetic positive fixture and zero for the empty fixture on desktop, tablet and mobile.
- The initial Anatomy regression run refreshed four ignored screenshots in the older `outputs/fe-002r/framing/` directory. Those views were recreated from the earlier source. The regression rerun wrote its captures under `outputs/fe-000r2/regression/`.

### FE-003AR — Research Command Center visual refinement

Implemented locally on 2026-12-09. Visually and technically approved on 2026-12-10.

- Refined the synthetic metric strip, interactive activity chart, live model panel, workflow links, recent imaging cases and research timeline. The existing research fixtures remain the source of the totals and event details. The case rows reuse the approved illustrative synthetic MRI and stay read-only.
- The model panel reads the existing registry input contract and service readiness. It links to historical model evidence in Model Intelligence. The registry response has no execution-device field. The Neural Rail, typed repository, pending landing and database work, API contracts and validated inference path were preserved.
- The production build reports 3.50 kB JavaScript and 3.09 kB CSS gzip for the lazy dashboard, compared with 3.01 kB and 2.27 kB at FE-003A. The shared illustrative WebP is 29,240 bytes and is lazy-loaded by the case rows. Physical-device performance remains unmeasured.
- The concurrent dashboard prediction returned HTTP 200 in 736 ms, and the landing reduced-motion screenshot comparison passed. A separate controlled prediction probe returned HTTP 200 in 395 ms, HTTP 429 in 4 ms with the admission slot held, and HTTP 200 in 449 ms after release. Shared API capacity can produce an immediate rejection during overlap. The prior prediction timeout and screenshot mismatch were not reproduced, and their exact causes remain unconfirmed. No timeout or screenshot baseline changes were made.
- FE-003A screenshots are preserved under `outputs/fe-003ar/before/`. Updated desktop, tablet and mobile screenshots and the interaction recording are written under `outputs/fe-003ar/after/`.
- TypeScript, ESLint and the production build passed. The landing, application and Neural Rail suites passed. Workspace passed in isolation after the concurrent cancellation check timed out. The isolated run confirmed cancellation and stale-result protection and produced 1,304 positive pixels for the positive fixture and zero for the empty fixture on desktop, tablet and mobile.
- The final dashboard suite passed at 1280 × 720, 1366 × 768, 1440 × 900 and 1920 × 1080, plus emulated iPad, Pixel 7 and a 320 px phone. It verified the first viewport, chart range and input controls, data source labels, live ready/unavailable/offline states, repository fallbacks, shortcut navigation and completed MRI analysis retention. The final live prediction returned HTTP 200 in 477 ms. Chrome played the 1280 × 800 WebM to completion in 6.82 seconds.

- GIT-004 sequential verification passed TypeScript, ESLint, the production build, and Chrome application, Neural Rail, Workspace and Dashboard checks.

### DB-002A — Core research ownership

Implemented on 2026-12-09 and technically approved.

- Added typed SQLAlchemy models and migration `0002_research_domain` for users, projects, memberships and synthetic participants. PostgreSQL enforces project and user references, restrictive parent deletion, allowed roles and lifecycle fields, membership uniqueness and project-scoped pseudonym uniqueness.
- `pytest -q -rs -p no:cacheprovider --basetemp=<fresh-directory> backend/tests backend/database_tests` passed 83 tests in the backend environment with zero failures and skips. The suite verified upgrade from foundation, downgrade to foundation and base, re-upgrade, Alembic consistency, UUIDs, UTC, lifecycle constraints, rollback, pool return and overlapping duplicate inserts in the dedicated test database. The existing Starlette TestClient deprecation warning appeared.
- Applied `alembic -c backend/alembic.ini upgrade head` to development after the test suite passed. `current` reported `0002_research_domain` and `check` found no pending operations. All four development tables contained zero rows. Both native PostgreSQL 17.12 logins reported UTC and lacked superuser and BYPASSRLS.
- `pytest -q -s -rs -p no:cacheprovider --basetemp=<fresh-directory> backend/integration_tests` passed all eight tests in the ML environment, including real stop and restart of a temporary loopback PostgreSQL process. CPU and CUDA each matched the standalone predictor on six validation samples with a maximum absolute difference of 0.0. During the outage the same checkpoint-loaded API returned identical stable health, readiness, TIFF validation and segmentation results, and its original pool recovered.
- The first combined run reported 89 passed, one failure and one skip. The startup subprocess clears `PYTHONPATH` and could not import FastAPI from the ML environment, and the outage test was opt-in. The environment-specific runs above resolved both and used fresh writable pytest directories.
- DB-001/001V checkpoint paths are `.gitignore` (database example exception), `backend/.env.database.example`, `backend/alembic.ini`, `backend/requirements-db.txt`, `compose.db.yaml`, `backend/app/main.py`, `backend/app/database/{__init__,settings,session}.py`, `backend/migrations/{env.py,script.py.mako,versions/0001_foundation.py}`, `backend/database_tests/{test_database,test_postgres}.py`, and the outage test and its imports in `backend/integration_tests/test_baseline_regression.py`. Include the pre-DB-002A persistence design, architecture and roadmap hunks, ADR-019/020, and the DB-001/001V progress sections. Use the foundation versions of shared files from before DB-002A and select database-only documentation hunks. Keep the frontend, notebook and local verification material outside that checkpoint. The index is untouched.
- Review the identity provider, lifecycle semantics, owner-lock protocol, RLS and worker privileges before participant APIs. DB-002B proposes the case, study, series and slice hierarchy with composite project-scoped foreign keys.

## 2026-12-10 DB-002B imaging hierarchy

- Added the SQLAlchemy case, study, series and slice models and Alembic revision `0003_imaging_domain`. The revision adds four tables and the participant composite target key. Synthetic PostgreSQL tests cover ownership at each parent link, identifier uniqueness, UUIDv4 and UTC timestamps, archival, restrictive deletes, ordered slices, negative dimensions and indices, rollback, duplicate insertion under contention and pool return.
- Both local databases reported PostgreSQL 17.12 (`170012`) and UTC. In `neurovision_test`, upgrade, downgrade and re-upgrade preserved the seeded rows in all four core tables and passed Alembic metadata checks. The migration tests use isolated schemas with a guarded database and role. The forward migration then succeeded on `neurovision_dev`. Alembic reported `0003_imaging_domain (head)` and no pending upgrade operations. All eight development domain tables contained zero rows.
- Backend and database suites had 108 passes, zero failures and zero skips. The existing Starlette TestClient deprecation warning appeared. The ML suite had seven passes, zero failures and one skip for the opt-in PostgreSQL service outage test. CPU and CUDA each matched the standalone predictor on six validation slices with a maximum absolute probability difference of 0.0. The database-unavailable backend test ran with liveness and readiness checks.
- Run startup and database tests in `.venv-backend`. The isolated startup subprocess clears `PYTHONPATH` and needs FastAPI installed in the interpreter's own environment. Run trusted-checkpoint integration tests in `.venv` with backend site-packages on `PYTHONPATH`. The existing checkpoint and validation manifest are required for parity, and the CUDA case needs a working CUDA runtime.

### Verification commands

Set the existing `PGPASSFILE`, `NEUROVISION_TEST_DATABASE_URL` and development `NEUROVISION_DATABASE_URL` per the local setup in [DATABASE_DESIGN.md](DATABASE_DESIGN.md). Use a fresh writable pytest path on every run.

```powershell
.venv-backend/Scripts/python -B -m pytest -q -rs -p no:cacheprovider --basetemp="outputs/pytest-db002b-$([guid]::NewGuid().ToString('N'))" backend/tests backend/database_tests
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
.venv/Scripts/python -B -m pytest -q -s -rs -p no:cacheprovider --basetemp="outputs/pytest-db002b-ml-$([guid]::NewGuid().ToString('N'))" backend/integration_tests
.venv-backend/Scripts/python -m alembic -c backend/alembic.ini upgrade 0003_imaging_domain
.venv-backend/Scripts/python -m alembic -c backend/alembic.ini current
.venv-backend/Scripts/python -m alembic -c backend/alembic.ini check
```

Review the imaging schema before DB-002C. Proposed scope includes immutable model versions and slice input identity, project-scoped historical runs, idempotency, transactional result publication and a versioned metrics schema. Review how durable input provenance will depend on private artifacts. Identity provider, runtime and worker role grants, RLS, retention and authorized purge remain open.

## 2026-12-10 DB-002C immutable model versions and analysis history

- Added `ModelVersion`, `AnalysisRun` and `AnalysisResult` in revision `0004_analysis_domain`, following `0003_imaging_domain`. The catalog builder uses baseline registry metadata and hashes supplied trusted checkpoint bytes. The migration seeds no catalog entries. The run records its project, slice, model version, requesting user, selected device and expected result schema.
- PostgreSQL rejects cross-project slice references, invalid lifecycle and time combinations, run identity rewrites, and updates, deletions or truncation of published history. A unique result FK binds publication to a successful run with the matching schema. A deferred constraint rejects success without a result at commit. Result metrics preserve percentage, pixel, score and millisecond units. Component JSONB has a 64-entry cap, exact numeric fields, and geometry and aggregate checks.
- The PostgreSQL 17.12 disposable suite verified direct SQL mutation rejection, duplicate publication and terminal-state contention on overlapping transactions, transaction rollback, pool return, round trips and preservation of seeded rows in all eight existing domain tables. `alembic check` matched metadata. The separately guarded development upgrade ran forward from `0003_imaging_domain` after the disposable suite passed. PostgreSQL reported UTC, `0004_analysis_domain (head)`, no pending upgrade operations and zero rows in all 11 domain tables after commit.
- Backend and database suites reported 160 passed, zero failures and zero skips with the existing Starlette TestClient deprecation warning. The ML integration suite reported seven passed and one skipped, with zero failures. CPU and CUDA each matched the standalone predictor on six validation slices with maximum absolute probability difference 0.0. The coordinated service-stop outage case was skipped. The backend connection-refusal case ran. Frontend TypeScript type checking passed.
- Reproducibility remains incomplete until an immutable private input artifact revision and digest bind to each run. DB-002C is technically approved. The proposed next increment covers private artifact identity and promotion and reconciliation design. Tracked decisions include identity binding, runtime and worker roles, RLS, offboarding, retention and audited purge, plus the service protocols for claims, fencing, idempotency and authorization.

### Verification commands

Use the protected passfile and guarded development and test targets from [DATABASE_DESIGN.md](DATABASE_DESIGN.md). Local commands used the repository's backend and ML Python environments and fresh writable pytest paths.

```powershell
.venv-backend/Scripts/python -B -m pytest -q -rs -p no:cacheprovider --basetemp="outputs/pytest-db002c-$([guid]::NewGuid().ToString('N'))" backend/tests backend/database_tests
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
.venv/Scripts/python -B -m pytest -q -s -rs -p no:cacheprovider --basetemp="outputs/pytest-db002c-ml-$([guid]::NewGuid().ToString('N'))" backend/integration_tests
npm.cmd --prefix frontend run typecheck
```

The forward migration used Alembic's `upgrade(config, "0004_analysis_domain")` with a transaction-bound connection after asserting the development database, roles, version, timezone, initial revision and row counts. `current` and `check` ran after commit.

## 2026-12-10 SEC-001 credential audit remediation

- Replaced the PostgreSQL example password placeholder with the documented passwordless URL and protected `PGPASSFILE` authentication. The database configuration tests retain a synthetic encoded password on a reserved `.invalid` hostname for parsing and redaction coverage. The connection-refusal test uses a separate passwordless loopback URL.
- Backend and configuration unit tests passed 73 checks. The initial sandboxed live run could not use the protected passfile. With approved access, the guarded PostgreSQL and backend suite passed 160 checks. Development reported `0004_analysis_domain`, with no Alembic metadata differences. Read-only catalog inspection confirmed the lifecycle and immutability triggers, the initially deferred publication constraint trigger, and the component validation constraint.
- The private passfile remains ignored and untracked. The evaluation notebook SHA-256 and unrelated database and frontend files matched their pre-remediation hashes. The Git index remained empty.
- The baseline ML integration suite passed seven checks outside the sandbox and skipped the opt-in PostgreSQL outage test. The initial sandboxed attempt failed at collection when Windows Application Control blocked the existing PyTorch DLL.

## 2026-12-10 DB-002D private artifacts, research notes and audit

- GIT-003 was published through `28386feecbbf1241aa37d6561549588e9bd3aa11`, following the database checkpoint at `d7eeeb85651c95dc83c61017f2fa7c1e7d754847`. GIT-004 subsequently published the approved FE-003A/003AR dashboard at `8a8312df6014cbb9a964fe4b412cb3847419fc9b`, the local and origin/main starting point for DB-002D.
- Added `0005_artifacts_notes_audit` for private artifact registrations, immutable run input provenance, four required result output links, archival research notes and typed append-only audit events. The artifact row doubles as durable lifecycle state for future storage reconciliation. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md) for state transitions, publication, recovery and remaining policy gates.
- The guarded PostgreSQL 17.12 test suite passed 180 checks with one existing Starlette TestClient deprecation warning. Direct SQL exercised invalid metadata, ownership, lifecycle, immutable history and publication, including overlapping transactions, rollback, legacy revision rejection and connection cleanup. Catalog inspection verified both enabled, initially deferred publication constraint triggers.
- The guarded forward-only development migration advanced `neurovision_dev` from `0004_analysis_domain` to `0005_artifacts_notes_audit (head)` after isolated verification. Alembic found no pending operations. All 15 development domain tables reported zero rows. The revision rejects upgrades with legacy analysis runs and downgrades with DB-002D history.
- Baseline integration passed seven tests using the ML interpreter and existing backend test packages. One opt-in outage test was skipped. CPU and CUDA each matched standalone inference across six validation fixtures with maximum absolute probability difference of 0.0. The first ML command found pytest absent from the research environment. The successful run appended the existing backend packages without installing dependencies.
- Both Python environments passed `pip check`. Git whitespace review passed. Both notebooks matched the supplied SHA-256 hashes. The frontend tree matched the Git baseline and the pre-existing progress hunks were retained.

### DB-002D verification commands

Set `PGPASSFILE` to the protected libpq passfile and use the dedicated loopback database URLs documented in [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

```powershell
.venv-backend/Scripts/python -B -m pytest -q -rs -p no:cacheprovider --basetemp="outputs/pytest-db002d-$([guid]::NewGuid().ToString('N'))" backend/tests backend/database_tests
$env:HF_HUB_OFFLINE = '1'
.venv/Scripts/python -B -c "import sys; sys.path.append('.venv-backend/Lib/site-packages'); import pytest; sys.exit(pytest.main(sys.argv[1:]))" -q -s -rs -p no:cacheprovider --basetemp="outputs/pytest-db002d-ml-$([guid]::NewGuid().ToString('N'))" backend/integration_tests
.venv-backend/Scripts/python -B -m pip check
.venv/Scripts/python -B -m pip check
git diff --check
```

The development upgrade used Alembic's `upgrade(config, "0005_artifacts_notes_audit")` with a transaction-bound connection after asserting the database, both roles, server version, timezone and prior revision. `check`, row counts and deferred trigger inspection ran before commit. `current` confirmed the head after commit.

### DB-002D Git checkpoint manifest

Approved checkpoint message `feat(db): bind private artifacts and enforce publication integrity`.

- `backend/app/database/models.py`, `backend/migrations/versions/0005_artifacts_notes_audit.py` and `backend/migrations/versions/0006_publication_integrity.py`.
- `backend/database_tests/test_analysis_domain.py`, `backend/database_tests/test_database.py`, `backend/database_tests/test_postgres.py` and `backend/database_tests/test_publication_integrity.py`.
- DB-002D hunks in `ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `DECISIONS.md` and `ROADMAP.md`, plus the DB-002D, DB-002D-R1 and GIT-005R sections of `PROGRESS.md`.

Keep the earlier uncommitted checkpoint manifest and SEC-001 notebook audit hunks, both notebooks and all frontend material outside this checkpoint.

The redacted scan found zero sensitive-pattern matches in the DB-002D changes. The private passfile remains ignored.

## 2026-12-10 DB-002D-R1 publication integrity correction

- GIT-005 stopped before staging. Revision 0005 allowed a successful run to commit with four output links but only three available outputs when the transaction forced the output constraint immediate and then requested deletion of a linked output.
- Added forward migration `0006_publication_integrity`. It leaves 0005 intact, preserves deferred completeness checks, stamps each new result with its top-level PostgreSQL transaction ID, and prevents linked outputs from leaving availability in their own publication transaction. Later transactions may advance retention while keeping historical links. Legacy histories with unavailable outputs stop migration for review.
- The isolated PostgreSQL 17.12 suite passed 192 tests with the existing Starlette TestClient deprecation warning. Before the correction, the exact regression failed because no integrity error was raised. The test matrix confirmed the invalid commit at 0005 and rejection at 0006. It also verified named and ALL IMMEDIATE, switching back to deferred mode, alternative ordering, savepoint rollback and release, both concurrent lock orderings, later deletion, immutable history, compatible forward upgrade, guarded refusal of ambiguous legacy rows, and a fresh six-revision chain.
- After isolated verification, the development database advanced forward from 0005 to `0006_publication_integrity (head)`. Alembic found no schema differences. Both existing publication constraint triggers are enabled and initially deferred. Both new triggers are enabled and immediate. All 15 development domain tables remain empty.
- The existing ML verification command passed seven tests and skipped the opt-in outage test. The research interpreter used the existing backend pytest and API dependencies via the documented path append. CPU and CUDA each matched standalone inference on all six validation fixtures with maximum absolute probability difference 0.0.
- Both Python environments passed pip check. Git whitespace and redacted sensitive-file checks passed. Frontend content and both notebook hashes matched their approved baselines. The index was empty at the end of DB-002D-R1 verification, pending the GIT-005R architecture review.

Use the test commands above with fresh DB-002D-R1 temporary directories. The development correction used Alembic's transaction-bound `upgrade(config, "0006_publication_integrity")` after asserting the database and roles, 0005 revision and empty tables. Metadata, catalog and row counts were checked before commit. A new connection confirmed the revision and empty tables after commit.

## 2026-12-10 GIT-005R checkpoint verification

- Final review accepted 0005 and its forward correction 0006 as one checkpoint. Database assignment overrides supplied publication markers. The existing immutable-result trigger blocks updates to the marker. The top-level ID remains stable across savepoints. The independent lifecycle trigger covers early deferred checks, and the output link takes a shared artifact row lock to serialize competing lifecycle writes.
- PostgreSQL 17.12 development verification was read-only. The database remains at the single head `0006_publication_integrity`, all 15 domain tables are empty, and Alembic reported no pending schema differences. The two publication constraint triggers remain enabled and initially deferred, and the two correction triggers are enabled and immediate.
- The backend and live database suite passed all 192 tests, with one existing Starlette TestClient deprecation warning. It reproduced the invalid 0005 commit, verified rejection at 0006, exercised both concurrency orderings and later retention, and checked compatible and ambiguous legacy history.
- Baseline integration passed seven tests, with the coordinated PostgreSQL outage test skipped. CPU and CUDA each matched standalone probabilities exactly across six validation fixtures. Both Python environments passed `pip check`.
- Production deployment requires the mandatory backup and restore verification gate in DATABASE_DESIGN.md. Logical restore safety remains unverified.

## 2026-12-11 AUTH-001A identity and security architecture

- Drafted [AUTH_DESIGN.md](AUTH_DESIGN.md) for review. The proposed design uses Auth0 with a Keycloak fallback, same-origin FastAPI sessions, PostgreSQL membership authorization, transaction-local RLS context, and claim-scoped private artifact and worker access.
- Confirmed source HEAD at GIT-005R and inspected the registered routes, frontend API boundary, database models, pooling, migrations and tests. The recorded 192 backend/database and seven baseline integration results are historical. This milestone performed documentation and Git diff checks.
- Open review items include provider terms, enrollment and MFA, lifecycle and visibility rules, session and artifact revocation, and owner recovery. Logical restore safety and future restricted-role behavior remain unverified. AUTH-001B awaits explicit approval.


## 2026-12-11 AUTH-001B authentication foundation

- Confirmed the repository base at `4a6027c724a3416a05da2f8d4e88422dd0678c1f`. Narrowly scoped execution approval let libpq use the existing protected passfile and confirm both dedicated PostgreSQL connections and their server-side identities. The development revision was `0006_publication_integrity`. No credentials or passfile contents were printed. The full preflight suite passed all 192 tests.
- Added the Authlib and joserfc OIDC adapter, versioned FastAPI authentication routes, pre-provisioned issuer and subject bindings, one-use authorization transactions, and PostgreSQL-backed opaque sessions. The browser uses host-only cookies and exact-origin, session-bound CSRF checks. See [AUTH_DESIGN.md](AUTH_DESIGN.md#auth-001b-authentication-foundation).
- Pinned the compatible auth packages from official PyPI in `backend/requirements-auth.txt` and connected the development requirements to that file. Backend and ML `pip check` passed. The two test-client and transport warnings concern HTTPX deprecation.
- Ran `pytest -q -rs --tb=short backend/tests backend/database_tests` with the dedicated PostgreSQL test database. All 221 tests passed. The tests verified the 0006-to-0007 migration, fresh migration chain, schema parity, and continued publication integrity. Ran `pytest -q -rs --tb=short backend/integration_tests` using the ML runtime and backend test packages. Seven tests passed and the coordinated outage test was skipped as requested.
- Applied `0007_authentication_foundation` to `neurovision_dev` after isolated verification. Alembic metadata matched. A separate connection verified the new revision, all four publication triggers and empty auth tables. The migration did not seed any users or bindings.
- Verified `git diff --check`, the redacted sensitive-file audit, the tracked frontend diff, and both preflight notebook SHA-256 hashes. The credential-pattern audit identified only a pre-existing synthetic fixture on a reserved `.invalid` domain. Both tracked notebooks retained their preflight contents.
- Auth0 Free is approved for development. Live Auth0 configuration and verification are pending technical and security review. Production remains gated on the approved MFA policy, restricted runtime roles, AUTH-001C through AUTH-001F release requirements, and the mandatory publication backup and restore exercise. The existing anonymous inference workflow remains a local development exception.

## 2026-12-11 AUTH-001BV authentication security review

- Bounded OIDC discovery, JWKS and token response reads to 64 KiB with identity content encoding. The token exchange uses Authlib client authentication with an explicitly streamed Authorization Code request. Callback middleware strips query strings from the server scope and rejects trailing-slash aliases without redirecting.
- Scoped browser-binding cookies to individual five-minute authorization states. Consuming one state clears its cookie on both success and failure. Added bounded, indexed expiry pruning with locked rows skipped. Session revocation remains local to the presented session.
- Verified mandatory claims, concurrent JWKS cache misses, malformed and oversized callbacks, browser-binding mismatch, overlapping login attempts, cross-origin session headers and cross-session CSRF rejection. PostgreSQL coverage also exercises one-time concurrent consumption, sampled activity versus logout, disabled accounts, and rollback on a failed replacement session.
- `pytest -q -rs --tb=short -p no:cacheprovider backend/tests backend/database_tests` passed 230 tests against the dedicated PostgreSQL test database. The ML integration suite passed seven and skipped the opt-in PostgreSQL service outage exercise. Both environments passed `pip check`. Starlette and Authlib emitted their existing HTTPX deprecation warnings.
- Alembic `heads`, `current` and `check` confirmed `0007_authentication_foundation` and no schema drift. Read-only catalog checks confirmed 18 tables, the authentication constraints, and four enabled publication triggers with the expected two initially deferred constraints. No development migration was necessary.
- Preserved both notebook hashes, the frontend, baseline model contract and protected passfile. [Private Auth0 Free development verification](AUTH_DESIGN.md#private-auth0-free-development-verification) is ready for operator use. Live tenant verification, developer review and the existing production gates remain open.

## 2026-12-11 AUTH-001BV live development verification

- Public OIDC discovery confirmed the exact issuer and advertised `client_secret_basic`. Verified the dedicated development and test PostgreSQL logins through the protected passfile. Confirmed development revision `0007_authentication_foundation` and no pending Alembic schema operations.
- Provisioned the approved email-verified Auth0 database identity in one parameterized transaction. Confirmed the active internal identity and exact issuer-subject binding with zero project memberships. A read-only session query established a zero-row baseline for this identity.
- Ran `pytest -q -rs --tb=short -p no:cacheprovider backend/tests backend/database_tests` with a fresh temporary directory. All 230 passed on the dedicated PostgreSQL test database. Two existing HTTPX deprecation warnings appeared. The first sandboxed attempt could not use the protected passfile. The approved rerun let libpq use the passfile directly.
- Baseline integration passed seven tests using the ML interpreter with backend test packages. The opt-in coordinated PostgreSQL outage exercise was skipped. Both Python environments passed `pip check`.
- Live browser results and PostgreSQL evidence of session issuance and revocation are pending. Developer review must approve the live verification before AUTH-001C starts. Production MFA and all existing production gates remain mandatory.

## 2026-12-11 AUTH-001BV live session evidence

- The developer confirmed successful Universal Login, a 200 session response with the expected user, future expiry and no-store, a 403 for logout without CSRF with the session still usable, and a 200 for authorized logout followed by 401 on the session endpoint.
- The loopback backend returned 400 `invalid_request` for a synthetic query on the login route and 400 `invalid_response` for a callback without query parameters. The login route rejects any nonempty raw query before starting an authorization transaction. The original query contents and how they reached the login route are unknown. Live callback replay verification remains pending.
- Read-only PostgreSQL queries found one development identity and two session rows. Issuance occurred at 18:53:20 and 18:56:41 UTC. The sole recorded revocation was at 18:55:49 UTC, before the second session was issued. One session was unrevoked and within its absolute expiry at query time.
- The focused OIDC suite passed 28 tests with two existing dependency deprecation warnings. AUTH-001C remains gated on callback replay verification and developer review.

## 2026-12-11 AUTH-001BV callback replay follow-up

- The developer reported that a fresh Auth0 login reached consent and established an authenticated local session for the expected internal user. Reopening the exact completed callback returned `invalid_response`, and the session remained authenticated. The replay HTTP status was not recorded.
- A session-bound CSRF token was disclosed during testing. The operator was given the existing same-origin logout procedure, which reads the token in memory and prints only HTTP statuses.
- At 19:16:31 UTC, a read-only PostgreSQL snapshot for the sole provisioned identity found three session rows. Two had persisted revocations. The newest row, issued at 18:59:51 UTC, was unrevoked and within its absolute expiry. This snapshot preceded confirmation of incident logout and cannot establish the session count immediately before or after the earlier replay.
- The controlled live callback sequence still requires captured HTTP statuses, PostgreSQL snapshots bracketing the replay, and confirmation of final persisted logout.

## 2026-12-11 AUTH-001BV exposed session follow-up

- After restarting the backend, the developer received HTTP 401 on the original browser's session check. The logout helper exited before its POST. No fresh login was initiated.
- At 19:34:54 UTC, a repeatable-read, read-only PostgreSQL snapshot found one binding, one bound user, three session rows, two persisted revocations and zero unrevoked sessions within both the absolute expiry and maximum idle window. The newest row, issued at 18:59:51 UTC, last showed activity at 19:01:02 UTC. It had passed the 30-minute maximum idle window and still had a null revocation timestamp. This snapshot is the pre-login baseline until any approved revocation write or fresh login.
- The expired row remains unusable under the current session policy. A targeted administrative revocation would persist the incident disposition. It requires developer approval and an exact one-row match against the observed identity and lifecycle timestamps. No database changes were made.

## 2026-12-12 AUTH-001BV controlled live callback verification

- The original browser session associated with the disclosed CSRF value returned 401 and could not perform the application logout. A repeatable-read snapshot confirmed that its recorded row was expired by the idle policy, was the newest session, and remained the only unrevoked row. Under the developer-approved incident procedure, a serializable administrative update matched the exact issuance and activity timestamps, required no newer session, updated exactly one row, and persisted revocation. The post-update baseline contained three revoked rows, no unrevoked rows and no usable session.
- A browser attempt consumed its authorization transaction without issuing a session. Redacted diagnostics confirmed that the sole binding and user remained active and eligible. A separate clean request proved that the exact login endpoint returned 303 and left one unused transaction. No authentication behavior changed; the unused transaction was allowed to expire.
- A fresh private-browser run then recorded the complete controlled sequence: the clean login returned 303, the original backend callback returned 303, and the session endpoint returned 200. The pre-replay PostgreSQL snapshot contained exactly one newly issued, unrevoked and usable session. Existing bounded issuance pruning removed the three older rows after their absolute expiry.
- Reopening the exact completed callback returned 400. The established session remained authenticated with 200. A repeatable-read post-replay snapshot retained the same single issuance timestamp and showed zero additional sessions.
- The existing same-origin, session-bound CSRF logout returned 200, and the subsequent session request returned 401. The final read-only snapshot found the controlled session revoked, zero unrevoked or usable sessions and no later issuance. No authorization code, state, token, cookie, credential, session digest or identity value was recorded in project documentation.
- The focused OIDC suite passed 28 tests with the two existing HTTPX deprecation warnings. AUTH-001BV is technically verified for the development Auth0 tenant. GIT-006 may prepare the reviewed checkpoint, but no commit or push is authorized and AUTH-001C still requires explicit developer approval. Production remains blocked on approved MFA and the documented AUTH-001C through AUTH-001F, restricted-role, deployment and backup/restore gates.

## 2026-12-12 GIT-006 authentication checkpoint preparation

- Confirmed `main` at `4a6027c724a3416a05da2f8d4e88422dd0678c1f`, matching the fetched `origin/main` reference with zero divergence; `git fetch --dry-run origin main` reported no incoming update. The Git index remained empty. The working tree contains the AUTH-001A, AUTH-001B and AUTH-001BV milestone plus unrelated notebook and earlier local documentation changes. The proposed checkpoint is file- and hunk-scoped and excludes those unrelated changes.
- A redacted audit of the proposed authentication scope found no live development identity values, personal email addresses, provider subject literals, literal UUIDs, JWTs, private keys or password-bearing production DSNs. The only password-shaped string was an unchanged negative-test fixture on a reserved `.invalid` host. The Auth0 example disables authentication, uses reserved placeholders and leaves the client secret empty. Private passfile and local environment paths remain ignored and untracked. No model checkpoint or raw medical-image extension is tracked.
- The guarded disposable PostgreSQL and backend suites passed all 230 tests in 83.66 seconds. Starlette and Authlib emitted the two existing HTTPX deprecation warnings. The complete ML integration suite passed seven tests in 112.98 seconds; the opt-in coordinated PostgreSQL service-outage case was skipped. CPU and CUDA each matched standalone probabilities exactly on three reference-positive and three reference-negative validation samples.
- Alembic `heads` and development `current` both reported `0007_authentication_foundation`; `alembic check` found no new upgrade operations. The database regression suite verified the chain through 0007, including upgrade, downgrade, re-upgrade and metadata parity on the guarded disposable database. Both Python environments passed `pip check`, and `git diff --check` reported no whitespace errors.
- The exploration and evaluation notebook SHA-256 values remained `1667c28759f2eb3081ef1d4bbbbb10953bc565bcf3c4e6de95bb14e4fb052d00` and `7f574ddd86d1a9e532a429067f54df509f6dfd7abba90f027470f035c090e0ab`. No frontend, model, training artifact, inference or preprocessing file changed during GIT-006 preparation. No file was staged, committed or pushed, and AUTH-001C did not start.

## 2026-12-12 AUTH-001C project authorization and RBAC

- Confirmed the approved `1745117e77489c8b5c66dcc9d78f4eaf61f13fe7` baseline and preserved the unrelated notebook and prior `PROGRESS.md` changes. Added a modular typed authorization package without changing the schema, baseline model, inference behavior, frontend or notebooks.
- Implemented explicit deny-by-default permissions for Owner, Researcher and Viewer; current database membership resolution; cross-project hiding; Owner-only archived history; immutable archived writes; note and cancellation ownership; analysis lifecycle validation; reusable HTTP semantics; and verified-session principal resolution.
- Membership role changes and revocations now authorize, take a stable transaction advisory lock, lock the membership, recheck the last active Owner, mutate, and append a body-free audit event in one transaction. No membership or research CRUD endpoint was added.
- Focused authorization tests passed 66 tests, including four against the disposable PostgreSQL database and a focused regression for atomic membership mutation/audit rollback and transaction-lock release. The complete backend and PostgreSQL suite passed 296 tests in 74.79 seconds. The existing Starlette/Authlib HTTPX deprecation warnings remain. RLS, restricted runtime/worker grants, transaction-local PostgreSQL context and real-role verification remain explicitly deferred to AUTH-001D.
- Baseline integration passed seven tests and skipped only the opt-in coordinated PostgreSQL outage exercise. CPU and CUDA each matched standalone probabilities exactly on three reference-positive and three reference-negative fixtures. Both Python environments passed `pip check`.
- Alembic `heads` and development `current` reported `0007_authentication_foundation`; `alembic check` found no new upgrade operations. `git diff --check` found no whitespace errors beyond line-ending notices. The index remained empty. The notebook SHA-256 values remained `1667c28759f2eb3081ef1d4bbbbb10953bc565bcf3c4e6de95bb14e4fb052d00` and `7f574ddd86d1a9e532a429067f54df509f6dfd7abba90f027470f035c090e0ab`.

## 2026-12-13 AUTH-001D1-R1 isolated migration recovery preparation

- The developer completed the isolated nine-role bootstrap. Catalog verification confirmed five memberships with `ADMIN FALSE`, the corrected migration login to migration `INHERIT TRUE, SET TRUE` path, migration to owner `INHERIT FALSE, SET TRUE`, and `SET FALSE` for API, worker and maintenance logins. All four restricted identities authenticated and were denied connections to the protected development and test databases. Actual role-transition checks passed.
- The first Alembic subprocess returned zero but left no committed objects. Identity reads and `SET ROLE` opened a SQLAlchemy transaction before Alembic configured its context; Alembic treated it as externally managed, and `engine.connect()` rolled it back on close. A read-only isolated inspection confirmed no application relations, functions, version table or owner default ACL rows. Protected development and test read-only checks still showed revisions 0007 and 0001 respectively.
- PostgreSQL factory defaults still grant PUBLIC `EXECUTE` on functions and `USAGE` on types. The bootstrap's schema-specific default `REVOKE` statements were ineffective because such defaults only add to global defaults. Prepared an isolated database, owner-scoped global correction for explicit developer approval before creating application objects.
- Updated Alembic's online execution to use one committing transaction spanning actual connection identity checks, `SET ROLE`, all seven existing revisions and expected revision verification. Prepared a separate recovery script with read-only preflight and independent postcommit checks. No correction or recovery migration was executed during this preparation.
- The developer approved the two isolated database-local global default-privilege corrections. Audited the guarded correction script and updated the reproducible bootstrap script to use the same effective owner defaults. Recovery now checks the committed 0007 revision, 19 tables, 12 functions, 20 application triggers, ownership, validated constraints and absence of explicit PUBLIC function/type ACLs through a new connection. Execution awaits secure local password entry by the developer; no database correction or recovery was run in this workspace session.
- The developer ran the corrected Alembic recovery: the actual connection reported the isolated database, migration login and owner role; revision 0007 was verified inside the transaction and Alembic exited zero. The independent postcommit check failed with permission denied on `public.alembic_version` because its fresh migration-login connection did not assume the owner role. Replaced that check with a standalone read-only audit that verifies the authenticated identity, uses `SET LOCAL ROLE neurovision_auth_owner`, confirms the role transition, then inspects committed revision, object inventory, ownership, constraints, triggers, default ACLs and PUBLIC object ACLs. Postcommit persistence is not yet independently verified; Alembic must not be rerun.
- The developer subsequently confirmed independent read-only persistence: revision 0007, 19 tables, 12 functions, 129 validated constraints, 20 enabled triggers, owner ownership and both corrected global default ACLs. The isolated database postcommit audit completed with a read-only COMMIT.
- Final local unit/backend run passed 176 tests and skipped 129 tests requiring `NEUROVISION_TEST_DATABASE_URL`; two existing dependency warnings appeared. The complete live PostgreSQL suite was blocked by automatic approval review because it mutates `neurovision_test`, contrary to the current preservation rule. It was not executed. The baseline ML integration suite passed seven and skipped only the coordinated PostgreSQL outage case. Protected notebook hashes matched their recorded values. Final actual-login effective ACL/column privilege probes remain pending private interactive execution.
- After explicit developer authorization of normal test activity in the disposable `neurovision_test` database, read-only preflight confirmed the expected database, session/current identity and initial revision `0001_foundation`. The full backend and live PostgreSQL regression suite passed 305 tests with zero skips and two existing dependency warnings. Read-only postflight confirmed the same identity and revision `0001_foundation`. Both Python environments passed `pip check`; the protected notebook SHA-256 values matched; `git diff --check` reported no whitespace errors (line-ending notices only). The ML integration suite passed seven tests and skipped the coordinated service outage exercise.
- Added a standalone interactive, read-only four-login ACL audit covering effective schema, table, column, sequence, function, type, role membership, default ACL and cross-database checks. It contains no migration or bootstrap step. This private-password audit remains unexecuted and is required before a complete least-privilege matrix or final milestone approval can be claimed.
- Reviewed the pending ACL audit harness. It now verifies all table privileges (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`), all column privileges (`SELECT`, `INSERT`, `UPDATE`, `REFERENCES`), and the effective `USAGE` state of the expected 19 generated table row types plus 19 array types. Successful checks produce one PASS line per login; only failures include details. The wrapper accepts one or more `-Login` values so a failed authentication can be retried without repeating completed logins. The revised private-password audit remains unexecuted; no database privileges or migrations were changed.

## 2026-12-13 AUTH-001D1 ACL audit completion preparation and CTX-002

- Reverified the canonical repository, origin, `main` branch, HEAD `bbccdcfcbed0968d1205eab6d75db575f7a18f67`, and the protected dirty working tree before editing. The two modified notebooks were not changed.
- Expanded the read-only interactive audit to cover PostgreSQL 17 `MAINTAIN`, database privileges, direct membership options, administrative role attributes, inheritance and `SET ROLE` boundaries, relation/function/type/schema/database ownership, and the two owner-scoped global default ACLs. Summaries now include login, database, check count, status, unexpected count, and blockers; details remain failure-only. Individual `-Login` runs remain supported.
- Classified the 19 automatically generated table row types and their 19 array types according to PostgreSQL semantics: their reported factory-default `USAGE` is inventoried, while table ACLs remain authoritative for row-type access. Independent types still fail the audit when effective `USAGE` is present. Effective privilege functions account for NULL ACL factory defaults.
- Created `CURRENT_STATE.md` and added mandatory repository verification, context reconciliation, continuity, secret-handling, working-tree preservation, and approval rules to `AGENTS.md`.
- Performed static verification only: PowerShell parsing passed. No live database audit, migration, bootstrap, database mutation, notebook change, staging, commit, or push was performed. Final AUTH-001D1 approval remains blocked on the four manual login audits.
- The first approved API-login audit authenticated but failed before privilege evaluation because the harness attempted `CREATE TEMP TABLE` inside `BEGIN READ ONLY`. Replaced the temporary table, all inserts and the writable finding-collection `DO` blocks with a single SELECT-only CTE pipeline while retaining the identity guard and comprehensive schema, PostgreSQL 17 table/`MAINTAIN`, column, sequence, function, independent-type, database, role, ownership, default-ACL and generated-type inventory checks. The wrapper now reduces SQL errors to concise diagnostics and treats every nonzero SQL exit or missing/ambiguous result record as FAIL. The corrected harness received offline validation only and awaits an explicitly approved API-login retry.
- The API retry reached the protected-database boundary, where the expected `neurovision_dev` CONNECT denial was promoted to a terminating `NativeCommandError` by Windows PowerShell 5.1 because global error handling was set to Stop. Added a shared native-command capture helper that temporarily captures native stderr and `$LASTEXITCODE` without weakening the surrounding fail-fast policy. Protected database verification now passes only for an explicit permission-denied diagnostic naming the expected database; unexpected success, authentication failure, network failure and ambiguous native errors fail closed. The main SQL invocation and migration role-transition probe use the same capture path.
- Added an offline Windows-native regression script covering explicit denial, unexpected success, authentication failure, network failure and ambiguous failure. Wrapper, helper and regression scripts passed PowerShell parsing. Direct test invocation was blocked by the local execution policy before test execution; a child Windows PowerShell process with process-scoped `-ExecutionPolicy Bypass` then passed all five cases. `git diff --check` reported only existing line-ending notices. No PostgreSQL connection, permission change, migration, password operation, commit or push was performed during this correction.
- Direct interactive `psql` authentication subsequently succeeded for all four logins, ruling out invalid passwords. Review confirmed that the audit's secure-string conversion and process-level `PGPASSWORD` transport provide one credential consistently to every child process for that login. Corrected cleanup to restore any caller-owned prior `PGPASSWORD` instead of always deleting it.
- Root-caused the migration false-negative to process exit propagation: after two correctly accepted protected-database denials, `$LASTEXITCODE` still held the final native failure code, and the wrapper had no explicit successful exit. The wrapper now derives exit 0 or 1 exclusively from its collected per-login PASS/FAIL results. Expanded offline regression coverage passed repeated credential inheritance, two consecutive expected denials, zero exit for all-PASS results and nonzero exit when any result fails, in addition to the five prior native outcomes. Script parsing and `git diff --check` passed with only existing line-ending notices. No live database command, password reset, privilege change, migration, commit or push was performed.

### 2026-12-13 AUTH-001D1 independent interactive audit

- Developer reported API 983 checks, zero findings and two explicit denials despite wrapper failure. Worker, maintenance and migration failed wrapper authentication despite earlier interactive success. Prior offline results did not establish the cause.
- Removed the untracked ACL wrapper and native helpers. CURRENT_STATE.md now lists four direct interactive SQL audits, one read-only migration owner transition and eight independent CONNECT probes. Require all evidence before acceptance. The retired wrapper added two probes to the SQL count.
- Retained catalog checks and read-only guard. SQL emits its scoped clean marker after commit only for zero findings and expected table/function inventory. Findings raise an error under ON_ERROR_STOP.
- Confirmed psql 17.12 via --version. Windows PowerShell offline plan validation succeeded for 13 commands and eight negative cases. Optional pglast was unavailable. No SQL execution, live authentication, database changes, staging, commit or push. Await developer approval for manual verification.

## AUTH-001D1 final acceptance

2026-12-13. Complete within the isolated scope. Developer-reported live PostgreSQL 17.12 results at 127.0.0.1:5432, numbered in [command order](CURRENT_STATE.md#manual-reproduction-reference). No live rerun during closure.

| Login | Isolated ACL | neurovision_dev | neurovision_test |
|---|---|---|---|
| neurovision_auth_api_login | 1 PASS | 6 PASS | 7 PASS |
| neurovision_auth_worker_login | 2 PASS | 8 PASS | 9 PASS |
| neurovision_auth_maintenance_login | 3 PASS | 10 PASS | 11 PASS |
| neurovision_auth_migration_login | 4 PASS | 12 PASS | 13 PASS |

- 1-4 each returned database=neurovision_auth001d1_test, checks=981, unexpected=0, tables=19, functions=12, row_types=19, array_types=19, ACL_ONLY_CLEAN and exit 0. Total 3,924 reported ACL checks and zero findings. The inventory-based SQL count excludes both protected probes. The historical API wrapper counted 981 + 2 = 983. The owner transition is separate.
- 5 PASS, exit 0. Exact output `neurovision_auth_migration_login|neurovision_auth_owner|neurovision_auth001d1_test`.
- 6-13 each exited 2 with FATAL permission denied for the named database and DETAIL that the user lacks CONNECT privilege. No authentication or network failures.
- These independent results supersede the blocking status above. The wrapper's API FAIL despite both denials and zero findings, and its three authentication failures despite earlier direct success, remain unexplained.
- Closure changed documentation only. Windows PowerShell offline plan validation passed all 13 command checks and eight negative cases. No migration, live test, application regression suite or database change during closure. See [limitations and prerequisites](AUTH_DESIGN.md#auth-001d2-prerequisites).

### GIT-008 proposal

Pending approval at main bbccdcfcbed0968d1205eab6d75db575f7a18f67. Proposed message `feat(auth): establish and verify isolated PostgreSQL role boundaries (AUTH-001D1)`. Exact candidate paths including pre-existing D1 work and progress history:

```text
ARCHITECTURE.md
AUTH_DESIGN.md
CURRENT_STATE.md
PROGRESS.md
ROADMAP.md
backend/app/database/settings.py
backend/app/main.py
backend/database_tests/test_database.py
backend/migrations/env.py
backend/scripts/auth001d1_acl_audit.sql
backend/scripts/auth001d1_acl_audit_offline_tests.ps1
backend/scripts/auth001d1_bootstrap.sql
backend/scripts/auth001d1_correct_defaults.sql
backend/scripts/auth001d1_verify_admin.sql
backend/scripts/auth001d1_verify_postcommit.sql
```

Exclude AGENTS.md, both dirty notebooks and the older inspect_state, recover_migration and verify_restricted PowerShell helpers with custom credential handling. Preserve them locally. No environment files, private records, image data, model artifacts or credential exports belong in this checkpoint. Review the exact diff again before committing. No staging, commit, push or D2 work authorized.
A pattern scan of all 15 candidate files flagged only an unchanged synthetic test DSN at database.invalid. No new credential literals identified. Both notebook SHA-256 values matched CURRENT_STATE.md before and after closure. Git whitespace review passed with line-ending notices.

### GIT-008P publication review

The developer approved publication and inclusion of the CTX-002 session continuity update in AGENTS.md after separate review. GitHub main matched the expected checkpoint parent before staging. Positive public schema USAGE verification for API, worker and maintenance is a future restricted-role integration requirement.

Publication stopped before commit after staged review found three older unrelated progress hunks covering earlier checkpoint planning, notebook privacy history and frontend verification. Cleared the task staging entries and preserved the working-tree changes.

## AUTH-001D2 in progress

Added a parameterized human transaction-local context helper and wired membership mutations. No schema, grants, RLS, or database contents changed. Restricted-role and pooled-connection integration verification remain pending. Existing user changes and protected notebooks were preserved.


## AUTH-001D2-R1 verification (2026-12-14)

Hardened connection transaction preflight and added guarded PostgreSQL tests for physical PID reuse, commit/rollback/exception cleanup, concurrent actors and savepoints. Offline backend/database suite: 177 passed, 134 skipped (no NEUROVISION_TEST_DATABASE_URL), two dependency warnings. ML regression: 7 passed, one skipped (coordinated service outage). Live security acceptance tests did not run, so AUTH-001D2 remains incomplete. No database mutation, migration, staging, commit or push.

## AUTH-001D2-R2 acceptance work (2026-12-14)

Developer-provided live results: focused PostgreSQL security context passed; broad
backend/database run 303 passed with eight pytest temporary-directory setup errors.
All eight explicitly reran with unique basetemp and disabled cache: 8 passed,
one warning in 3.23 seconds. Combined coverage is 311/311 across two runs.
Previous inference run: 7 passed, one coordinated outage test skipped. These
successful tests were not repeated.

Added focused caller-cancellation and connection-invalidation PostgreSQL tests,
plus a spoofed-header rejection test at the server principal dependency. Focused
pytest collection was attempted twice in the sandbox and once with escalation;
all three stopped before tests because Windows Application Control blocked
SQLAlchemy compiled extensions. This process had no guarded test URL or passfile.
The new tests therefore have no passing result. Full HTTP provenance, controlled
database outage/recovery, and isolated restricted-role checks remain open. No
grants, schema, service, model, frontend or protected notebook changes were made.

## AUTH-001D2-R3 security context correction (2026-12-14)

Changed the async identity spoofing test to AnyIO with an explicit asyncio backend. Corrected the connection invalidation test to expect SQLAlchemy's pending rollback state, reject a second actor before termination, end the failed transaction, then reconnect with empty actor context. Cleanup assertions now inspect each custom GUC independently because PostgreSQL can return NULL or empty string separately. Production transaction ownership remains in the authorization service; no suppression of failed operations or automatic write replay was added.

Executed the focused suite with process-scoped Psycopg Python mode and PostgreSQL 17 libpq: 2 passed, 8 skipped for missing guarded test URL, one dependency warning. Imports reported SQLAlchemy 2.1.10, Psycopg 3.3.10 Python mode and libpq 170012. `pip check` passed; installed SQLAlchemy contained no native `.pyd`, `.dll` or `.so` files. Live invalidation and cleanup assertions still require the developer's configured guarded session. Full HTTP provenance, actual database outage recovery and restricted-role checks remain unverified. No dependency versions, database schema, grants, RLS, service, notebooks, staging, commit or push changed.


## AUTH-001D2-R4 final security acceptance work (2026-12-14)

Accepted developer evidence for the corrected focused live suite: 10 passed, zero failed/errors/skipped, one warning, 3.10 seconds. The developer verified pure Python SQLAlchemy 2.1.10, Psycopg 3.3.10 Python mode, libpq 17.12 and dependency consistency without changing Smart App Control. Added an isolated HTTP test application using the production principal dependency and transaction/authorization service, plus a controlled connection-refusal unit test. The local unit run passed 3 tests; the live HTTP test skipped because no guarded test URL is available here, with one Starlette warning. Backend pip check passed. Protected notebook hashes matched recorded values. No full regression was run in this process. Restricted-role positive schema USAGE checks, production route wiring, live HTTP execution, and actual service outage/recovery remain unverified. No schema, grants, roles, RLS, service, dependency, ML, frontend, notebooks, staging, commit or push were changed. See AUTH_DESIGN.md for the consolidated developer checklist and trust limitation.

## AUTH-001D2 Cursor handover and final verification preparation (2026-12-15)

Cursor traced the initial live HTTP failure to `AuthorizationUnavailable` from SQLAlchemy `ProgrammingError` / PostgreSQL `UndefinedTable` (SQLSTATE `42P01`) in `AuthorizationService.resolve`. The isolated HTTP test lacked the existing `research_schema` fixture. Cursor added that fixture, transaction-local search path setup and synthetic owner membership without changing production authorization behavior. Developer-run corrected HTTP test passed: 1 passed, 0 failed/skipped, 1 warning in 2.58 seconds; the earlier focused live suite passed 10 tests. This handover removed temporary R4 diagnostic printing while preserving all denial and provenance assertions. Source inspection confirmed fixture teardown, listener removal, transaction ownership and pool cleanup. Consolidated role, backend, ML, dependency, notebook and diff checks remain developer-run. No live suite was run in this process because the guarded URL and private passfile are unavailable. Production domain route integration, persisted-session end-to-end verification and actual service outage recovery remain open; the latter is proposed for AUTH-001D5 and needs separate approval. No schema, grants, RLS, service, dependency, notebooks, staging, commit or push changed.

## GIT-009P AUTH-001D2 conditional acceptance (2026-12-15)

Developer approved conditional acceptance and publication. Developer-confirmed backend/live PostgreSQL regression: 317 passed, zero failed/errors/skipped, two warnings, 75.69 seconds. Focused security context: 10 passed. Corrected HTTP provenance: 1 passed. These focused results are not counted as additional unique tests because overlap is unverified. API, worker and maintenance public schema checks each returned USAGE=true, CREATE=false and exit zero. Both virtual environments passed pip check. Protected notebook SHA-256 hashes matched. Staged whitespace validation had no whitespace errors; line-ending warnings were reported.

ML integration failed during collection. Independent torch import reproduced WinError 4551 for torch/lib/c10_cuda.dll, with Authenticode NotSigned and Smart App Control Code Integrity events 3033, 3077, 3089 and 3118 under policy 0283ac0f-fff1-49ae-ada1-8a933130cad6. Installed versions: PyTorch 2.15.0+cu132 and Torchvision 0.29.2+cu132. ML integration remains BLOCKED, neither passed nor skipped. ENV-001 must recover a trusted reproducible runtime, preserve the checkpoint and inference contract, verify import and device availability, run the complete ML integration regression, verify baseline inference parity and document the environment before new ML work, real inference integration or public deployment. The D2 source diff was reviewed and changes only authorization service, transaction context and tests; no direct inference code changes. ML regression is not ruled out.

Actual PostgreSQL service outage and security recovery are deferred to AUTH-001D5. Production protected-route and persisted-session end-to-end authorization, database-enforced project isolation in AUTH-001D3, and worker authority/publication integrity in AUTH-001D4 remain mandatory gates. No production security readiness claim.
