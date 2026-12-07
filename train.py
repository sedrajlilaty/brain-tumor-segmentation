
import argparse
import csv
import time
import random

import numpy as np
import torch

from config import (
    DEVICE,
    SEED,
    LEARNING_RATE,
    WEIGHT_DECAY,
    NUM_EPOCHS,
    THRESHOLD,
    MODELS_DIR,
    OUTPUTS_DIR,
    LR_PATIENCE,
    LR_FACTOR,
    MIN_LR,
    EARLY_STOPPING_PATIENCE,
    EXPERIMENT_NAME,
)

from dataset import build_dataloaders
from model import build_model
from losses import BCEDiceLoss
from metrics import confusion_counts, calculate_metrics


def set_seed(seed):

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def run_epoch(model, loader, criterion, optimizer=None):

    is_training = optimizer is not None

    model.train(is_training)

    total_loss = 0.0
    total_samples = 0

    total_counts = {
        "tp": 0,
        "fp": 0,
        "fn": 0,
        "tn": 0,
    }

    mode = "Train" if is_training else "Val"

    with torch.set_grad_enabled(is_training):

        for batch_index, (images, masks) in enumerate(
            loader, start=1
        ):

            images = images.to(
                DEVICE, non_blocking=True
            )

            masks = masks.to(
                DEVICE, non_blocking=True
            )

            if is_training:
                optimizer.zero_grad(set_to_none=True)

            logits = model(images)

            loss = criterion(logits, masks)

            if not torch.isfinite(loss).item():
                raise RuntimeError(
                    f"Non-finite loss at batch {batch_index}"
                )

            if is_training:

                loss.backward()
                optimizer.step()

            batch_size = images.size(0)

            total_loss += loss.item() * batch_size
            total_samples += batch_size

            counts = confusion_counts(
                logits.detach(),
                masks,
                threshold=THRESHOLD
            )

            for key in total_counts:
                total_counts[key] += counts[key]

            if (
                batch_index % 50 == 0
                or batch_index == len(loader)
            ):

                print(
                    f"{mode} | "
                    f"Batch {batch_index}/{len(loader)} | "
                    f"Loss: {loss.item():.4f}",
                    flush=True
                )

    if total_samples == 0:
        raise RuntimeError("Empty DataLoader")

    epoch_loss = total_loss / total_samples

    epoch_metrics = calculate_metrics(total_counts)

    return {
        "loss": epoch_loss,
        **epoch_metrics
    }


def save_checkpoint(checkpoint, path):

    temp_path = path.with_suffix(".tmp")

    torch.save(checkpoint, temp_path)

    temp_path.replace(path)


def save_history(history, history_path):

    if not history:
        return

    temp_path = history_path.with_suffix(".tmp")

    with open(
        temp_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(history[0].keys())
        )

        writer.writeheader()
        writer.writerows(history)

    temp_path.replace(history_path)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--resume",
        action="store_true"
    )

    parser.add_argument(
        "--epochs",
        type=int,
        default=NUM_EPOCHS
    )

    args = parser.parse_args()

    if args.epochs < 1:
        raise ValueError("Epochs must be positive")

    set_seed(SEED)

    experiment_models = MODELS_DIR / EXPERIMENT_NAME
    experiment_outputs = OUTPUTS_DIR / EXPERIMENT_NAME

    experiment_models.mkdir(
        parents=True, exist_ok=True
    )

    experiment_outputs.mkdir(
        parents=True, exist_ok=True
    )

    best_path = experiment_models / "best_model.pth"
    last_path = experiment_models / "last_model.pth"

    history_path = (
        experiment_outputs / "training_history.csv"
    )

    if not args.resume and (
        last_path.exists()
        or best_path.exists()
        or history_path.exists()
    ):
        raise RuntimeError(
            "Experiment already exists. "
            "Use --resume or change EXPERIMENT_NAME."
        )

    if args.resume and not last_path.is_file():
        raise FileNotFoundError(last_path)

    train_loader, val_loader, _ = build_dataloaders()

    model = build_model().to(DEVICE)

    criterion = BCEDiceLoss().to(DEVICE)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY
    )

    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="max",
        factor=LR_FACTOR,
        patience=LR_PATIENCE,
        threshold=0.0,
        threshold_mode="abs",
        min_lr=MIN_LR
    )

    start_epoch = 1
    best_val_dice = float("-inf")
    epochs_without_improvement = 0
    history = []

    if args.resume:

        checkpoint = torch.load(
            last_path,
            map_location="cpu",
            weights_only=True
        )

        model.load_state_dict(
            checkpoint["model_state_dict"]
        )

        optimizer.load_state_dict(
            checkpoint["optimizer_state_dict"]
        )

        scheduler.load_state_dict(
            checkpoint["scheduler_state_dict"]
        )

        start_epoch = checkpoint["epoch"] + 1

        best_val_dice = checkpoint["best_val_dice"]

        epochs_without_improvement = checkpoint[
            "epochs_without_improvement"
        ]

        history = checkpoint["history"]

        torch.set_rng_state(
            checkpoint["torch_rng_state"]
        )

        if DEVICE.type == "cuda":
            torch.cuda.set_rng_state_all(
                checkpoint["cuda_rng_states"]
            )

        save_history(history, history_path)

        print("Resuming from epoch:", start_epoch)

    if start_epoch > args.epochs:

        print("Requested epochs already completed.")
        return

    if (
        epochs_without_improvement
        >= EARLY_STOPPING_PATIENCE
    ):
        print("Experiment already reached early stopping.")
        return

    print("Experiment:", EXPERIMENT_NAME)
    print("Device:", DEVICE)
    print("Maximum epochs:", args.epochs)
    print("Train batches:", len(train_loader))
    print("Val batches:", len(val_loader))

    for epoch in range(start_epoch, args.epochs + 1):

        start_time = time.perf_counter()

        current_lr = optimizer.param_groups[0]["lr"]

        print(f"\n{'=' * 50}")
        print(f"Epoch {epoch}/{args.epochs}")
        print(f"Learning rate: {current_lr:.8f}")
        print("=" * 50)

        train_metrics = run_epoch(
            model,
            train_loader,
            criterion,
            optimizer
        )

        val_metrics = run_epoch(
            model,
            val_loader,
            criterion
        )

        elapsed = time.perf_counter() - start_time

        val_dice = val_metrics["dice"]

        improved = val_dice > best_val_dice

        if improved:

            best_val_dice = val_dice

            epochs_without_improvement = 0

        else:

            epochs_without_improvement += 1

        scheduler.step(val_dice)

        next_lr = optimizer.param_groups[0]["lr"]

        record = {
            "epoch": epoch,
            "learning_rate": current_lr,
            "next_learning_rate": next_lr
        }

        for key, value in train_metrics.items():
            record[f"train_{key}"] = value

        for key, value in val_metrics.items():
            record[f"val_{key}"] = value

        record["epoch_seconds"] = elapsed

        history.append(record)

        checkpoint = {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "best_val_dice": best_val_dice,
            "epochs_without_improvement": (
                epochs_without_improvement
            ),
            "val_metrics": val_metrics,
            "threshold": THRESHOLD,
            "history": history,
            "torch_rng_state": torch.get_rng_state(),
            "cuda_rng_states": (
                torch.cuda.get_rng_state_all()
                if DEVICE.type == "cuda"
                else []
            ),
        }

        if improved:

            save_checkpoint(checkpoint, best_path)

            print("New best model saved.")

        save_checkpoint(checkpoint, last_path)

        save_history(history, history_path)

        print("\nEpoch results:")

        for key in train_metrics:

            print(
                f"{key:10s} | "
                f"Train: {train_metrics[key]:.4f} | "
                f"Val: {val_metrics[key]:.4f}"
            )

        print(f"Epoch time: {elapsed:.2f} seconds")

        print(
            f"Best validation Dice: "
            f"{best_val_dice:.4f}"
        )

        print(
            "Epochs without improvement:",
            epochs_without_improvement
        )

        if next_lr < current_lr:

            print(
                f"Learning rate reduced: "
                f"{current_lr:.8f} -> {next_lr:.8f}"
            )

        if (
            epochs_without_improvement
            >= EARLY_STOPPING_PATIENCE
        ):

            print("\nEarly stopping triggered.")
            break

    print("\nTraining completed.")

    print(
        f"Best validation Dice: "
        f"{best_val_dice:.4f}"
    )

    print("Best model:", best_path)
    print("Last model:", last_path)
    print("Training history:", history_path)


if __name__ == "__main__":
    main()
