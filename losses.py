import torch
import torch.nn as nn


class DiceLoss(nn.Module):

    def __init__(self, smooth=1e-6):
        super().__init__()
        self.smooth = smooth

    def forward(self, logits, targets):

        probabilities = torch.sigmoid(logits)

        probabilities = probabilities.reshape(-1)
        targets = targets.reshape(-1)

        intersection = (probabilities * targets).sum()

        dice = (
            2.0 * intersection + self.smooth
        ) / (
            probabilities.sum()
            + targets.sum()
            + self.smooth
        )

        return 1.0 - dice


class BCEDiceLoss(nn.Module):

    def __init__(self, bce_weight=0.5, dice_weight=0.5):
        super().__init__()

        self.bce_weight = bce_weight
        self.dice_weight = dice_weight

        self.bce = nn.BCEWithLogitsLoss()
        self.dice = DiceLoss()

    def forward(self, logits, targets):

        bce_loss = self.bce(logits, targets)
        dice_loss = self.dice(logits, targets)

        total_loss = (
            self.bce_weight * bce_loss
            + self.dice_weight * dice_loss
        )

        return total_loss


if __name__ == "__main__":

    from config import DEVICE

    criterion = BCEDiceLoss().to(DEVICE)

    targets = torch.zeros(
        (1, 1, 256, 256),
        device=DEVICE
    )

    targets[:, :, 100:150, 100:150] = 1.0

    good_logits = targets * 20.0 - 10.0
    bad_logits = -good_logits

    random_logits = torch.randn(
        targets.shape,
        device=DEVICE,
        requires_grad=True
    )

    good_loss = criterion(good_logits, targets)
    bad_loss = criterion(bad_logits, targets)
    random_loss = criterion(random_logits, targets)

    print("Device:", DEVICE)
    print("Good prediction loss:", good_loss.item())
    print("Bad prediction loss:", bad_loss.item())
    print("Random prediction loss:", random_loss.item())

    random_loss.backward()

    print("Gradient exists:", random_logits.grad is not None)

    print(
        "Finite gradients:",
        torch.isfinite(random_logits.grad).all().item()
    )