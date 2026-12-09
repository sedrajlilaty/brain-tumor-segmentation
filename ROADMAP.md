# NeuroVision AI — Development Roadmap

## Phase 0 — Machine Learning Baseline

Status: Completed

- [x] Dataset exploration.
- [x] Structural dataset audit.
- [x] Patient-level dataset splitting.
- [x] Dataset manifest generation.
- [x] Custom PyTorch Dataset.
- [x] Data augmentation.
- [x] DataLoader implementation.
- [x] U-Net with ResNet18 encoder.
- [x] BCE and Dice loss.
- [x] Segmentation metrics.
- [x] Training pipeline.
- [x] Checkpoint management.
- [x] Learning rate scheduling.
- [x] Early stopping.
- [x] Resume training.
- [x] Independent test evaluation.
- [x] Patient-level evaluation.
- [x] Failure analysis.
- [x] Standalone inference engine.
- [x] Single-sample inference consistency validation.

## Phase 1 — Context Engineering

- [x] GitHub repository.
- [x] AGENTS.md.
- [x] PROJECT_CONTEXT.md.
- [x] ARCHITECTURE.md.
- [x] ROADMAP.md.
- [x] PROGRESS.md.
- [x] DECISIONS.md.
- [x] Documentation review.
- [x] Codex integration.
- [x] Repository implementation audit.

## Phase 2 — Backend MVP

- [x] FastAPI project structure.
- [x] Environment configuration.
- [x] Health endpoint.
- [ ] Structured error handling.
- [x] API versioning.
- [x] Baseline model adapter.
- [x] Model registry (BE-003A).
- [x] Baseline model lifecycle and readiness.
- [x] MRI upload validation (BE-003B).
- [ ] Segmentation inference endpoint.
- [ ] Quantitative analysis.
- [ ] Visualization artifact generation.
- [x] OpenAPI documentation for the API foundation.
- [x] Automated settings and API foundation tests.
- [x] Registry and upload validation tests.
- [x] Local CPU/CUDA baseline regression and upload array parity tests.

Acceptance criteria:

The API accepts a valid dataset-compatible MRI sample and returns segmentation results matching the validated baseline.

Invalid files must produce controlled error responses.

## Phase 3 — Frontend MVP

- [x] React and TypeScript setup.
- [x] FE-000 Neural Observatory landing.
- [x] FE-000R visual refinement, Neural Awakening, and tablet layout.
- [ ] Application layout.
- [ ] Dashboard.
- [ ] MRI upload interface.
- [ ] API integration.
- [ ] Original MRI visualization.
- [ ] Binary mask visualization.
- [ ] Overlay visualization.
- [ ] Probability map visualization.
- [ ] Zoom and pan.
- [ ] Overlay opacity control.
- [ ] MRI channel selection.
- [ ] Quantitative results.
- [ ] Loading and error states.
- [ ] Responsive design.
- [ ] Research-use disclaimer.

Acceptance criteria:

A user can analyze a permitted MRI sample through the browser and inspect the resulting segmentation without using the command line.

## Phase 4 — Database and Case Management

- [ ] PostgreSQL integration.
- [ ] SQLAlchemy models.
- [ ] Alembic migrations.
- [ ] Case management.
- [ ] MRI study management.
- [ ] Analysis history.
- [ ] Model version tracking.
- [ ] Artifact storage abstraction.
- [ ] Authentication.
- [ ] Authorization.
- [ ] Data retention and deletion.
- [ ] Database integration tests.

## Phase 5 — Public Deployment V1

- [ ] CPU inference benchmark.
- [ ] Model memory benchmark.
- [ ] Hosting feasibility assessment.
- [ ] Model distribution permission review.
- [ ] ONNX export feasibility.
- [ ] ONNX prediction consistency tests.
- [ ] Docker configuration.
- [ ] CI/CD workflow.
- [ ] Public demonstration dataset.
- [ ] Frontend deployment.
- [ ] Backend deployment if required.
- [ ] Database deployment if required.
- [ ] Public demonstration URL.
- [ ] Deployment documentation.

Acceptance criteria:

A publicly accessible research demonstration is available through a shareable URL without requiring clinical patient data.

A free deployment is a target, not a guaranteed outcome.

## Phase 6 — Brain Tumor Classification

- [ ] Classification dataset research.
- [ ] Dataset license review.
- [ ] Patient identity and duplicate audit.
- [ ] Data exploration.
- [ ] Patient-level splitting where supported.
- [ ] Transfer learning baseline.
- [ ] Classification training pipeline.
- [ ] Class imbalance analysis.
- [ ] Independent evaluation.
- [ ] Confusion matrix.
- [ ] Per-class precision and recall.
- [ ] Macro F1 score.
- [ ] Classification failure analysis.
- [ ] Classification inference engine.
- [ ] Model registry integration.
- [ ] Classification frontend workspace.

Classification labels depend on the selected dataset.

Do not combine classification and segmentation results without verifying input compatibility.

## Phase 7 — AI Image Quality Assessment

- [ ] Define supported input conditions.
- [ ] Collect or generate appropriate quality labels.
- [ ] Detect motion artifacts.
- [ ] Detect excessive noise.
- [ ] Detect unsuitable image inputs.
- [ ] Train quality assessment model.
- [ ] Evaluate false acceptance and false rejection.
- [ ] Investigate out-of-distribution detection.
- [ ] Integrate quality assessment into the analysis pipeline.

## Phase 8 — Advanced MRI Analysis

- [ ] Multi-slice upload.
- [ ] Batch inference.
- [ ] Patient-level analysis.
- [ ] Connected component analysis.
- [ ] Shape measurements.
- [ ] Area distribution across slices.
- [ ] Interactive slice navigation.
- [ ] Manual mask editing.
- [ ] Annotation revision history.
- [ ] PDF research reports.
- [ ] 3D mask reconstruction.
- [ ] Interactive 3D visualization.

Physical area and volume calculations require verified spatial metadata.

## Phase 9 — Advanced Deep Learning

- [ ] MRI-specific normalization experiments.
- [ ] Tumor-aware sampling.
- [ ] Advanced augmentation.
- [ ] Tversky loss.
- [ ] Focal Tversky loss.
- [ ] Attention U-Net.
- [ ] 2.5D segmentation.
- [ ] Multi-class segmentation using suitable datasets.
- [ ] Model ensembles.
- [ ] Validation-based threshold optimization.
- [ ] Independent evaluation of improved models.

## Phase 10 — Explainable AI and Uncertainty

- [ ] Segmentation-specific Grad-CAM.
- [ ] Classification Grad-CAM.
- [ ] MRI channel attribution.
- [ ] Test-time augmentation.
- [ ] Prediction disagreement analysis.
- [ ] Probability calibration.
- [ ] Uncertainty visualization.
- [ ] Radiomics feature extraction.
- [ ] Radiomics-based machine learning.

## Phase 11 — Longitudinal and Volumetric Imaging

- [ ] DICOM ingestion research.
- [ ] NIfTI ingestion research.
- [ ] Spatial metadata validation.
- [ ] MRI sequence identification.
- [ ] Image registration.
- [ ] Longitudinal comparison.
- [ ] 3D segmentation research.
- [ ] Tumor progression research.

These capabilities require appropriate additional datasets and independent validation.

## Phase 12 — MLOps and Production Engineering

- [ ] Experiment tracking.
- [ ] Model registry improvements.
- [ ] Model artifact versioning.
- [ ] Automated regression testing.
- [ ] Model optimization.
- [ ] Background processing when justified.
- [ ] Performance monitoring.
- [ ] Resource usage monitoring.
- [ ] Security review.
- [ ] Deployment reliability.
- [ ] Final portfolio documentation.

## Development Principles

- Deliver working increments.
- Preserve the validated baseline.
- Keep research experiments isolated.
- Verify each stage before continuing.
- Prefer evidence-based improvements.
- Avoid unnecessary complexity.
- Update PROGRESS.md after every completed task.
- Record major architectural decisions in DECISIONS.md.
