"""Computer Vision feature extraction and visual similarity scoring using Pillow + NumPy."""

from __future__ import annotations

import colorsys
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "Black": (28, 30, 36),
    "White": (242, 244, 248),
    "Silver": (182, 188, 198),
    "Gray": (118, 124, 134),
    "Navy Blue": (30, 58, 118),
    "Blue": (45, 115, 225),
    "Cyan": (30, 175, 200),
    "Green": (38, 148, 88),
    "Yellow": (235, 192, 42),
    "Orange": (235, 120, 40),
    "Red": (210, 52, 58),
    "Pink": (225, 105, 155),
    "Purple": (132, 72, 200),
    "Brown": (132, 84, 52),
}


def _nearest_color_name(r: int, g: int, b: int) -> str:
    best_name = "Gray"
    best_dist = float("inf")
    for name, (cr, cg, cb) in NAMED_COLORS.items():
        dist = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def compute_dhash(image: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) as a 16-char hex string."""
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = diff.flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bool(bit))
    return f"{value:016x}"


def hamming_similarity(hex_a: str, hex_b: str) -> float:
    """Return normalized similarity [0.0, 1.0] between two 64-bit hex hashes."""
    if not hex_a or not hex_b or len(hex_a) != len(hex_b):
        return 0.0
    xor_val = int(hex_a, 16) ^ int(hex_b, 16)
    distance = xor_val.bit_count()
    total_bits = len(hex_a) * 4
    return max(0.0, 1.0 - (distance / total_bits))


def compute_color_histogram(image: Image.Image) -> tuple[list[float], str]:
    """Compute a 24-bin normalized HSV+RGB color signature and dominant color name."""
    small = image.convert("RGB").resize((96, 96), Image.Resampling.LANCZOS)
    arr = np.asarray(small, dtype=np.float32) / 255.0

    # Filter out near-background extreme white/transparent margins if object is centered
    flat = arr.reshape(-1, 3)
    # 12 hue bins + 6 saturation/value bins + 6 RGB channel quantiles = 24 floats
    hsv_list = [colorsys.rgb_to_hsv(float(r), float(g), float(b)) for r, g, b in flat[::2]]
    hsv = np.asarray(hsv_list, dtype=np.float32)

    hue_hist, _ = np.histogram(hsv[:, 0], bins=12, range=(0.0, 1.0))
    val_hist, _ = np.histogram(hsv[:, 2], bins=6, range=(0.0, 1.0))

    hue_norm = hue_hist.astype(np.float32) / max(1.0, float(hue_hist.sum()))
    val_norm = val_hist.astype(np.float32) / max(1.0, float(val_hist.sum()))

    # Mean & std of RGB channels
    rgb_mean = flat.mean(axis=0)
    rgb_std = flat.std(axis=0)

    # Dominant color from central 50% crop, prioritizing foreground pixels that differ from the outer border
    h, w, _ = arr.shape
    border_pixels = np.concatenate(
        [arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]],
        axis=0,
    )
    bg_median = np.median(border_pixels, axis=0)
    center = arr[h // 4 : 3 * h // 4, w // 4 : 3 * w // 4].reshape(-1, 3)
    dists = np.linalg.norm(center - bg_median, axis=1)
    fg_pixels = center[dists > 0.12]
    sample_pixels = fg_pixels if len(fg_pixels) >= 20 else center
    mean_c = np.median(sample_pixels, axis=0) * 255.0
    dominant_color = _nearest_color_name(int(mean_c[0]), int(mean_c[1]), int(mean_c[2]))

    vec = np.concatenate([hue_norm, val_norm, rgb_mean, rgb_std])
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec = vec / norm
    return [round(float(x), 5) for x in vec], dominant_color


def extract_image_features(image_path: Path) -> dict[str, Any]:
    """Extract dHash, color histogram vector, and dominant color from an image file."""
    with Image.open(image_path) as img:
        dhash = compute_dhash(img)
        hist, dominant_color = compute_color_histogram(img)
        return {
            "dhash": dhash,
            "histogram": hist,
            "dominant_color": dominant_color,
            "width": img.width,
            "height": img.height,
        }


def cosine_similarity_vec(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    na = math.sqrt(sum(a * a for a in vec_a))
    nb = math.sqrt(sum(b * b for b in vec_b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def compare_visual(
    features_a_json: str | None,
    features_b_json: str | None,
    color_a: str | None = None,
    color_b: str | None = None,
) -> tuple[float, str | None]:
    """Return visual similarity [0.0, 1.0] and an optional human-readable explanation."""
    feat_a = json.loads(features_a_json) if features_a_json else None
    feat_b = json.loads(features_b_json) if features_b_json else None

    if feat_a and feat_b:
        hist_sim = cosine_similarity_vec(feat_a.get("histogram", []), feat_b.get("histogram", []))
        hash_sim = hamming_similarity(feat_a.get("dhash", ""), feat_b.get("dhash", ""))
        score = 0.65 * hist_sim + 0.35 * hash_sim
        dom_a = (color_a or feat_a.get("dominant_color") or "").strip().lower()
        dom_b = (color_b or feat_b.get("dominant_color") or "").strip().lower()
        if dom_a and dom_b and dom_a == dom_b:
            score = min(1.0, score + 0.08)
            reason = f"Strong visual & {dom_a} color match ({int(round(score * 100))}%)"
        elif score >= 0.65:
            reason = f"High visual histogram & perceptual similarity ({int(round(score * 100))}%)"
        else:
            reason = None
        return round(score, 4), reason

    # Fallback: text-declared color comparison when only 0 or 1 image exists
    ca = (color_a or "").strip().lower()
    cb = (color_b or "").strip().lower()
    if ca and cb:
        if ca == cb:
            return 0.80, f"Matching color attribute ({color_a})"
        if ca in cb or cb in ca:
            return 0.62, f"Similar color tone ({color_a} / {color_b})"
        return 0.15, None

    return 0.35, None


def generate_seed_thumbnail(
    output_path: Path,
    label: str,
    bg_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
    shape: str = "rounded",
) -> None:
    """Create a clean illustrated PNG thumbnail for seeded items so real CV features work out-of-the-box."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (320, 240), (244, 246, 250))
    draw = ImageDraw.Draw(img)

    # Subtle studio card backdrop
    draw.rectangle([16, 16, 304, 224], fill=(235, 239, 246), outline=(215, 222, 232), width=2)

    cx, cy = 160, 112
    if shape == "circle":
        draw.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=bg_rgb, outline=accent_rgb, width=5)
        draw.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=accent_rgb)
    elif shape == "bottle":
        draw.rounded_rectangle([cx - 28, cy - 62, cx + 28, cy + 64], radius=14, fill=bg_rgb, outline=accent_rgb, width=4)
        draw.rectangle([cx - 14, cy - 76, cx + 14, cy - 60], fill=accent_rgb)
    elif shape == "card":
        draw.rounded_rectangle([cx - 72, cy - 44, cx + 72, cy + 44], radius=10, fill=bg_rgb, outline=accent_rgb, width=4)
        draw.rectangle([cx - 54, cy - 22, cx - 18, cy + 16], fill=accent_rgb)
        draw.rectangle([cx - 6, cy - 18, cx + 54, cy - 8], fill=accent_rgb)
        draw.rectangle([cx - 6, cy + 2, cx + 40, cy + 10], fill=(220, 226, 236))
    elif shape == "laptop":
        draw.rounded_rectangle([cx - 74, cy - 48, cx + 74, cy + 34], radius=8, fill=bg_rgb, outline=accent_rgb, width=4)
        draw.rectangle([cx - 88, cy + 36, cx + 88, cy + 48], fill=accent_rgb)
    elif shape == "bag":
        draw.rounded_rectangle([cx - 52, cy - 46, cx + 52, cy + 56], radius=18, fill=bg_rgb, outline=accent_rgb, width=4)
        draw.arc([cx - 24, cy - 68, cx + 24, cy - 24], start=180, end=360, fill=accent_rgb, width=5)
        draw.rectangle([cx - 34, cy + 4, cx + 34, cy + 36], fill=accent_rgb)
    else:
        draw.rounded_rectangle([cx - 56, cy - 46, cx + 56, cy + 46], radius=16, fill=bg_rgb, outline=accent_rgb, width=4)
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=accent_rgb)

    font = ImageFont.load_default()
    draw.text((28, 198), label[:34], fill=(48, 56, 70), font=font)
    img.save(output_path, format="PNG")
