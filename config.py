from pathlib import Path
import torch

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent

DATASET_PATH = PROJECT_ROOT / "kaggle_3m"

MANIFEST_PATH = (
    PROJECT_ROOT / "data" / "processed" / "dataset_manifest.csv"
)

MODELS_DIR = PROJECT_ROOT / "models"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

# Reproducibility
SEED = 42

# Data configuration
IMAGE_HEIGHT = 256
IMAGE_WIDTH = 256
IN_CHANNELS = 3
NUM_CLASSES = 1

BATCH_SIZE = 4
NUM_WORKERS = 0

# Model configuration
ENCODER_NAME = "resnet18"
ENCODER_WEIGHTS = "imagenet"

# Training configuration
LEARNING_RATE = 1e-4
WEIGHT_DECAY = 1e-4
NUM_EPOCHS = 30

# Inference configuration
THRESHOLD = 0.5

# Hardware
DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)