"""Retro effects: dithering, VHS tracking and channel swapping.

All sizes are given in preview pixels and multiplied by `render_scale`,
and random choices use a seed, so the full-size export matches the preview.
"""

import numpy as np
from PIL import Image, ImageFilter

from engine.effects.seeded import make_rng, reference_index_maps, reference_size

DITHER_MODES = ("Off", "Bayer 4x4", "Bayer 8x8", "Floyd-Steinberg")
CHANNEL_SWAPS = {
    "Off": None,
    "RGB -> BGR": (2, 1, 0),
    "RGB -> GBR": (1, 2, 0),
    "RGB -> BRG": (2, 0, 1),
    "RGB -> RBG": (0, 2, 1),
    "RGB -> GRB": (1, 0, 2),
}


def _bayer_matrix(size):
    matrix = np.array([[0, 2], [3, 1]], dtype=np.float32)
    while matrix.shape[0] < size:
        matrix = np.block([[4 * matrix, 4 * matrix + 2], [4 * matrix + 3, 4 * matrix + 1]])
    return (matrix + 0.5) / (size * size)


def dither(image, mode, levels=2, dot_size=1, render_scale=1.0):
    """
    Reduce each color channel to `levels` values with a dither pattern.
    dot_size: size of one dither dot, in preview pixels.
    """
    if image is None or mode not in DITHER_MODES or mode == "Off":
        return image

    levels = int(max(2, min(6, levels)))
    rgba = image.convert("RGBA")
    width, height = rgba.size
    # Dither on a grid of dots counted at preview size, so the export
    # gets exactly the same dots, just drawn bigger.
    ref_h, ref_w = reference_size(height, width, render_scale)
    dot = max(1, int(dot_size))
    small_size = (max(1, ref_w // dot), max(1, ref_h // dot))
    rgb = rgba.convert("RGB")
    if small_size != (width, height):
        rgb = rgb.resize(small_size, Image.BOX)

    if mode == "Floyd-Steinberg":
        steps = np.linspace(0, 255, levels).round().astype(np.uint8)
        palette = [int(v) for r in steps for g in steps for b in steps for v in (r, g, b)]
        palette_image = Image.new("P", (1, 1))
        palette_image.putpalette(palette + [0] * (768 - len(palette)))
        result = rgb.quantize(palette=palette_image, dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")
    else:
        size = 4 if mode == "Bayer 4x4" else 8
        threshold = _bayer_matrix(size)
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
        h, w = arr.shape[:2]
        tiled = np.tile(threshold, (h // size + 1, w // size + 1))[:h, :w, None]
        step = 1.0 / (levels - 1)
        quantized = np.floor(arr / step + tiled) * step
        result = Image.fromarray((np.clip(quantized, 0.0, 1.0) * 255).round().astype(np.uint8), "RGB")

    if result.size != (width, height):
        result = result.resize((width, height), Image.NEAREST)
    result = result.convert("RGBA")
    result.putalpha(rgba.getchannel("A"))
    return result.convert(image.mode)


def vhs_tracking(image, strength, seed=0, render_scale=1.0):
    """
    VHS look: color bleed, wobbling tracking bands and noisy streaks.
    strength: 0-100.
    """
    if image is None or strength <= 0:
        return image

    amount = min(100.0, float(strength)) / 100.0
    rgba = image.convert("RGBA")
    width, height = rgba.size
    rows, cols, ref_h, ref_w = reference_index_maps(height, width, render_scale)
    rng = make_rng(seed, 6)

    # 1. Chroma bleed: smear color sideways and offset it from the brightness.
    y, cb, cr = rgba.convert("RGB").convert("YCbCr").split()
    bleed = max(1, int(round((1 + 6 * amount) * render_scale)))
    offset = int(round((1 + 4 * amount) * render_scale))
    smear = ImageFilter.BoxBlur(bleed)
    cb = Image.fromarray(np.roll(np.asarray(cb.filter(smear)), offset, axis=1))
    cr = Image.fromarray(np.roll(np.asarray(cr.filter(smear)), -offset, axis=1))
    arr = np.array(Image.merge("YCbCr", (y, cb, cr)).convert("RGB"))

    # 2. Tracking bands: groups of rows pushed sideways, with a soft wobble.
    for _ in range(1 + int(amount * 3)):
        center, band_frac, push = rng.random(3)
        band_rows = max(1, int(ref_h * (0.02 + 0.08 * band_frac)))
        top = int(center * max(1, ref_h - band_rows))
        max_push = (4 + 40 * amount) * (push * 2 - 1)
        ref_band = np.arange(top, top + band_rows)
        wobble = np.sin(np.linspace(0, np.pi, band_rows)) * max_push
        ref_shift = np.zeros(ref_h)
        ref_shift[ref_band] = wobble
        shifts = np.round(ref_shift[rows] * render_scale).astype(np.int64)
        moved = np.flatnonzero(shifts)
        if moved.size:
            columns = (np.arange(width)[None, :] - shifts[moved][:, None]) % width
            arr[moved] = arr[moved[:, None], columns]

    # 3. Noise streaks: short bright horizontal dashes.
    streak_count = int(ref_h * 0.15 * amount)
    if streak_count:
        ref_streaks = np.zeros((ref_h, ref_w), dtype=bool)
        ys = rng.integers(0, ref_h, size=streak_count)
        xs = rng.integers(0, ref_w, size=streak_count)
        lengths = rng.integers(2, max(3, int(ref_w * 0.25 * amount) + 3), size=streak_count)
        for sy, sx, length in zip(ys, xs, lengths):
            ref_streaks[sy, sx:sx + length] = True
        streaks = ref_streaks[rows][:, cols]
        arr[streaks] = (arr[streaks].astype(np.int16) + 140).clip(0, 255).astype(np.uint8)

    result = Image.fromarray(arr, "RGB").convert("RGBA")
    result.putalpha(rgba.getchannel("A"))
    return result.convert(image.mode)


def swap_channels(image, mode):
    """Reorder the red, green and blue channels."""
    order = CHANNEL_SWAPS.get(mode)
    if image is None or order is None:
        return image
    rgba = image.convert("RGBA")
    r, g, b, a = rgba.split()
    channels = (r, g, b)
    return Image.merge("RGBA", (*[channels[i] for i in order], a)).convert(image.mode)
