
import torch

from config import (
    DEVICE,
    SEED,
    LEARNING_RATE,
    WEIGHT_DECAY,
)

from dataset import build_dataloaders
from model import build_model
from losses import BCEDiceLoss
from metrics import confusion_counts, calculate_metrics


def main():

    # 1. Initialize training components
    torch.manual_seed(SEED)

    train_loader, _, _ = build_dataloaders()

    model = build_model().to(DEVICE)

    criterion = BCEDiceLoss().to(DEVICE)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY
    )

    model.train()

    print("Device:", DEVICE)
    print("Optimizer:", type(optimizer).__name__)
    print("Training mode:", model.training)

    # 2. Load a real training batch
    for images, masks in train_loader:
        if masks.any().item():
            break
    else:
        raise RuntimeError("No positive batch found")

    images = images.to(DEVICE, non_blocking=True)
    masks = masks.to(DEVICE, non_blocking=True)

    print("Images device:", images.device)
    print("Masks device:", masks.device)

    print("Images shape:", images.shape)
    print("Masks shape:", masks.shape)

    print("Tumor pixels:", masks.sum().item())

    if DEVICE.type == "cuda":
        torch.cuda.reset_peak_memory_stats()

    # 3. Save weights before training
    parameter = next(
        p for p in model.parameters()
        if p.requires_grad
    )

    weights_before = parameter.detach().clone()

    # 4. Clear previous gradients
    optimizer.zero_grad(set_to_none=True)

    # 5. Forward pass
    logits = model(images)

    assert logits.shape == masks.shape

    # 6. Calculate loss
    loss = criterion(logits, masks)

    print("Logits shape:", logits.shape)
    print("Training loss:", loss.item())

    assert torch.isfinite(loss).item()

    # 7. Backward pass
    loss.backward()

    gradients = [
        p.grad
        for p in model.parameters()
        if p.grad is not None
    ]

    assert gradients, "No gradients found"

    finite_gradients = all(
        torch.isfinite(grad).all().item()
        for grad in gradients
    )

    print("Gradient tensors:", len(gradients))
    print("Finite gradients:", finite_gradients)

    assert finite_gradients

    # 8. Update model weights
    optimizer.step()

    # 9. Verify weight updates
    weights_after = parameter.detach()

    weight_change = (
        weights_after - weights_before
    ).abs().max().item()

    print("Weights updated:", weight_change > 0)
    print("Maximum weight change:", weight_change)

    assert weight_change > 0

    # 10. Calculate batch metrics
    counts = confusion_counts(logits, masks)
    metrics = calculate_metrics(counts)

    print("\nBatch metrics:")

    for name, value in metrics.items():
        print(f"{name}: {value:.4f}")

    # 11. Measure GPU memory
    if DEVICE.type == "cuda":

        allocated = (
            torch.cuda.max_memory_allocated()
            / 1024**3
        )

        reserved = (
            torch.cuda.max_memory_reserved()
            / 1024**3
        )

        print(f"\nPeak allocated: {allocated:.3f} GiB")
        print(f"Peak reserved: {reserved:.3f} GiB")

    print("\nTraining smoke test completed.")


if __name__ == "__main__":
    main()
