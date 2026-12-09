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

### Segmentation prediction

`POST /api/v1/segmentation/predict` accepts the same multipart `file` field and TIFF profile as validation. It requires the baseline to be ready. Clients can send the file directly to prediction and reserve `/validate` for workflows that need structural validation alone.

```powershell
$result = curl.exe --fail-with-body -sS -F 'file=@sample.tiff' http://127.0.0.1:8000/api/v1/segmentation/predict | ConvertFrom-Json
$result | Select-Object request_id, model_id, model_version, checkpoint_epoch, threshold, height, width, channels, inference_time_ms, research_use_disclaimer
$result.quantitative_analysis
```

The 200 JSON response includes the request UUID, `model_id` (`lgg_segmentation`), `model_version` (`baseline_resnet18_v1`), `checkpoint_epoch` (14), `threshold` (0.5, inclusive), `height`, `width`, `channels`, `inference_time_ms`, `quantitative_analysis`, and `research_use_disclaimer`. `inference_time_ms` covers array preprocessing, model forward, sigmoid, thresholding, and transfer of the prediction to CPU. Successful predictions send `Cache-Control: no-store`.

| Image field | PNG pixel meaning |
|---|---|
| `binary_mask` | 8-bit grayscale, 0 background and 255 predicted positive |
| `flair_image` | Original 8-bit grayscale FLAIR channel at index 1 in the OpenCV array |
| `overlay_image` | FLAIR with the standalone red overlay at opacity 0.4 |
| `probability_map_visualization` | 8-bit grayscale, `round(score * 255)` with ties to even and `scaling: "uint8_round_score_times_255"` |

Each image contains `encoding: "base64"`, `media_type: "image/png"`, and `data` with standard base64 PNG bytes. A browser can display the bytes via a Blob URL or a `data:image/png;base64,` URL. PNG preserves the encoded pixels. The probability visualization quantizes the sigmoid scores to 256 levels for display. Quantitative score fields use the original sigmoid values. Four fixed-size images and a maximum of 64 component records bound the response. Predictions and uploads are processed transiently. Starlette can use a temporary multipart spool and closes it before inference.

Example response excerpt for a hypothetical empty prediction with image bytes elided.

```json
{
  "request_id": "6082847f-50c7-412d-acf8-f06dbc2d405f",
  "model_id": "lgg_segmentation",
  "model_version": "baseline_resnet18_v1",
  "checkpoint_epoch": 14,
  "threshold": 0.5,
  "height": 256,
  "width": 256,
  "channels": 3,
  "inference_time_ms": 12.3,
  "binary_mask": {"encoding": "base64", "media_type": "image/png", "data": "<base64 PNG>"},
  "quantitative_analysis": {
    "total_image_pixels": 65536, "positive_pixels": 0, "positive_area_percentage": 0.0,
    "connected_component_count": 0, "largest_component_pixels": null,
    "components": [], "components_truncated": false,
    "maximum_model_score": 0.23, "mean_positive_model_score": null
  },
  "research_use_disclaimer": "Educational and research use only. No clinical validation. Model scores are uncalibrated. An empty mask does not establish absence of disease."
}
```

`positive_area_percentage` is `100 * positive_pixels / total_image_pixels`. The analysis uses 8-connectivity, so diagonal neighbors join the same region. Each component has `x`, `y`, `width`, `height`, `centroid_x`, `centroid_y`, and `area_pixels`. The top-left pixel center is `(0, 0)`. `x` increases rightward and `y` increases downward. A box covers `[x, x + width)` and `[y, y + height)`. A centroid averages the component's pixel-center coordinates. Detail rows sort by descending area, then top edge and left edge, with a label-order tie break. `components_truncated` signals an omitted detail tail. Counts, areas, and scores include every predicted positive pixel. The highest score across the slice is always defined. `mean_positive_model_score` and `largest_component_pixels` are `null` for empty masks. Measurements use pixels. Regions are model-derived connected components and scores are uncalibrated sigmoid outputs.

The prediction route uses the validation errors above and these additional responses. Error bodies have a `detail` string, for example `{"detail":"Prediction capacity exhausted"}`.

| Status | Detail | Client behavior |
|---|---|---|
| 429 | `Prediction capacity exhausted` | Worker is busy. Respect `Retry-After: 1`. |
| 500 | `Segmentation prediction failed` | Show a generic failure. A subsequent request may succeed. |
| 503 | `Baseline model unavailable` | Check readiness and model discovery. |

`NEUROVISION_MAX_CONCURRENT_PREDICTIONS` defaults to 1. A worker reserves a slot before reading the upload and holds it through decode, inference, analysis, and PNG preparation. If all slots are occupied, it returns 429 immediately. Each process has its own slots and a single loaded model. An interrupted request retains its slot while any started inference job is running. Validation is independently available. Public exposure requires transport limits and timeouts, access controls, resource testing under load, and review of decoder isolation and data distribution permissions. Use permitted research samples on the local server.

### Backend verification and benchmark

```powershell
.\.venv-backend\Scripts\python.exe -B -m pytest -q backend/tests
.\.venv-backend\Scripts\python.exe -m pip check
```

Run these separately from `backend/tests`. They require the local validation manifest and referenced images and masks, the trusted baseline checkpoint, and cached ImageNet encoder weights for the standalone comparison.

```powershell
$env:PYTHONPATH = (Resolve-Path '.venv-backend/Lib/site-packages').Path
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '1'
.\.venv\Scripts\python.exe -B -m pytest -q -s -rs backend/integration_tests
```

The integration suite compares the HTTP prediction path with standalone inference on six deterministic validation slices. It checks decoded input, preprocessing tensors, score maps before PNG conversion, binary masks, positive-pixel counts, overlays, and analysis. It reports an explicit CUDA skip when the runtime has no CUDA device.

With the integration-test environment variables above, run one benchmark process per device. The default uses a seed-42 synthetic TIFF. Supply `--image` to use a permitted local TIFF. `psutil` is already part of the research environment and is used only by the benchmark. No backend dependencies changed in BE-004 through BE-006.

```powershell
$checkpoint = 'models/baseline_resnet18_v1/best_model.pth'
.\.venv\Scripts\python.exe -B -m backend.benchmark --checkpoint $checkpoint --device cpu --warmups 5 --repeats 50
.\.venv\Scripts\python.exe -B -m backend.benchmark --checkpoint $checkpoint --device cuda --warmups 5 --repeats 50
```

The benchmark sends one first request, five warm-ups, and 50 measured warm requests per process. It measures end to end through FastAPI's in-process HTTP test transport, so socket, proxy, and browser latency are outside the timing. Cold load includes checkpoint load, model construction, and device transfer after Python imports. The decode timing includes TIFF preflight. Serialization covers FastAPI response validation and JSON encoding. PNG generation is included in end-to-end latency. GPU synchronization brackets requests and cold-load completion. RSS is sampled for the whole Python process before load, after load, and after each measured request. CUDA peaks report PyTorch allocator allocated and reserved memory across load and inference. See [PROGRESS.md](PROGRESS.md) for hardware, results, and live Uvicorn verification.

This project is intended for educational and research purposes and is not validated for clinical use.

## Run a local browser analysis

Use two PowerShell terminals in the repository root. With the existing research and lightweight backend environments, start the trusted checkpoint locally:

```powershell
$env:NEUROVISION_CHECKPOINT = 'models/baseline_resnet18_v1/best_model.pth'
$env:NEUROVISION_MODEL_DEVICE = 'cpu'
$env:OMP_NUM_THREADS = '1'
.\.venv\Scripts\python.exe -B -c "import sys; sys.path.append('.venv-backend/Lib/site-packages'); import uvicorn; uvicorn.run('backend.app.main:app', host='127.0.0.1', port=8000)"
```

If the serving dependencies are missing, install them in the lightweight environment using `.\.venv-backend\Scripts\python.exe -m pip install -r backend/requirements.txt`. The research environment needs the ML dependencies and the trusted checkpoint.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173/workspace` and wait for **Model ready**. Choose or drop one authorized, dataset-compatible TIFF from the local dataset. Use an image TIFF with three MRI channels and 256 × 256 8-bit pixels. Wait for **TIFF structure validated**, then select **Analyze**. Inspect FLAIR, Mask, Overlay, and Probability map. Use **Compare original** and the opacity slider in Overlay mode. Expand **Inspector** for connected components, model metadata, and PNG downloads. Select **New analysis** to clear the slice and its results.

The validator checks structural compatibility. Correct sequence semantics and channel order depend on the source. Keep patient data and patient-specific results local. The workspace is for research and education.
