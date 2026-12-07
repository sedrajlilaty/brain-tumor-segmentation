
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


def save_checkpoint(model, optimizer, epoch, val_metrics):

    checkpoint = {
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "val_metrics": val_metrics,
        "threshold": THRESHOLD,
    }

    checkpoint_path = MODELS_DIR / "best_model.pth"

    torch.save(checkpoint, checkpoint_path)

    print("Best model saved:", checkpoint_path)


def save_history(history):

    history_path = OUTPUTS_DIR / "training_history.csv"

    with open(
        history_path,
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


def main():

    set_seed(SEED)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    train_loader, val_loader, _ = build_dataloaders()

    model = build_model().to(DEVICE)

    criterion = BCEDiceLoss().to(DEVICE)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY
    )

    best_val_dice = float("-inf")

    history = []

    print("Device:", DEVICE)
    print("Epochs:", NUM_EPOCHS)
    print("Learning rate:", LEARNING_RATE)
    print("Train batches:", len(train_loader))
    print("Val batches:", len(val_loader))

    for epoch in range(1, NUM_EPOCHS + 1):

        start_time = time.perf_counter()

        print(f"\n{'=' * 50}")
        print(f"Epoch {epoch}/{NUM_EPOCHS}")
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

        print("\nEpoch results:")

        for key in train_metrics:

            print(
                f"{key:10s} | "
                f"Train: {train_metrics[key]:.4f} | "
                f"Val: {val_metrics[key]:.4f}"
            )

        print(f"Epoch time: {elapsed:.2f} seconds")

        if val_metrics["dice"] > best_val_dice:

            best_val_dice = val_metrics["dice"]

            save_checkpoint(
                model,
                optimizer,
                epoch,
                val_metrics
            )

        record = {"epoch": epoch}

        for key, value in train_metrics.items():
            record[f"train_{key}"] = value

        for key, value in val_metrics.items():
            record[f"val_{key}"] = value

        record["epoch_seconds"] = elapsed

        history.append(record)

        save_history(history)

    print("\nTraining completed.")
    print(f"Best validation Dice: {best_val_dice:.4f}")


if __name__ == "__main__":
    main()
