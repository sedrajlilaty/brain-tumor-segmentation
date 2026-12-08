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

This project is intended for educational and research purposes and is not validated for clinical use.
