"""Generate the synthetic teaching slice and its hand-defined target overlay."""
from pathlib import Path
from PIL import Image
import numpy as np

side = 420
scale = np.linspace(-1, 1, side)
x, y = np.meshgrid(scale, scale)
rng = np.random.default_rng(503)
angle = np.arctan2(y, x)
radius = np.sqrt((x / .78)**2 + (y / .89)**2)
surface = radius + .045 * np.cos(12 * angle) + .025 * np.sin(23 * angle)
texture = rng.normal(0, 3.4, x.shape)
folds = 5 * np.sin(15 * angle + 13 * radius) + 4 * np.sin(32 * angle - 12 * radius)
tissue = 101 + 22 * np.exp(-((surface - .88) / .07)**2) + folds * np.clip((radius - .45)*2,0,1)
tissue -= 49 * np.exp(-(x / .035)**2) * np.clip((abs(y) - .15)*3,0,1)
for hemi in (-1, 1):
    cx = hemi * (.115 + .30 * y)
    ventricles = ((x-cx)/.055)**2 + ((y+.02)/.25)**2
    tissue -= 56 * np.exp(-ventricles * 1.4)
    tissue -= 17 * np.exp(-((x-hemi*.22)/.19)**2-((y-.3)/.25)**2)
q = ((x-.32)/.26)**2 + ((y+.13)/.19)**2
target = q + .10*np.sin(22*y) + .12*np.cos(18*x-10*y)
tissue += 54 * np.exp(-q * 1.6) + 20 * np.exp(-((target-.46)/.66)**2)
tissue = np.where(surface < .98, tissue, np.where(radius < 1.07, 44, 5))
tissue += 34 * np.exp(-((radius-1.025)/.013)**2) + texture
pixels = np.clip(tissue, 0, 255).astype(np.uint8)
image = np.repeat(pixels[:,:,None], 3, axis=2)
overlay = image.copy()
mask = target < .65
overlay[mask] = overlay[mask]*.55 + np.array([106,221,163])*.45
overlay[(target > .61) & mask] = [173,251,205]
out = Path(__file__).resolve().parents[1] / 'public' / 'illustrations'
Image.fromarray(image).save(out / 'synthetic-slice.webp', quality=89)
Image.fromarray(overlay).save(out / 'synthetic-overlay.webp', quality=89)
