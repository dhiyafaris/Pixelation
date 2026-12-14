"""Repeatable, resolution-independent randomness for glitch effects.

Random effects draw their choices on a "reference grid" the size of the
preview (image size / render_scale) and map them onto the real pixels.
With the same seed, the full-resolution export therefore makes the same
random choices as the preview, just at a larger size.
"""

import numpy as np


def make_rng(seed, salt):
    """Return a generator for one effect; `salt` keeps effects independent."""
    return np.random.default_rng([int(seed) & 0xFFFFFFFF, int(salt)])


def reference_size(height, width, render_scale):
    scale = max(1e-6, float(render_scale))
    return max(1, int(round(height / scale))), max(1, int(round(width / scale)))


def reference_index_maps(height, width, render_scale):
    """Map each real row/column to its reference-grid row/column."""
    ref_h, ref_w = reference_size(height, width, render_scale)
    rows = np.minimum((np.arange(height) * ref_h) // max(1, height), ref_h - 1)
    cols = np.minimum((np.arange(width) * ref_w) // max(1, width), ref_w - 1)
    return rows, cols, ref_h, ref_w
