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

### Model discovery and TIFF validation

`GET /api/v1/models` returns a JSON array of registered models. The baseline entry includes its identifier, display name, task, version, architecture, expected checkpoint epoch, threshold, input contract, research-use limitation, and `status` (`ready` or `unavailable`). A missing or mismatched checkpoint leaves the entry visible with `status: "unavailable"`.

```powershell
curl.exe http://127.0.0.1:8000/api/v1/models
curl.exe -F "file=@sample.tiff" http://127.0.0.1:8000/api/v1/segmentation/validate
```

The upload accepts exactly one multipart file named `file`. It accepts classic, single-page, chunky RGB TIFF with supported strip tags, top-left orientation, and uncompressed or LZW strips. Tiles, BigTIFF, additional pages, and unrecognized tags are outside this profile. Validation works with the model unloaded and performs no inference.

```json
{"status":"valid","detected_format":"tiff","height":256,"width":256,"channels":3,"dtype":"uint8","compatible":true}
```

Every application-generated validation error uses `{"detail":"message"}`. Status and detail text follow this contract.

| Status | Possible detail values |
|---|---|
| 400 | `Invalid Content-Length` / `Malformed multipart body; expected one file field` / `Empty upload` / `Malformed or corrupted TIFF` |
| 413 | `Multipart request exceeds the configured size limit` / `Upload exceeds the configured file size limit` |
| 415 | `Expected multipart/form-data` / `Unsupported file format; expected TIFF` / `BigTIFF is unsupported` / `Multipage TIFF is unsupported` / `Unsupported TIFF tag or layout` |
| 422 | `Expected an uploaded file in the file field` / `Expected a 256 x 256 image with 3 channels` / `Expected uint8 TIFF samples` / `Decoded image does not match the baseline input contract` |

`NEUROVISION_MAX_UPLOAD_BYTES` defaults to 524288 (512 KiB). This covers the 196608-byte decoded pixel array, strip padding, and TIFF overhead. The largest local dataset image was 203102 bytes. The request ceiling adds 64 KiB for multipart framing. The app checks declared size and counts actual ASGI body bytes before multipart parsing. The upload is read with a fixed bound and the framework-managed file is closed. Configure server or proxy body limits, concurrency limits, and timeouts before public exposure. The application guard starts after the server receives a chunk and bounds each request independently. OpenCV native decoding runs in the API process and format checks cannot detect every possible corruption or confirm the medical meaning or sequence order of MRI channels.

Backend runtime dependencies include `python-multipart`, OpenCV, and NumPy. OpenCV and NumPy match the versions used by the standalone predictor in the research environment.

### Baseline regression tests

Run these separately from `backend/tests`. They require the local validation manifest and referenced images and masks, the trusted baseline checkpoint, and cached ImageNet encoder weights for the standalone comparison.

```powershell
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '1'
.\.venv\Scripts\python.exe -B -m pytest -q -s -rs backend/integration_tests
```

The suite checks exact upload-decoder array parity on six local validation slices and compares standalone and backend predictions on CPU and on CUDA when available. It reports an explicit CUDA skip when the runtime has no CUDA device.

This project is intended for educational and research purposes and is not validated for clinical use.
