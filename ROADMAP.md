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
- [x] Structured upload and inference errors.
- [x] API versioning.
- [x] Baseline model adapter.
- [x] Model registry (BE-003A).
- [x] Baseline model lifecycle and readiness.
- [x] MRI upload validation (BE-003B).
- [x] Segmentation inference endpoint and bounded worker admission (BE-004).
- [x] Quantitative analysis and visualization artifacts (BE-005).
- [x] Reliability tests, live HTTP verification, and local CPU/CUDA benchmarks (BE-006).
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
- [x] FE-001 application routing, responsive shell, and backend discovery.
- [x] FE-002 approved Neural Rail and mobile bottom navigation.
- [x] FE-002 single-slice TIFF acquisition, structural validation, and explicit baseline prediction.
- [x] FE-002 FLAIR, mask, overlay, and probability map with comparison, zoom, pan, opacity, and PNG downloads.
- [x] FE-002 responsive quantitative inspector, cancellation, error states, and research-use messaging.
- [x] Shared camera framing for the Observatory and Anatomy Explorer.
- [x] FE-002 final visual approval and functional verification.
- [ ] Additional MRI channel visualization. The current API returns FLAIR for review.

Acceptance criteria:

A user can analyze a permitted MRI sample through the browser and inspect the resulting segmentation without using the command line.

## Phase 4 — Patient Registry and Case Archive

Build a protected, pseudonymous research workflow in incremental schema milestones.

- [x] DB-001 optional PostgreSQL engine, sessions, Alembic foundation and proposed schema.
- [x] DB-001V live PostgreSQL verification. Verified secure provisioning, online migrations, transactions, pool behavior, and outage recovery on the installed PostgreSQL 17.12 Windows service.
- [x] DB-002A core research ownership and participant models. Applied `0002_research_domain` locally after disposable PostgreSQL verification. Technically approved.
- [x] DB-002B imaging case hierarchy with PostgreSQL project ownership checks, restrictive deletes and ordered child records. Technically approved.
- [x] DB-002C immutable model versions, project-scoped slice runs, checked lifecycle and versioned segmentation results in `0004_analysis_domain`.
- [x] DB-002D private artifact metadata, immutable input provenance, complete segmentation publication, research notes and append-only audit foundation in `0005_artifacts_notes_audit`. DB-002D-R1 adds the publication transaction guard in `0006_publication_integrity`. Technically approved. Production deployment requires the backup and restore verification gate in DATABASE_DESIGN.md. Private storage operations, reconciliation workers and authorization remain future service work.
- [ ] Future research report generation from authorized case and study records.
- [ ] Approve external identity, transactional membership changes, RLS, worker rights and retention before participant API exposure.
- [ ] Authentication and role-based access control for records, studies and artifacts.
- [ ] Audit logging, retention schedules, and controlled deletion procedures.

### Proposed AUTH milestones

- [x] AUTH-001A ? Document identity, authorization and security architecture for review. See [AUTH_DESIGN.md](AUTH_DESIGN.md).
- [x] AUTH-001B authentication foundation implemented for development. AUTH-001BV completed isolated and controlled live Auth0 verification, including callback replay, session preservation, CSRF logout and persisted revocation evidence. GIT-006P is published and technically approved. Production authentication requires approved MFA and the remaining database-role and release gates.
- [x] AUTH-001C — Typed project authorization and RBAC, resource/lifecycle policies, and transactionally guarded membership role changes and revocation. No domain CRUD endpoints. AUTH-001D remains required for restricted grants and RLS.
- [x] AUTH-001D1 - Isolated PostgreSQL roles, migration ownership and ACL verification (13/13).
- [x] AUTH-001D2 - Transaction-local human security context. Conditionally accepted for its defined scope; no grants or RLS. ML runtime regression is blocked under ENV-001 and actual database outage verification is deferred to AUTH-001D5.
- [ ] ENV-001 - Recover a trusted reproducible ML runtime and complete baseline parity and ML integration regression before new ML work, real inference integration or public deployment.
- [ ] AUTH-001D3 - Database-enforced project isolation and restricted-role policy tests.
- [ ] AUTH-001D4 - Worker authority and publication integrity.
- [ ] AUTH-001D5 - Actual PostgreSQL service outage and security recovery verification.
- [ ] AUTH-001E ? Backend security verification, including live PostgreSQL concurrency and pool isolation.
- [ ] AUTH-001F ? Frontend authentication integration and browser verification.

Implement and verify service authorization before exposing persistent routes. Verify the backend before connecting the protected frontend. Browser acceptance follows frontend integration. Storage and worker release requires its own access checks and the mandatory publication backup and restore gate.

## Phase 5 — Public Deployment V1

- [x] Local CPU inference benchmark.
- [x] Local process RSS and PyTorch CUDA allocator benchmark.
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
