# brain-tumor-segmentation
# Brain Tumor Segmentation

A deep learning project for brain tumor segmentation from MRI images using PyTorch, U-Net, and ResNet18.

## Project Objectives

- Build a complete medical image segmentation pipeline.
- Prevent patient-level data leakage.
- Address severe pixel-level class imbalance.
- Train and evaluate a U-Net segmentation model.
- Develop an inference pipeline for unseen MRI images.

## Dataset

LGG MRI Segmentation Dataset.

| Property | Value |
|---|---:|
| Patients | 110 |
| MRI images | 3,929 |
| Segmentation masks | 3,929 |
| Positive masks | 1,373 |
| Empty masks | 2,556 |
| Image resolution | 256 × 256 |
| Tumor pixel percentage | 1.0299% |

## Dataset Split

Patient-level splitting is used to prevent data leakage.

| Split | Patients | Images |
|---|---:|---:|
| Training | 77 | 2,750 |
| Validation | 16 | 618 |
| Testing | 17 | 561 |

## Technologies

- Python
- PyTorch
- CUDA
- OpenCV
- NumPy
- Scikit-learn
- Matplotlib
- Segmentation Models PyTorch

## Project Roadmap

- [x] Data Exploration
- [x] Data Quality Audit
- [x] Patient-level Dataset Splitting
- [x] Dataset Manifest
- [x] PyTorch Custom Dataset
- [x] Basic Data Augmentation
- [x] DataLoader
- [x] U-Net Model Architecture
- [x] Loss Functions
- [x] Evaluation Metrics
- [x] Training Pipeline
- [x] Model Evaluation
- [x] Inference Pipeline
- [ ] Deployment

## Project Status

Baseline V1 (`baseline_resnet18_v1`) is trained and evaluated. Its selected checkpoint is from epoch 14, with validation Dice 0.883771 and held-out test micro Dice 0.836690. Standalone inference is available in `predict.py` for dataset-compatible TIFF inputs. See [project context](PROJECT_CONTEXT.md) for the input contract and evaluation limitations.

## FastAPI backend foundation

Run from the repository root in PowerShell. Use the existing Python 3.13 interpreter to create the separate backend environment.

```powershell
.\.venv\Scripts\python.exe -m venv .venv-backend
.\.venv-backend\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv-backend\Scripts\python.exe -m pytest backend/tests
.\.venv-backend\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

For a fresh clone without `.venv`, use `python -m venv .venv-backend` after confirming that `python --version` reports Python 3.13.

In a second PowerShell terminal, check the running API.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Start-Process 'http://127.0.0.1:8000/docs'
Invoke-RestMethod http://127.0.0.1:8000/openapi.json
```

`NEUROVISION_ENV` accepts `development` (default), `test`, or `production`. The health endpoint returns `{"status":"ok"}` for API liveness.

### Optional baseline model readiness

`GET /api/v1/ready` returns HTTP 200 with `{"status":"ready"}` after the model loads, or HTTP 503 with `{"status":"not_ready"}` when the model is unconfigured or unavailable. Each worker loads the checkpoint once at startup. Configure only a trusted local checkpoint.

For local development with both existing virtual environments, run in a fresh PowerShell terminal from the repository root. This exposes the backend packages to the existing ML interpreter for this terminal session without installing packages into the ML environment.

```powershell
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
$env:NEUROVISION_CHECKPOINT = (Resolve-Path 'models/baseline_resnet18_v1/best_model.pth').Path
$env:NEUROVISION_MODEL_DEVICE = 'cpu'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Check readiness from a second terminal using `Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready`. The supported device values are `cpu` (default) and `cuda` when the local ML runtime supports it.

### Baseline regression tests

Run these separately from `backend/tests`. They require the local validation manifest and referenced images and masks, the trusted baseline checkpoint, and cached ImageNet encoder weights for the standalone comparison.

```powershell
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '1'
.\.venv\Scripts\python.exe -B -m pytest -q -s -rs backend/integration_tests
```

The suite compares standalone and backend predictions on CPU and on CUDA when available. It reports an explicit CUDA skip when the runtime has no CUDA device.

This project is intended for educational and research purposes and is not validated for clinical use.
