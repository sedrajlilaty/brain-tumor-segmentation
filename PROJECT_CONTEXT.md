# NeuroVision AI — Project Context

## Project Overview

NeuroVision AI is an educational AI-powered MRI segmentation and analysis platform.

The initial machine learning baseline has been trained, evaluated, and validated. The project is now transitioning from model development to application engineering.

## Repository

- Repository: https://github.com/sedrajlilaty/brain-tumor-segmentation
- Main branch: main
- Proposed application name: NeuroVision AI

## Development Environment

- Operating system: Windows
- IDE: Visual Studio Code
- Python: 3.13
- Virtual environment: .venv
- GPU: NVIDIA GTX 1650 Ti, 4 GB VRAM
- Deep learning framework: PyTorch
- Computer vision library: OpenCV
- Model library: segmentation_models_pytorch
- CUDA: Enabled and tested
- Notebook environment: Jupyter

## Dataset

LGG MRI Segmentation Dataset, derived from TCIA and TCGA lower-grade glioma imaging data.

| Property | Value |
|---|---:|
| Patients | 110 |
| MRI slices | 3929 |
| Segmentation masks | 3929 |
| Positive slices | 1373 |
| Empty masks | 2556 |
| Positive pixel percentage | 1.0299% |
| Image dimensions | 256 × 256 |
| Image channels | 3 |
| Mask channels | 1 |

The reference masks represent FLAIR abnormalities. They must not be interpreted as definitive histological tumor boundaries.

## MRI Channel Ordering

The dataset documents the original channel order as:

1. Pre-contrast
2. FLAIR
3. Post-contrast

OpenCV reverses the outer channels when reading the dataset TIFF images.

This behavior was verified against 100 images.

The baseline preserves the OpenCV-loaded channel order:

1. Post-contrast
2. FLAIR
3. Pre-contrast

Missing sequences in the original dataset may be replaced by FLAIR.

## Dataset Splitting

Patient-level splitting was implemented to prevent patient leakage.

| Split | Patients | Slices |
|---|---:|---:|
| Train | 77 | 2750 |
| Validation | 16 | 618 |
| Test | 17 | 561 |

Random seed: 42.

Patient overlap checks passed.

Dataset manifest:

data/processed/dataset_manifest.csv

Manifest fields:

- patient_id
- image_path
- mask_path
- split

The original dataset and generated manifest are excluded from Git.

## Data Preprocessing

- Read TIFF images using OpenCV IMREAD_UNCHANGED.
- Preserve the validated OpenCV channel ordering.
- Convert image values to float32.
- Scale image values by dividing by 255.
- Convert HWC arrays to CHW tensors.
- Convert binary masks to float32 values of 0 and 1.
- Apply synchronized random horizontal flipping during training only.
- Do not apply augmentation during validation, testing, or inference.

Expected model input: [B, 3, 256, 256]

Expected model output: [B, 1, 256, 256]

## Baseline V1 Architecture

- Architecture: U-Net
- Encoder: ResNet18
- Encoder initialization: ImageNet pretrained weights
- Input channels: 3
- Output channels: 1
- Output activation: None
- Total parameters: 14,328,209
- Task: Binary segmentation

The model returns logits.

Sigmoid and thresholding are applied outside the model.

## Training Configuration

- Experiment: baseline_resnet18_v1
- Optimizer: AdamW
- Initial learning rate: 0.0001
- Weight decay: 0.0001
- Batch size: 4
- Loss: BCEWithLogitsLoss + DiceLoss
- BCE weight: 0.5
- Dice weight: 0.5
- Maximum epochs: 30
- Early stopping patience: 8
- Learning rate scheduling: Implemented
- Resume training: Implemented and tested
- Segmentation threshold: 0.5

## Training Results

- Best epoch: 14
- Completed epochs: 22
- Best validation Dice: 0.8837713552
- Early stopping: Triggered successfully

Best checkpoint:

models/baseline_resnet18_v1/best_model.pth

Last checkpoint:

models/baseline_resnet18_v1/last_model.pth

Training history:

outputs/baseline_resnet18_v1/training_history.csv

## Independent Test Evaluation

The selected checkpoint was evaluated on 561 slices from 17 held-out patients.

| Metric | Result |
|---|---:|
| Micro Dice | 0.83669049 |
| IoU | 0.7192 |
| Precision | 0.8548 |
| Recall | 0.8193 |
| Accuracy | 0.9956 |
| Loss | 0.3260 |
| Macro patient Dice | 0.82829518 |
| Median patient Dice | 0.85817760 |
| Patient Dice standard deviation | 0.10294979 |
| Minimum patient Dice | 0.57699412 |
| Maximum patient Dice | 0.94155569 |

Confusion counts:

- TP: 410828
- FP: 69764
- FN: 90611
- TN: 36194493

Test metrics are stored in:

outputs/baseline_resnet18_v1/test_metrics.json

## Failure Analysis

- Positive test slices: 224
- Negative test slices: 337
- Completely missed positive slices: 23
- Negative slices with false positive predictions: 10
- Patients with at least one missed positive slice: 11 of 17

Several completely missed slices produced extremely low maximum sigmoid scores.

Moderate threshold reduction would not recover these particular predictions.

The underlying causes have not been established.

Patient-level confusion count aggregation matched the independent global test evaluation.

## Inference Engine

File: predict.py

Class: BrainTumorPredictor

Responsibilities:

- Load a trained checkpoint.
- Validate input images.
- Apply consistent preprocessing.
- Execute model inference.
- Generate sigmoid score maps.
- Generate binary masks.
- Generate FLAIR overlays.

Supported baseline input:

- Dataset-compatible TIFF images.
- Shape: 256 × 256 × 3.
- Data type: uint8.
- Correct MRI sequence ordering.

`predict(image_path)` and `predict_array(image)` share preprocessing and inference and return the original decoded image, binary segmentation mask, probability map, positive pixel count, and maximum sigmoid score. Call `create_overlay(image, mask, alpha=0.4)` separately to generate the FLAIR overlay.

Dataset-compatible TIFF is the supported input contract. The current predictor checks successful decoding, shape, and dtype. It does not enforce TIFF content or verify the MRI sequence semantics. Arbitrary DICOM, NIfTI, RGB photographs, and incompatible MRI sequences are outside the supported input contract.

## Inference Consistency Test

A test sample was evaluated through both the dataset-based evaluation pipeline and the standalone predictor.

Results:

- Probability maps match: True
- Maximum probability difference: 0.0
- Binary masks match: True
- Evaluation positive pixels: 1418
- Inference positive pixels: 1418
- Sample Dice: 0.9324894515

The consistency test passed for this sample.

## Existing Python Modules

- config.py: Central project configuration.
- dataset.py: Dataset and DataLoader implementation.
- model.py: U-Net model construction.
- losses.py: BCE and Dice loss functions.
- metrics.py: Segmentation evaluation metrics.
- smoke_test.py: Training pipeline validation.
- train.py: Training, validation, checkpointing, and resume logic.
- evaluate.py: Independent test evaluation.
- predict.py: Standalone inference engine.

## Existing Notebooks

- 01_data_exploration.ipynb
- 02_patient_split.ipynb
- 03_custom_dataset.ipynb
- 04_model_evaluation.ipynb

## Current Development Status

Completed:

- Data preparation.
- Structural dataset audit.
- Patient-level splitting.
- Dataset and DataLoader implementation.
- Model architecture.
- Loss functions and metrics.
- Training and optimization pipeline.
- Independent test evaluation.
- Patient-level evaluation.
- Visual failure analysis.
- Standalone inference.
- Single-sample inference consistency validation.

- FastAPI foundation.
- Baseline model lifecycle and readiness.
- Model registry, MRI upload validation, and segmentation API.
- Pixel-based quantitative analysis and local CPU/CUDA backend verification.
- React navigation and MRI workspace with live validation, prediction, and quantitative review.
- FE-002 visual review and functional verification.

Next:

- Patient Registry and Case Archive architecture, including PostgreSQL metadata and protected artifact storage.
- Public research demonstration.

## Future AI Capabilities

- Brain tumor classification.
- Image quality assessment.
- Multi-class segmentation.
- 2.5D segmentation.
- Radiomics.
- Explainable AI.
- Uncertainty estimation.
- Model optimization and ONNX export.

Each additional AI task requires suitable data, independent evaluation, and a documented input contract.

## Known Limitations

- The baseline uses 2D slices independently.
- The standalone predictor defaults to ImageNet initialization before loading the checkpoint and may need a populated cache for offline use. The backend adapter initializes the same architecture without pretrained downloads before applying the complete checkpoint.
- The root dependency freeze includes Windows/CUDA and notebook packages. Local CPU and CUDA results are recorded in [PROGRESS.md](PROGRESS.md). A portable ML serving environment remains pending.
- The model misses some reference-positive slices completely.
- MRI-specific normalization has not been optimized.
- Dice loss behavior on empty masks requires further investigation.
- External clinical generalization has not been established.
- Sigmoid scores are not validated clinical confidence estimates.
- The baseline does not classify tumor type or grade.
- Physical measurements require reliable spatial metadata.
- Future models must not reuse the existing test set as an independent benchmark after test-informed development.

## Intended Use

Educational development, computer vision research, and portfolio demonstration only.

Not intended for clinical diagnosis, treatment decisions, or processing real patient data in a public demonstration.
