from functools import partial
from pathlib import Path


def load_baseline(checkpoint_path: Path, device: str) -> object:
    if not checkpoint_path.is_file():
        raise FileNotFoundError("Baseline checkpoint is unavailable")

    from config import THRESHOLD
    from model import build_model
    from predict import BrainTumorPredictor

    # The checkpoint supplies every model weight, including the encoder.
    predictor = BrainTumorPredictor(
        checkpoint_path,
        device=device,
        model_factory=partial(build_model, encoder_weights=None),
    )
    if predictor.threshold != THRESHOLD:
        raise ValueError("Baseline checkpoint threshold mismatch")
    return predictor
