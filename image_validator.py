# -*- coding: utf-8 -*-
"""
KrishiMitra AI — Leaf Image Quality & Validity Checker
Detects blurry images (Laplacian variance) and non-leaf images (foliage color & texture check)
using pure NumPy + Pillow so it runs reliably in both local and serverless environments.
"""

import numpy as np
from PIL import Image

# Guard against decompression-bomb DoS images
Image.MAX_IMAGE_PIXELS = 16_000_000


def validate_leaf_image(image_path: str, blur_threshold: float = 35.0, min_leaf_ratio: float = 0.08):
    """
    Validates that the uploaded image is:
      1. Readable as an image
      2. Sufficiently sharp (not blurry)
      3. Likely contains a plant/crop leaf (not a face, document, screenshot, or blank surface)

    Returns:
      {"valid": True, "sharpness": float, "leaf_ratio": float}
      or
      {"valid": False, "error_type": "blur_image" | "not_leaf" | "invalid_file", "error": str}
    """
    try:
        with Image.open(image_path) as probe:
            probe.verify()
        with Image.open(image_path) as img:
            if img.format not in ("JPEG", "PNG", "WEBP"):
                return {
                    "valid": False,
                    "error_type": "invalid_file",
                    "error": "Unsupported or spoofed image format. Please upload a valid JPG, PNG, or WEBP leaf photo."
                }
            rgb = img.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
            arr = np.asarray(rgb, dtype=np.float32)
    except Exception:
        return {
            "valid": False,
            "error_type": "invalid_file",
            "error": "Could not read image file. Please upload a valid JPG, PNG, or WEBP photo."
        }

    # 1. Blur Detection via 2D Laplacian Variance on grayscale
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    laplacian = (
        -4.0 * gray[1:-1, 1:-1]
        + gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
    )
    sharpness = float(np.var(laplacian))

    if sharpness < blur_threshold:
        return {
            "valid": False,
            "error_type": "blur_image",
            "sharpness": round(sharpness, 2),
            "error": "Blur image detected: the photo is out of focus. Please capture or upload a clear, sharp leaf image."
        }

    # 2. Leaf / Foliage Color Presence Check (healthy green + diseased yellow/olive/brown)
    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]

    # Healthy green foliage
    green_mask = (g > r + 4) & (g > b + 8) & (g > 35)
    # Diseased / chlorotic / blight leaf hues (yellow-green, olive, warm brown)
    diseased_leaf_mask = (
        (r >= g) & (g > b + 12) & (r - g < 55) & (r > 55) & (g > 45)
    )
    leaf_ratio = float(np.mean(green_mask | diseased_leaf_mask))

    if leaf_ratio < min_leaf_ratio:
        return {
            "valid": False,
            "error_type": "not_leaf",
            "leaf_ratio": round(leaf_ratio, 3),
            "error": "Not a valid leaf image. Please upload a clear photo of a crop leaf."
        }

    return {
        "valid": True,
        "sharpness": round(sharpness, 2),
        "leaf_ratio": round(leaf_ratio, 3),
    }
