import segmentation_models_pytorch as smp

from config import (
    ENCODER_NAME,
    ENCODER_WEIGHTS,
    IN_CHANNELS,
    NUM_CLASSES,
)


def build_model(*, encoder_weights=ENCODER_WEIGHTS):

    model = smp.Unet(
        encoder_name=ENCODER_NAME,
        encoder_weights=encoder_weights,
        in_channels=IN_CHANNELS,
        classes=NUM_CLASSES,
        activation=None
    )

    return model


if __name__ == "__main__":

    import torch
    from config import DEVICE

    model = build_model().to(DEVICE)
    model.eval()

    dummy_input = torch.randn(
        1, 3, 256, 256,
        device=DEVICE
    )

    with torch.inference_mode():
        output = model(dummy_input)

    total_params = sum(
        p.numel() for p in model.parameters()
    )

    trainable_params = sum(
        p.numel()
        for p in model.parameters()
        if p.requires_grad
    )

    print("Device:", DEVICE)
    print("Input shape:", dummy_input.shape)
    print("Output shape:", output.shape)
    print("Total parameters:", f"{total_params:,}")
    print("Trainable parameters:", f"{trainable_params:,}")
    print("Output min:", output.min().item())
    print("Output max:", output.max().item())
    print("Finite output:", torch.isfinite(output).all().item())
