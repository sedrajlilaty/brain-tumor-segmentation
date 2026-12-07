import csv
from pathlib import Path

import cv2
import numpy as np
import torch

from torch.utils.data import Dataset, DataLoader

from config import (
    PROJECT_ROOT,
    MANIFEST_PATH,
    BATCH_SIZE,
    NUM_WORKERS,
)


class BrainTumorDataset(Dataset):

    def __init__(
        self,
        project_root,
        manifest_path,
        split,
        augment=False
    ):

        self.project_root = Path(project_root)
        self.manifest_path = Path(manifest_path)
        self.split = split
        self.augment = augment
        self.records = []

        if split not in {"train", "val", "test"}:
            raise ValueError(f"Invalid split: {split}")

        with open(
            self.manifest_path,
            "r",
            newline="",
            encoding="utf-8"
        ) as file:

            reader = csv.DictReader(file)

            for record in reader:

                if record["split"] == self.split:
                    self.records.append(record)

        if not self.records:
            raise ValueError(f"Empty dataset: {split}")

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):

        record = self.records[index]

        image_path = self.project_root / record["image_path"]
        mask_path = self.project_root / record["mask_path"]

        image = cv2.imread(
            str(image_path),
            cv2.IMREAD_UNCHANGED
        )

        mask = cv2.imread(
            str(mask_path),
            cv2.IMREAD_UNCHANGED
        )

        if image is None or mask is None:
            raise RuntimeError(
                f"Failed to load sample: {image_path}"
            )

        image = image.astype(np.float32) / 255.0
        mask = (mask == 255).astype(np.float32)

        image = torch.from_numpy(image)
        image = image.permute(2, 0, 1).contiguous()

        mask = torch.from_numpy(mask).unsqueeze(0)

        if self.augment:

            if torch.rand(1).item() < 0.5:

                image = torch.flip(image, dims=[2])
                mask = torch.flip(mask, dims=[2])

        return image, mask

def build_dataloaders():

    train_dataset = BrainTumorDataset(
        PROJECT_ROOT,
        MANIFEST_PATH,
        split="train",
        augment=True
    )

    val_dataset = BrainTumorDataset(
        PROJECT_ROOT,
        MANIFEST_PATH,
        split="val",
        augment=False
    )

    test_dataset = BrainTumorDataset(
        PROJECT_ROOT,
        MANIFEST_PATH,
        split="test",
        augment=False
    )

    train_loader = DataLoader(
        train_dataset,
        batch_size=BATCH_SIZE,
        shuffle=True,
        num_workers=NUM_WORKERS,
        pin_memory=torch.cuda.is_available()
    )

    val_loader = DataLoader(
        val_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False,
        num_workers=NUM_WORKERS,
        pin_memory=torch.cuda.is_available()
    )

    test_loader = DataLoader(
        test_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False,
        num_workers=NUM_WORKERS,
        pin_memory=torch.cuda.is_available()
    )

    return train_loader, val_loader, test_loader
if __name__ == "__main__":

    train_loader, val_loader, test_loader = build_dataloaders()

    print("Train samples:", len(train_loader.dataset))
    print("Val samples:", len(val_loader.dataset))
    print("Test samples:", len(test_loader.dataset))

    print("\nTrain batches:", len(train_loader))
    print("Val batches:", len(val_loader))
    print("Test batches:", len(test_loader))

    images, masks = next(iter(train_loader))

    print("\nImages shape:", images.shape)
    print("Masks shape:", masks.shape)

    print("Images dtype:", images.dtype)
    print("Masks dtype:", masks.dtype)

    print("Images device:", images.device)
    print("Masks device:", masks.device)

    print("Images pinned:", images.is_pinned())
    print("Masks pinned:", masks.is_pinned())

    print("Image min:", images.min().item())
    print("Image max:", images.max().item())

    print("Mask values:", torch.unique(masks))

    print("Finite images:", torch.isfinite(images).all().item())
    print("Finite masks:", torch.isfinite(masks).all().item())