"""Export allowlisted Baseline V1 aggregates. Run from the repository root."""
import csv
import json
import re
from pathlib import Path

root = Path("outputs/baseline_resnet18_v1")
context = Path("PROJECT_CONTEXT.md").read_text(encoding="utf-8")
progress = Path("PROGRESS.md").read_text(encoding="utf-8")


def number(document, pattern):
    return float(re.search(pattern, document).group(1))


def table(label):
    return number(context, rf"\| {label} \| ([\d.]+)")


def pair(label, document):
    match = re.search(rf"\| {label} \| (\d+) \| (\d+) \|", document)
    return list(map(int, match.groups()))


test = json.loads((root / "test_metrics.json").read_text())
with (root / "training_history.csv").open(newline="") as source:
    fields = ("epoch", "train_dice", "val_dice", "train_loss", "val_loss", "learning_rate", "next_learning_rate")
    history = [{key: float(row[key]) for key in fields} for row in csv.DictReader(source)]

runtime = []
for device, hardware in enumerate(("AMD Ryzen 5 4600H", "NVIDIA GeForce GTX 1650 Ti")):
    entry = {"device": ("CPU", "CUDA")[device], "hardware": hardware}
    for key, label in (("inference", "Warm inference"), ("request", "Warm end-to-end")):
        cells = re.search(rf"\| {label} median / P95 \(ms\) \| ([\d.]+) / ([\d.]+) \| ([\d.]+) / ([\d.]+)", progress)
        entry[key] = [float(cells.group(2 * device + i)) for i in (1, 2)]
    runtime.append(entry)

snapshot = {
    "schemaVersion": 1,
    "experiment": "baseline_resnet18_v1",
    "parameters": int(re.search(r"Total parameters: ([\d,]+)", context).group(1).replace(",", "")),
    "test": {
        **{key: test[key] for key in ("checkpoint_epoch", "best_validation_dice", "test_samples", "positive_slices", "negative_slices")},
        **{key: test["metrics"][key] for key in ("dice", "iou", "precision", "recall")},
    },
    "history": history,
    "earlyStop": number(context, r"Completed epochs: (\d+)"),
    "dataset": {
        "patients": table("Patients"), "slices": table("MRI slices"),
        "positive": table("Positive slices"), "empty": table("Empty masks"),
        "foregroundPercent": table("Positive pixel percentage"),
        "splits": [{"name": name, "patients": counts[0], "slices": counts[1]}
                   for name, counts in ((name, pair(name, context)) for name in ("Train", "Validation", "Test"))],
    },
    "failures": {
        "missed": number(context, r"Completely missed positive slices: (\d+)"),
        "falsePositive": number(context, r"Negative slices with false positive predictions: (\d+)"),
        "patientsWithMisses": number(context, r"Patients with at least one missed positive slice: (\d+)"),
        "dice": {key: table(label) for key, label in (
            ("mean", "Macro patient Dice"), ("median", "Median patient Dice"),
            ("std", "Patient Dice standard deviation"), ("min", "Minimum patient Dice"),
            ("max", "Maximum patient Dice"))},
    },
    "runtime": runtime,
}

assert test["experiment"] == snapshot["experiment"]
assert snapshot["test"]["checkpoint_epoch"] == max(history, key=lambda row: row["val_dice"])["epoch"]
assert snapshot["dataset"]["slices"] == sum(split["slices"] for split in snapshot["dataset"]["splits"])
Path("frontend/src/baseline-research.v1.json").write_text(
    json.dumps(snapshot, indent=2, allow_nan=False) + "\n", encoding="utf-8"
)
