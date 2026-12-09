
import argparse
import time
from pathlib import Path

import cv2
import numpy as np
import torch

from config import (
    DEVICE,
    MODELS_DIR,
    OUTPUTS_DIR,
    EXPERIMENT_NAME,
    IMAGE_HEIGHT,
    IMAGE_WIDTH,
    IN_CHANNELS,
)

from model import build_model


class BrainTumorPredictor:

    def __init__(self, checkpoint_path, device=DEVICE, *, model_factory=build_model):

        self.device = torch.device(device)
        self.checkpoint_path = Path(checkpoint_path)

        if not self.checkpoint_path.is_file():
            raise FileNotFoundError(self.checkpoint_path)

        checkpoint = torch.load(
            self.checkpoint_path,
            map_location="cpu",
            weights_only=True
        )

        self.model = model_factory()

        self.model.load_state_dict(
            checkpoint["model_state_dict"]
        )

        self.model = self.model.to(self.device)
        self.model.eval()

        self.threshold = float(checkpoint["threshold"])
        self.epoch = checkpoint["epoch"]

        if not 0 < self.threshold < 1:
            raise ValueError("Invalid threshold")

        print("Model loaded successfully")
        print("Device:", self.device)
        print("Checkpoint epoch:", self.epoch)
        print("Threshold:", self.threshold)

    def preprocess(self, image_path):

        image_path = Path(image_path)

        if not image_path.is_file():
            raise FileNotFoundError(image_path)

        image = cv2.imread(
            str(image_path),
            cv2.IMREAD_UNCHANGED
        )

        if image is None:
            raise ValueError("Failed to read image")

        return image, self.preprocess_array(image)

    def preprocess_array(self, image: np.ndarray) -> torch.Tensor:
        expected_shape = (
            IMAGE_HEIGHT,
            IMAGE_WIDTH,
            IN_CHANNELS
        )

        if image.shape != expected_shape:
            raise ValueError(
                f"Expected {expected_shape}, "
                f"received {image.shape}"
            )

        if image.dtype != np.uint8:
            raise ValueError(
                f"Expected uint8, received {image.dtype}"
            )

        normalized = image.astype(np.float32) / 255.0

        tensor = torch.from_numpy(normalized)

        tensor = tensor.permute(2, 0, 1).contiguous()

        tensor = tensor.unsqueeze(0)

        tensor = tensor.to(self.device)

        return tensor

    @torch.inference_mode()
    def predict(self, image_path):

        original_image, tensor = self.preprocess(image_path)

        return self._predict_tensor(original_image, tensor)

    @torch.inference_mode()
    def predict_array(self, image: np.ndarray) -> dict:
        return self._predict_tensor(image, self.preprocess_array(image))

    def _predict_tensor(self, original_image: np.ndarray, tensor: torch.Tensor) -> dict:
        logits = self.model(tensor)

        if not torch.isfinite(logits).all().item():
            raise RuntimeError("Non-finite model logits")

        probabilities = torch.sigmoid(logits)

        if not torch.isfinite(probabilities).all().item():
            raise RuntimeError("Non-finite predictions")

        probability_map = (
            probabilities[0, 0]
            .cpu()
            .numpy()
        )

        binary_mask = (
            probability_map >= self.threshold
        ).astype(np.uint8)

        mask = binary_mask * 255

        return {
            "image": original_image,
            "mask": mask,
            "probability_map": probability_map,
            "positive_pixels": int(binary_mask.sum()),
            "max_score": float(probability_map.max())
        }

    @staticmethod
    def create_overlay(image, mask, alpha=0.4):

        if not 0 <= alpha <= 1:
            raise ValueError("Invalid alpha")

        flair = image[:, :, 1]

        overlay = cv2.cvtColor(
            flair,
            cv2.COLOR_GRAY2BGR
        )

        positive = mask > 0

        red = np.array(
            [0, 0, 255],
            dtype=np.float32
        )

        overlay[positive] = (
            (1 - alpha) * overlay[positive]
            + alpha * red
        ).astype(np.uint8)

        return overlay


def save_image(path, image):

    if not cv2.imwrite(str(path), image):
        raise RuntimeError(f"Failed to save {path}")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--image",
        type=Path,
        required=True
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUTS_DIR / "predictions"
    )

    args = parser.parse_args()

    checkpoint_path = (
        MODELS_DIR
        / EXPERIMENT_NAME
        / "best_model.pth"
    )

    predictor = BrainTumorPredictor(
        checkpoint_path
    )

    start_time = time.perf_counter()

    result = predictor.predict(args.image)

    elapsed = time.perf_counter() - start_time

    overlay = predictor.create_overlay(
        result["image"],
        result["mask"]
    )

    args.output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    stem = args.image.stem

    mask_path = (
        args.output_dir / f"{stem}_prediction.png"
    )

    overlay_path = (
        args.output_dir / f"{stem}_overlay.png"
    )

    probability_path = (
        args.output_dir / f"{stem}_probabilities.npy"
    )

    save_image(mask_path, result["mask"])

    save_image(overlay_path, overlay)

    np.save(
        probability_path,
        result["probability_map"]
    )

    print("\nPrediction results:")
    print("Mask shape:", result["mask"].shape)
    print("Mask dtype:", result["mask"].dtype)
    print("Mask values:", np.unique(result["mask"]))
    print("Positive pixels:", result["positive_pixels"])
    print("Maximum score:", result["max_score"])
    print(f"Inference time: {elapsed:.4f} seconds")

    print("\nSaved files:")
    print(mask_path)
    print(overlay_path)
    print(probability_path)


if __name__ == "__main__":
    main()
