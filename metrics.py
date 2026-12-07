import torch


@torch.no_grad()
def confusion_counts(logits, targets, threshold=0.5):

    probabilities = torch.sigmoid(logits)

    predictions = probabilities >= threshold
    targets = targets >= 0.5

    tp = (predictions & targets).sum().item()
    fp = (predictions & ~targets).sum().item()
    fn = (~predictions & targets).sum().item()
    tn = (~predictions & ~targets).sum().item()

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn
    }


def safe_divide(numerator, denominator):

    if denominator == 0:
        return 0.0

    return numerator / denominator


def calculate_metrics(counts):

    tp = counts["tp"]
    fp = counts["fp"]
    fn = counts["fn"]
    tn = counts["tn"]

    dice = safe_divide(
        2 * tp, 2 * tp + fp + fn
    )

    iou = safe_divide(
        tp, tp + fp + fn
    )

    precision = safe_divide(
        tp, tp + fp
    )

    recall = safe_divide(
        tp, tp + fn
    )

    accuracy = safe_divide(
        tp + tn, tp + tn + fp + fn
    )

    return {
        "dice": dice,
        "iou": iou,
        "precision": precision,
        "recall": recall,
        "accuracy": accuracy
    }


if __name__ == "__main__":

    from config import DEVICE

    targets = torch.zeros(
        (1, 1, 256, 256),
        device=DEVICE
    )

    targets[:, :, 100:150, 100:150] = 1.0

    good_logits = targets * 20.0 - 10.0

    bad_logits = -good_logits

    background_logits = torch.full_like(
        targets, -10.0
    )

    cases = {
        "Perfect prediction": good_logits,
        "Opposite prediction": bad_logits,
        "Background only": background_logits
    }

    for name, logits in cases.items():

        counts = confusion_counts(logits, targets)
        metrics = calculate_metrics(counts)

        print(f"\n{name}")
        print("Counts:", counts)

        for key, value in metrics.items():
            print(f"{key}: {value:.4f}")