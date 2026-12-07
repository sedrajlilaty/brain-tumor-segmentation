
import json
import time

import torch

from config import (
    DEVICE,
    MODELS_DIR,
    OUTPUTS_DIR,
    EXPERIMENT_NAME,
    THRESHOLD,
)

from dataset import build_dataloaders
from model import build_model
from losses import BCEDiceLoss
from metrics import confusion_counts, calculate_metrics


def main():

    checkpoint_path = (
        MODELS_DIR
        / EXPERIMENT_NAME
        / "best_model.pth"
    )

    output_dir = OUTPUTS_DIR / EXPERIMENT_NAME

    output_dir.mkdir(parents=True, exist_ok=True)

    if not checkpoint_path.is_file():
        raise FileNotFoundError(checkpoint_path)

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True
    )

    model = build_model().to(DEVICE)

    model.load_state_dict(
        checkpoint["model_state_dict"]
    )

    model.eval()

    threshold = checkpoint["threshold"]

    if threshold != THRESHOLD:
        raise ValueError("Threshold mismatch")

    criterion = BCEDiceLoss().to(DEVICE)

    _, _, test_loader = build_dataloaders()

    total_counts = {
        "tp": 0,
        "fp": 0,
        "fn": 0,
        "tn": 0,
    }

    total_loss = 0.0
    total_samples = 0
    positive_slices = 0
    negative_slices = 0

    print("Device:", DEVICE)
    print("Experiment:", EXPERIMENT_NAME)
    print("Checkpoint epoch:", checkpoint["epoch"])
    print("Best validation Dice:", checkpoint["best_val_dice"])
    print("Threshold:", threshold)
    print("Test samples:", len(test_loader.dataset))
    print("Test batches:", len(test_loader))
    print("Training mode:", model.training)

    start_time = time.perf_counter()

    with torch.inference_mode():

        for batch_index, (images, masks) in enumerate(
            test_loader, start=1
        ):

            images = images.to(
                DEVICE, non_blocking=True
            )

            masks = masks.to(
                DEVICE, non_blocking=True
            )

            logits = model(images)

            if logits.shape != masks.shape:
                raise RuntimeError("Shape mismatch")

            loss = criterion(logits, masks)

            if not torch.isfinite(loss).item():
                raise RuntimeError("Non-finite test loss")

            batch_size = images.size(0)

            total_loss += loss.item() * batch_size
            total_samples += batch_size

            counts = confusion_counts(
                logits,
                masks,
                threshold=threshold
            )

            for key in total_counts:
                total_counts[key] += counts[key]

            positive_flags = masks.flatten(1).any(dim=1)

            positive_slices += positive_flags.sum().item()

            negative_slices += (
                ~positive_flags
            ).sum().item()

            if (
                batch_index % 25 == 0
                or batch_index == len(test_loader)
            ):

                print(
                    f"Test | "
                    f"Batch {batch_index}/{len(test_loader)}",
                    flush=True
                )

    if total_samples != len(test_loader.dataset):
        raise RuntimeError("Sample count mismatch")

    elapsed = time.perf_counter() - start_time

    test_metrics = calculate_metrics(total_counts)

    test_metrics["loss"] = total_loss / total_samples

    print("\nTest results:")

    for name, value in test_metrics.items():
        print(f"{name:10s}: {value:.4f}")

    print("\nConfusion counts:")

    for name, value in total_counts.items():
        print(f"{name}: {value:,}")

    print("\nPositive slices:", positive_slices)
    print("Negative slices:", negative_slices)
    print("Evaluated samples:", total_samples)
    print(f"Evaluation time: {elapsed:.2f} seconds")

    results = {
        "experiment": EXPERIMENT_NAME,
        "checkpoint_epoch": checkpoint["epoch"],
        "best_validation_dice": checkpoint["best_val_dice"],
        "threshold": threshold,
        "test_samples": total_samples,
        "positive_slices": positive_slices,
        "negative_slices": negative_slices,
        "confusion_counts": total_counts,
        "metrics": test_metrics,
        "evaluation_seconds": elapsed,
    }

    results_path = output_dir / "test_metrics.json"

    with open(
        results_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(results, file, indent=4)

    print("\nResults saved:", results_path)
    print("Evaluation completed.")


if __name__ == "__main__":
    main()
