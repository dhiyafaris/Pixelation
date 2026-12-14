import numpy as np
from PIL import Image

from engine.effects.seeded import make_rng, reference_index_maps


def blend_images(base_image, overlay_image, factor):
    """
    Blend `overlay_image` into `base_image` using `factor` (0.0..1.0).
    The overlay is resized to match the base image size.
    Both images are converted to RGBA to preserve transparency.
    """
    if base_image is None:
        return overlay_image if overlay_image is not None else None
    if overlay_image is None or factor <= 0.0:
        return base_image

    base = base_image.convert("RGBA")
    overlay = overlay_image.convert("RGBA")

    if overlay.size != base.size:
        overlay = overlay.resize(base.size, Image.LANCZOS)

    # Use Image.blend which linearly interpolates between two images
    blended = Image.blend(base, overlay, factor)
    return blended


def randomize_pixels(image, random_factor, seed=0, render_scale=1.0):
    """
    Replace a share of pixels with random colors.
    random_factor: 0.0 means no randomization, 1.0 means all pixels are randomized.
    The choice is made on the preview-sized reference grid, so the same seed
    gives the same pattern in the preview and in the full-size export.
    """
    if image is None:
        return None

    arr = np.array(image)
    height, width = arr.shape[0], arr.shape[1]
    rows, cols, ref_h, ref_w = reference_index_maps(height, width, render_scale)

    num_pixels = int(random_factor * ref_h * ref_w)
    if num_pixels == 0:
        return image

    rng = make_rng(seed, 4)
    ref_mask = np.zeros(ref_h * ref_w, dtype=bool)
    ref_mask[rng.choice(ref_h * ref_w, size=num_pixels, replace=False)] = True
    ref_mask = ref_mask.reshape(ref_h, ref_w)
    mask = ref_mask[rows][:, cols]

    if arr.ndim == 3 and arr.shape[2] >= 3:
        # Randomize only RGB channels, preserve alpha if present
        ref_colors = rng.integers(0, 256, size=(ref_h, ref_w, 3), dtype=np.uint8)
        arr[..., :3][mask] = ref_colors[rows][:, cols][mask]
    else:
        # Grayscale or unexpected format: randomize the single channel
        ref_values = rng.integers(0, 256, size=(ref_h, ref_w), dtype=np.uint8)
        arr[mask] = ref_values[rows][:, cols][mask].reshape(arr[mask].shape)

    return Image.fromarray(arr, mode=image.mode)
