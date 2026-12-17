"""
matte.py -- soft background matting without a neural model.

Works on the case a small shop actually has: a product shot on a plain or
near-plain background. Estimates the background colour from the frame border,
turns colour distance into a soft alpha ramp, drops specks, decontaminates the
edge (so no white halo survives on a dark product) and feathers the result.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage


def _border_pixels(arr):
    h, w, _ = arr.shape
    pad = max(2, min(h, w) // 100)
    return np.concatenate([
        arr[:pad].reshape(-1, 3),
        arr[-pad:].reshape(-1, 3),
        arr[:, :pad].reshape(-1, 3),
        arr[:, -pad:].reshape(-1, 3),
    ])


def soft_alpha(img, tightness=1.0, keep_ratio=0.02):
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    border = _border_pixels(arr)
    bg = np.median(border, axis=0)
    noise = float(np.percentile(np.linalg.norm(border - bg, axis=1), 95))
    lo = noise + 6.0 * tightness          # definitely background
    hi = lo + 46.0 * tightness            # definitely product
    dist = np.linalg.norm(arr - bg, axis=1 - 1 if False else 2)
    alpha = np.clip((dist - lo) / max(hi - lo, 1e-3), 0.0, 1.0)

    # drop specks: keep components at least keep_ratio of the largest one
    solid = alpha > 0.5
    labels, n = ndimage.label(solid)
    if n:
        sizes = ndimage.sum(solid, labels, range(1, n + 1))
        biggest = sizes.max()
        keep = {i + 1 for i, s in enumerate(sizes) if s >= biggest * keep_ratio}
        mask = np.isin(labels, list(keep))
        alpha = alpha * mask

    # close pinholes inside the product
    alpha = ndimage.binary_closing(alpha > 0.5, iterations=2).astype(np.float32) * (alpha > 0.05)

    # feather
    alpha = ndimage.gaussian_filter(alpha, sigma=1.0)
    return np.clip(alpha, 0.0, 1.0), arr


def decontaminate(arr, alpha):
    """Replace the colour of semi-transparent edge pixels with the nearest solid pixel colour."""
    solid = alpha > 0.92
    if not solid.any():
        return arr
    _, (iy, ix) = ndimage.distance_transform_edt(~solid, return_indices=True)
    clean = arr[iy, ix]
    edge = (alpha > 0.02) & (alpha <= 0.92)
    out = arr.copy()
    out[edge] = clean[edge]
    return out


def cutout(img, tightness=1.0):
    alpha, arr = soft_alpha(img, tightness=tightness)
    rgb = decontaminate(arr, alpha)
    rgba = np.dstack([rgb, alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")
