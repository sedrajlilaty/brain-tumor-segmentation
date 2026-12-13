# NeuroVision AI — Agent Instructions

## 1. Project Identity

NeuroVision AI is an educational and research-oriented medical imaging platform focused on computer vision, deep learning, MRI segmentation, and quantitative image analysis.

The project is not a clinically validated medical device and must not be presented as a diagnostic system.

## 2. Development Objectives

- Build a modular, maintainable AI-powered application.
- Preserve the validated segmentation baseline.
- Support multiple independent AI models in the future.
- Develop production-oriented software engineering practices.
- Maintain reproducible experiments and reliable evaluation.
- Prioritize learning and technical understanding.

## 3. Project Context

Before implementing a task, read:

- PROJECT_CONTEXT.md
- ARCHITECTURE.md
- ROADMAP.md
- PROGRESS.md
- DECISIONS.md

Inspect the relevant source files before making changes.

Treat the actual repository and verified execution results as the source of truth. If documentation conflicts with the implementation, report the discrepancy.

## 4. Communication Rules

- Explain technical concepts to the developer in Syrian Arabic when requested.
- Write source code, comments, documentation, and commit messages in English.
- Explain important architectural and implementation decisions.
- Identify weaknesses, risks, and incorrect assumptions.
- Do not silently introduce major architectural changes.
- Do not claim that a test passed unless it was executed successfully.

## 5. AI Model Protection

The existing U-Net with a ResNet18 encoder is the validated Baseline V1.

Without explicit developer approval, do not:

- Modify the trained model architecture.
- Retrain or overwrite the baseline checkpoint.
- Change image normalization.
- Change MRI channel ordering.
- Change the segmentation threshold.
- Modify dataset splits.
- Change loss functions or evaluation metric definitions.
- Replace the existing inference pipeline.

New AI experiments must be isolated from the validated baseline.

## 6. Machine Learning Integrity

- Preserve patient-level dataset splitting.
- Prevent data leakage.
- Never train on test data.
- Use validation data for model selection and hyperparameter tuning.
- Document dataset sources and limitations.
- Track model versions and preprocessing requirements.
- Report failure cases alongside successful predictions.
- Do not interpret sigmoid scores as calibrated clinical confidence.
- Treat empty predicted masks as model outputs, not proof of disease absence.

## 7. Software Engineering Standards

- Follow separation of concerns.
- Prefer modular architecture over unnecessary microservices.
- Use meaningful names and explicit interfaces.
- Add Python type hints where appropriate.
- Validate external inputs.
- Implement structured error handling.
- Avoid duplicated preprocessing logic.
- Keep configuration separate from business logic.
- Avoid hardcoded secrets and machine-specific paths.
- Do not introduce dependencies without a clear justification.
- Maintain backward compatibility with validated components where practical.

## 8. Backend Rules

- Use FastAPI for the proposed backend.
- Use Pydantic for request and response schemas.
- Keep API routes separate from inference and business logic.
- Load AI models once per application process where practical.
- Validate uploaded file types, sizes, dimensions, and contents.
- Never trust user-provided filenames.
- Handle temporary files safely.
- Do not expose internal stack traces to API consumers.

## 9. Frontend Rules

- Use React and TypeScript for the proposed frontend.
- Separate UI components, API clients, and application state.
- Support loading, success, empty, and error states.
- Preserve image aspect ratios.
- Clearly distinguish AI predictions from reference annotations.
- Display research-use limitations prominently.
- Do not display unsupported medical conclusions.

## 10. Database Rules

- Use PostgreSQL as the proposed persistent database.
- Use migrations for schema changes.
- Keep large MRI images and model artifacts outside the relational database.
- Store metadata and controlled storage references.
- Do not store sensitive patient information in the public demonstration.
- Never commit database credentials.

## 11. Security and Privacy

Never commit:

- Raw datasets.
- MRI images or patient records.
- Model checkpoints unless explicitly approved for distribution.
- Environment files containing secrets.
- API keys.
- Database credentials.
- Generated predictions containing sensitive data.

The public deployment must use permitted demonstration data and must not be marketed for clinical use.

## 12. Testing Requirements

For each implementation task:

1. Inspect the existing implementation.
2. Identify affected components.
3. Implement the smallest coherent change.
4. Run relevant tests.
5. Report actual test results.
6. Document unresolved issues.
7. Update PROGRESS.md.

Include negative tests for invalid inputs and expected failure conditions.

## 13. Git Workflow

- Inspect git status before editing.
- Do not overwrite unrelated developer changes.
- Keep commits focused and meaningful.
- Use descriptive Conventional Commit messages.
- Do not commit or push without developer approval.
- Never force-push or rewrite repository history without explicit approval.

## 14. Task Completion Report

After completing a task, report:

- What was implemented.
- Files created or modified.
- Important technical decisions.
- Commands executed.
- Tests and actual results.
- Known limitations.
- Recommended next step.

Update project documentation whenever implementation changes affect previously documented behavior.

## 15. Development Boundaries

Do not implement the entire roadmap in a single task.

Work incrementally, preserve the validated baseline, and wait for developer approval before starting unrelated features.

## 16. Session Continuity

Before every task:

1. Verify the repository root, canonical remote, current branch, HEAD, and working tree. Stop if the repository identity does not match the requested project.
2. Read `CURRENT_STATE.md` before implementation.
3. Reconcile documentation with Git and the actual source state; treat verified source and execution results as authoritative.
4. Resume the current milestone without restarting completed milestones or repeating successful verification unnecessarily.

During and after every meaningful task:

- Update `CURRENT_STATE.md` with the verified state, exact next action, and protected working-tree changes. Keep history in `PROGRESS.md` and decisions in `DECISIONS.md`.
- Record blockers, failed attempts, and unresolved decisions.
- Never store credentials, tokens, private data, session secrets, or password-bearing command output.
- Preserve unrelated user changes.
- Never stage, commit, or push without explicit developer approval.
