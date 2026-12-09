"""Generate TIFFs for FE-002 visual verification from synthetic teaching art."""
from pathlib import Path

import cv2
import numpy as np


root = Path(__file__).resolve().parents[2]
output = root / "outputs" / "fe-002"
output.mkdir(parents=True, exist_ok=True)

art = root / "frontend" / "public" / "illustrations" / "synthetic-slice.webp"
source = cv2.resize(cv2.imread(str(art), cv2.IMREAD_GRAYSCALE), (256, 256))
y, x = np.mgrid[:256, :256]
radius = ((x - 152) / 24) ** 2 + ((y - 124) / 20) ** 2
blend = np.clip((1 - radius) * 3, 0, 1)
flair = (source * (1 - blend) + 219 * blend).astype(np.uint8)
positive = np.stack((source, flair, source), axis=2)

for name, image in (("positive", positive), ("empty", np.zeros_like(positive))):
    if not cv2.imwrite(str(output / f"synthetic-{name}.tiff"), image):
        raise RuntimeError("Failed to write synthetic TIFF.")
