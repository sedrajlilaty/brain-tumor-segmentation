# NeuroVision AI — Architecture Decision Records

## ADR-001 — Patient-Level Dataset Splitting

Status: Implemented

Decision:

Split the dataset by patient rather than individual MRI slices.

Rationale:

Slices belonging to the same patient may contain highly correlated information. Slice-level splitting could introduce data leakage and inflate evaluation metrics.

Consequences:

- Improved evaluation integrity.
- Unequal slice counts between splits are expected.
- Patient-level distribution must be monitored.

## ADR-002 — U-Net with ResNet18 Encoder

Status: Implemented

Decision:

Use U-Net with an ImageNet-pretrained ResNet18 encoder as the initial segmentation baseline.

Rationale:

- Suitable starting architecture for biomedical segmentation.
- Manageable computational requirements.
- Supports transfer learning.
- Compatible with available GPU resources.

Consequences:

- The model processes individual 2D slices.
- MRI-specific transfer learning benefits require further investigation.
- More advanced architectures may improve performance but require separate experiments.

## ADR-003 — Combined BCE and Dice Loss

Status: Implemented

Decision:

Use equally weighted BCEWithLogitsLoss and DiceLoss.

Rationale:

The dataset exhibits substantial foreground-background pixel imbalance.

Dice loss encourages foreground overlap, while BCE provides pixel-level supervision.

Consequences:

- Loss weights are initial baseline settings.
- Alternative losses require validation-based experiments.
- Empty-mask behavior remains a research consideration.

## ADR-004 — Preserve OpenCV Channel Ordering

Status: Implemented

Decision:

Preserve the OpenCV-loaded channel order used during baseline training.

Rationale:

The TIFF channel reversal was verified experimentally. Changing channel order after training would introduce training-serving skew.

Consequences:

- Preprocessing must remain consistent.
- The input contract must document the MRI sequence ordering.
- Future models may use different preprocessing under separate model versions.

## ADR-005 — Baseline Preservation

Status: Accepted

Decision:

Treat baseline_resnet18_v1 as a preserved reference model.

Rationale:

The model has documented training, validation, independent test evaluation, failure analysis, and inference validation.

Consequences:

- New experiments must use separate identifiers and artifact locations.
- Baseline checkpoints must not be overwritten.
- Changes to preprocessing require explicit approval.
- Test-informed improvements require a new independent evaluation strategy.

## ADR-006 — Modular Monolith

Status: Accepted

Decision:

Build the initial application as a Modular Monolith.

Alternatives:

- Microservices.
- Single unstructured application.

Rationale:

The current application does not justify distributed infrastructure. Modular boundaries provide maintainability without unnecessary operational complexity.

Consequences:

- Simpler local development.
- Easier deployment and debugging.
- Components may be extracted into services later if required.

## ADR-007 — FastAPI Backend

Status: Accepted

Decision:

Use FastAPI for the application API.

Rationale:

- Python ecosystem compatibility.
- Integration with the existing inference engine.
- Typed request and response validation.
- Automatic OpenAPI documentation.

Consequences:

- BE-001 provides API liveness under a fixed versioned prefix. BE-002 loads the optional baseline checkpoint once per worker and exposes model readiness separately.
- Blocking inference must be managed appropriately.
- Model memory and process concurrency require careful configuration.

## ADR-008 — React and TypeScript Frontend

Status: Implemented

Decision:

Use React, TypeScript, and Vite.

Rationale:

The platform requires interactive visualization, complex application state, and reusable UI components.

Consequences:

- Frontend and backend contracts must remain synchronized.
- Browser rendering performance must be evaluated for multi-slice and 3D visualization.

## ADR-009 — PostgreSQL Persistence

Status: Accepted architecture, implementation pending

Decision:

Use PostgreSQL with SQLAlchemy and Alembic.

Rationale:

The platform requires structured relationships between cases, MRI studies, model versions, analysis runs, and annotations.

Consequences:

- Database migrations are required.
- Large binary artifacts must be stored separately.
- Authentication and authorization are required before enabling persistent user data.

## ADR-010 — Independent AI Model Adapters

Status: Implemented for Baseline V1

Decision:

Integrate future AI models through independent adapters and a model registry.

Rationale:

Segmentation, classification, quality assessment, and other tasks may require different datasets, preprocessing, architectures, and output formats.

Consequences:

- Each model requires a documented input and output contract.
- Models cannot be assumed to accept identical MRI inputs.
- Future model additions should not require rewriting existing inference logic.

## ADR-011 — Free Public Deployment Target

Status: Under investigation

Decision:

Target a publicly accessible, low-cost or free research demonstration.

Alternatives:

- CPU-hosted inference.
- Browser-based ONNX inference.
- Managed AI hosting.
- Local-only full-stack deployment with a separate public demo.

Rationale:

The project should provide a shareable portfolio demonstration without unnecessary recurring costs.

Consequences:

- Hosting limits must be benchmarked.
- Free plans may have cold starts, memory limits, or usage restrictions.
- Public deployment may use fewer features than the local application.
- Model and sample distribution permissions must be verified.

## ADR-012 — Incremental Development with Codex

Status: Accepted

Decision:

Use ChatGPT for research, architecture, technical mentoring, and review.

Use Codex inside VS Code for repository-aware implementation and testing.

Rationale:

Repository-based context provides continuity across development sessions while reducing manual code transfer.

Consequences:

- Documentation must remain synchronized with implementation.
- Codex tasks must have explicit scope and acceptance criteria.
- Git commits and pushes require developer approval.
- The repository is the primary source of implementation truth.

## ADR-013 — Research-Only Application

Status: Accepted

Decision:

Present NeuroVision AI as an educational and research platform, not a clinical diagnostic system.

Rationale:

The current models have not undergone clinical validation or regulatory assessment.

Consequences:

- No unsupported medical conclusions.
- No clinical treatment recommendations.
- Public demonstrations use permitted research samples.
- Model limitations must be visible to users.
- Empty masks must not be presented as proof of disease absence.

## ADR-014 — Infrastructure Introduced on Demand

Status: Proposed

Decision:

Do not introduce Redis, Celery, Kubernetes, or distributed services during the initial MVP unless a demonstrated requirement exists.

Rationale:

Premature infrastructure increases complexity, maintenance costs, and deployment difficulty.

Consequences:

- Initial inference may use controlled synchronous execution.
- Background processing can be introduced when batch workloads justify it.
- Scalability decisions must be supported by measurements.

## ADR-015 — Bounded Dataset-Compatible TIFF Uploads

Status: Implemented

The validation endpoint accepts a single multipart upload with a configurable file cap and a fixed multipart framing allowance. Count the complete request under that cap before parsing to prevent unbounded parser spooling, including for chunked bodies. Preflight the classic single-page RGB strip layout and verify dimensions, channel count, sample depth, and strip ranges before OpenCV decodes with `IMREAD_UNCHANGED`.

This decision keeps dataset-supported padded final strips and LZW TIFF exports within the API profile. The app buffers a bounded request in memory and uses framework-managed temporary storage only if the multipart spool rolls over. Upstream transport and concurrency limits and native decoder isolation remain deployment concerns. Structural validation cannot verify MRI sequence semantics.

## ADR-016 — In-Process Prediction Admission

Status: Implemented

Reserve a configurable prediction slot per worker before reading a multipart upload. Use one by default and reject saturation with 429 and `Retry-After: 1`. Hold the slot through thread completion even if the request is cancelled. Reuse the lifespan-owned predictor for all admitted jobs. This caps admitted prediction work per process and allows clients to retry without a server-side inference backlog. Process counts multiply model copies and capacity. Transport protection remains a server or proxy concern.

## ADR-017 — Pixel Measurements and PNG Response

Status: Implemented

Return fixed-resolution base64 PNG artifacts in a typed JSON response. Quantize the score visualization to uint8 grayscale and compute score summaries from the original sigmoid map. Use 8-connectivity and retain global totals over the full mask, with the 64 largest component records returned in deterministic order. Bounding boxes and centroids use zero-based pixel coordinates. The contract provides pixel measurements and research-use context without requiring spatial metadata or persistent artifacts.

## ADR-018 — Client Routing and Service Status

Status: Implemented

Use React Router in declarative browser mode for shared internal navigation, direct URLs, and active route semantics. Keep API access in an environment-configured fetch client with explicit wire contracts and runtime response checks. The shell shares one cancellable status check with its pages. It refreshes on entry and on explicit request. TanStack Query provides shared caching, mutations, and background refetch controls. This increment has one status consumer tree and a manual refresh policy, so a small React hook is sufficient.

## ADR Template

### ADR-XXX — Decision Title

Status:

Context:

Decision:

Alternatives considered:

Rationale:

Consequences:

Validation:

Date:
