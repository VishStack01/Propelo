"""Draws the two cloud layers behind the prices. Each repeats in both directions without a seam, so it can drift for ever.

python3 design/sky/clouds.py    writes website/assets/home/clouds-far.webp and clouds-near.webp
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[2] / "website/assets/home"
W, H = 1200, 900


def noise(seed: int, slope: float, stretch: float) -> np.ndarray:
    """Soft noise that wraps round at the edges, because it is made of whole waves."""
    fy, fx = np.fft.fftfreq(H)[:, None] * H * stretch, np.fft.rfftfreq(W)[None, :] * W
    size = np.hypot(fx, fy)
    size[0, 0] = 1
    wave = np.fft.rfft2(np.random.default_rng(seed).standard_normal((H, W))) / size ** slope
    wave[0, 0] = 0
    n = np.fft.irfft2(wave, s=(H, W))
    return (n - n.mean()) / n.std()


def step(a: float, b: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def layer(name: str, seed: int, slope: float, stretch: float, low: float, high: float) -> None:
    n = noise(seed, slope, stretch)
    body = step(low, high, n)
    light = np.clip(.5 + (n - np.roll(n, -18, axis=0)) * 1.3, 0, 1)[..., None]      # lit from above
    shade, lit = np.array([214, 196, 246.]), np.array([255, 252, 247.])
    rgba = np.dstack([shade + (lit - shade) * light, body * 255]).astype("uint8")
    Image.fromarray(rgba, "RGBA").save(OUT / f"{name}.webp", quality=52, alpha_quality=60, method=6)


layer("clouds-far", 7, 1.7, .62, .35, 2.2)
layer("clouds-near", 41, 1.95, .55, .55, 1.7)
