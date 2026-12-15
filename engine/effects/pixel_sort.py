"""Pixel Sort Pro: threshold-based pixel sorting along any angle.

Pixels whose sort value is between `low` and `high` form spans along
lines at `angle`; each span is sorted by the chosen value. Lines are
worked out per pixel (no image rotation), so no pixels are lost or
blurred at any angle.
"""

import numpy as np
from PIL import Image

from engine.effects.seeded import field_cache, read_only

SORT_BY = ("Off", "Brightness", "Hue", "Saturation", "Red", "Green", "Blue")


def _sort_values(rgba, sort_by):
    """0-255 value per pixel to sort and threshold by."""
    if sort_by in ("Hue", "Saturation"):
        hsv = np.asarray(Image.fromarray(rgba[..., :3]).convert("HSV"))
        return hsv[..., 0 if sort_by == "Hue" else 1].astype(np.int64)
    if sort_by in ("Red", "Green", "Blue"):
        return rgba[..., ("Red", "Green", "Blue").index(sort_by)].astype(np.int64)
    rgb = rgba[..., :3].astype(np.float32)
    return np.round(rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114).astype(np.int64)


@field_cache()
def _line_order(h, w, angle):
    """
    Flat pixel indices ordered line by line along `angle`, plus each
    position's line number. Angle 0 = rows left to right, 90 = columns
    top to bottom, 180 = rows right to left.
    """
    angle = float(angle) % 360.0
    if angle == 0.0:
        return read_only(np.arange(h * w), np.repeat(np.arange(h), w))
    rad = np.deg2rad(angle)
    cos, sin = np.cos(rad), np.sin(rad)
    yy, xx = np.indices((h, w), dtype=np.float64)
    line = np.floor(yy * cos - xx * sin + 0.5).astype(np.int64).ravel()
    along = (xx * cos + yy * sin).ravel()
    order = np.lexsort((along, line))
    return read_only(order, line[order])


def pixel_sort(image, sort_by="Brightness", low=60, high=200, angle=0, max_span=0, render_scale=1.0):
    """
    Sort spans of pixels whose value is within [low, high].
    max_span: longest sorted streak in preview pixels (0 = no limit).
    """
    if image is None or sort_by not in SORT_BY or sort_by == "Off":
        return image
    low, high = sorted((int(low), int(high)))
    rgba = np.asarray(image.convert("RGBA"))
    h, w = rgba.shape[:2]
    flat = rgba.reshape(-1, 4)

    order, line = _line_order(h, w, angle)
    values = _sort_values(rgba, sort_by).ravel()[order]
    sortable = (values >= low) & (values <= high)

    n = len(order)
    index = np.arange(n)
    # A span ends at a line change or at a pixel outside the threshold.
    starts = np.ones(n, dtype=bool)
    starts[1:] = (line[1:] != line[:-1]) | ~sortable[1:] | ~sortable[:-1]
    if max_span and max_span > 0:
        limit = max(2, int(round(float(max_span) * render_scale)))
        run_start = np.maximum.accumulate(np.where(starts, index, 0))
        starts |= ((index - run_start) % limit) == 0
    span_id = np.cumsum(starts)

    # Sorting by (span, value) keeps every span in place and sorts inside it.
    key = span_id * 256 + np.where(sortable, values, 0)
    sorted_positions = order[np.argsort(key, kind="stable")]

    out = np.empty_like(flat)
    out[order] = flat[sorted_positions]
    return Image.fromarray(out.reshape(h, w, 4), "RGBA")
