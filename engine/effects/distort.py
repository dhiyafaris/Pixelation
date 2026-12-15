"""Distort effects: wave / slit-scan, pixel drag, tile shuffle, mirror /
kaleidoscope, JPEG generation loss, bit crush / XOR and interlace.

Sizes are given in preview pixels; random choices are made on the
preview-size reference grid (see seeded.py), so the full-size export
looks like the preview.
"""

import io

import numpy as np
from PIL import Image

from engine.effects.seeded import field_cache, make_rng, read_only, reference_index_maps, reference_size

WAVE_MODES = ("Horizontal", "Vertical", "Slit-Scan")
DRAG_DIRECTIONS = ("Right", "Left", "Down", "Up")
TILE_MODES = ("Shuffle", "Rotate", "Shuffle + Rotate")
MIRROR_MODES = (
    "Off", "Left -> Right", "Right -> Left", "Top -> Bottom", "Bottom -> Top",
    "Quad", "Kaleidoscope 6", "Kaleidoscope 8", "Kaleidoscope 12",
)
XOR_MODES = ("Off", "R ^ G", "G ^ B", "B ^ R", "Pattern")

# Seed salts (other effects use 1-6).
_SALT_WAVE, _SALT_DRAG, _SALT_TILE, _SALT_JPEG, _SALT_INTERLACE = 7, 8, 9, 10, 11


def _rgba_array(image):
    return np.asarray(image.convert("RGBA"))


def _row_shift(arr, shifts):
    """Shift every row of `arr` sideways by its own amount (wrapping)."""
    h, w = arr.shape[:2]
    cols = (np.arange(w)[None, :] - shifts[:, None]) % w
    return arr[np.arange(h)[:, None], cols]


def _with_orientation(arr, direction, fn):
    """Run `fn` as if `direction` were "Right", then turn the result back."""
    if direction == "Left":
        return fn(arr[:, ::-1])[:, ::-1]
    if direction == "Down":
        return fn(arr.transpose(1, 0, 2)).transpose(1, 0, 2)
    if direction == "Up":
        return fn(arr.transpose(1, 0, 2)[:, ::-1])[:, ::-1].transpose(1, 0, 2)
    return fn(arr)


# ---------------------------------------------------------------- wave

def wave(image, amount, wavelength=40, mode="Horizontal", seed=0, render_scale=1.0):
    """
    Bend the image in a sine wave, or cut it into slices that slide sideways
    (Slit-Scan). amount 0-100 sets the height of the wave, up to 40 preview px.
    """
    if image is None or amount <= 0:
        return image
    arr = _rgba_array(image)
    rng = make_rng(seed, _SALT_WAVE)
    amplitude = float(amount) * 0.4
    wavelength = max(4.0, float(wavelength))
    phase = rng.uniform(0, 2 * np.pi)

    def bend(a):
        h, w = a.shape[:2]
        rows, _cols, ref_h, _ref_w = reference_index_maps(h, w, render_scale)
        y = np.arange(ref_h, dtype=np.float64)
        if mode == "Slit-Scan":
            slice_h = max(1, int(wavelength // 4))
            n_slices = ref_h // slice_h + 1
            offsets = rng.uniform(-1.0, 1.0, n_slices) * amplitude
            ref_offsets = offsets[(y // slice_h).astype(int)]
        else:
            ref_offsets = np.sin(2 * np.pi * y / wavelength + phase) * amplitude
        shifts = np.round(ref_offsets[rows] * render_scale).astype(np.int64)
        return _row_shift(a, shifts)

    direction = "Down" if mode == "Vertical" else "Right"
    return Image.fromarray(_with_orientation(arr, direction, bend), "RGBA")


# ---------------------------------------------------------------- pixel drag

def pixel_drag(image, amount, direction="Right", seed=0, render_scale=1.0):
    """
    Pick bands of rows and stretch one pixel from each band to the edge.
    amount 0-100 is roughly the share of the image that gets dragged.
    """
    if image is None or amount <= 0:
        return image
    arr = _rgba_array(image)
    rng = make_rng(seed, _SALT_DRAG)
    share = float(amount) / 100.0

    def drag(a):
        h, w = a.shape[:2]
        rows, cols, ref_h, ref_w = reference_index_maps(h, w, render_scale)
        selected = np.zeros(ref_h, dtype=bool)
        starts = np.zeros(ref_h, dtype=np.int64)
        y = 0
        while y < ref_h:
            band = int(rng.integers(1, 12))
            if rng.random() < share:
                selected[y:y + band] = True
                starts[y:y + band] = int(rng.integers(0, max(1, ref_w)))
            y += band
        if not selected.any():
            return a
        # First real column of each reference start column.
        start_cols = np.searchsorted(cols, starts[rows])
        start_cols = np.minimum(start_cols, w - 1)
        mask = selected[rows][:, None] & (np.arange(w)[None, :] >= start_cols[:, None])
        source = a[np.arange(h), start_cols][:, None, :]
        return np.where(mask[:, :, None], source, a)

    return Image.fromarray(_with_orientation(arr, direction, drag), "RGBA")


# ---------------------------------------------------------------- tiles

def tile_shuffle(image, amount, tile_size=40, mode="Shuffle", seed=0, render_scale=1.0):
    """
    Cut the image into square tiles (tile_size preview px) and shuffle and/or
    rotate `amount` percent of them. Edge tiles that aren't full stay put.
    """
    if image is None or amount <= 0:
        return image
    arr = _rgba_array(image)
    h, w = arr.shape[:2]
    size = max(1, int(round(max(4, tile_size) * render_scale)))
    # Count tiles on the reference grid so preview and export pick the same ones.
    ref_h, ref_w = reference_size(h, w, render_scale)
    ref_tile = max(4, int(tile_size))
    n_y, n_x = ref_h // ref_tile, ref_w // ref_tile
    n_y, n_x = min(n_y, h // size), min(n_x, w // size)
    count = n_y * n_x
    if count < 2 and mode == "Shuffle":
        return image
    if count < 1:
        return image

    rng = make_rng(seed, _SALT_TILE)
    chosen = np.flatnonzero(rng.random(count) < float(amount) / 100.0)
    order = np.arange(count)
    if "Shuffle" in mode and len(chosen) > 1:
        order[chosen] = rng.permutation(chosen)
    turns = np.zeros(count, dtype=int)
    if "Rotate" in mode:
        turns[chosen] = rng.integers(1, 4, len(chosen))

    out = arr.copy()
    for index in chosen:
        source = order[index]
        sy, sx = divmod(int(source), n_x)
        dy, dx = divmod(int(index), n_x)
        tile = arr[sy * size:(sy + 1) * size, sx * size:(sx + 1) * size]
        if turns[index]:
            tile = np.rot90(tile, int(turns[index]))
        out[dy * size:(dy + 1) * size, dx * size:(dx + 1) * size] = tile
    return Image.fromarray(out, "RGBA")


# ---------------------------------------------------------------- mirror

def mirror(image, mode):
    """Mirror half of the image onto the other half, or fold it into a kaleidoscope."""
    if image is None or mode not in MIRROR_MODES or mode == "Off":
        return image
    arr = _rgba_array(image).copy()
    h, w = arr.shape[:2]

    if mode == "Left -> Right":
        arr[:, w - w // 2:] = arr[:, :w // 2][:, ::-1]
    elif mode == "Right -> Left":
        arr[:, :w // 2] = arr[:, w - w // 2:][:, ::-1]
    elif mode == "Top -> Bottom":
        arr[h - h // 2:] = arr[:h // 2][::-1]
    elif mode == "Bottom -> Top":
        arr[:h // 2] = arr[h - h // 2:][::-1]
    elif mode == "Quad":
        arr[:, w - w // 2:] = arr[:, :w // 2][:, ::-1]
        arr[h - h // 2:] = arr[:h // 2][::-1]
    else:
        sy, sx = _kaleidoscope_maps(h, w, int(mode.split()[-1]))
        arr = arr[sy, sx]
    return Image.fromarray(arr, "RGBA")


@field_cache()
def _kaleidoscope_maps(h, w, segments):
    """Source row/column for every pixel of a kaleidoscope with `segments` wedges."""
    wedge = 2 * np.pi / segments
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    # float32 keeps memory reasonable on large photos.
    dy = (np.arange(h, dtype=np.float32) - np.float32(cy))[:, None]
    dx = (np.arange(w, dtype=np.float32) - np.float32(cx))[None, :]
    radius = np.hypot(dx, dy)
    angle = np.mod(np.arctan2(dy, dx), wedge)
    angle = np.where(angle > wedge / 2, wedge - angle, angle)
    # Sample from the wedge pointing up, so the top of the image leads.
    angle = angle - np.pi / 2 - wedge / 2
    sx = np.clip(np.round(cx + radius * np.cos(angle)), 0, w - 1).astype(np.int32)
    sy = np.clip(np.round(cy + radius * np.sin(angle)), 0, h - 1).astype(np.int32)
    return read_only(sy, sx)


# ---------------------------------------------------------------- JPEG loss

def _jpeg_generations(rgb, amount, rng):
    generations = 1 + int(amount) // 5
    base_quality = int(round(90 - float(amount) * 0.85))
    img = rgb
    for index in range(generations):
        quality = int(np.clip(base_quality - rng.integers(0, 15), 2, 95))
        # Moving the image by a pixel each time shifts the 8x8 JPEG grid,
        # so the damage builds up instead of settling.
        shift = index % 3
        if shift:
            img = Image.fromarray(np.roll(np.asarray(img), shift, axis=1))
        buffer = io.BytesIO()
        img.save(buffer, "JPEG", quality=quality, subsampling=2)
        buffer.seek(0)
        img = Image.open(buffer).convert("RGB")
        if shift:
            img = Image.fromarray(np.roll(np.asarray(img), -shift, axis=1))
    return img


def jpeg_generation_loss(image, amount, seed=0, render_scale=1.0):
    """
    Save as JPEG again and again (1-21 times, lower quality as amount rises).
    At export size the damage is worked out at preview size and scaled up,
    so the blocks look the same as in the preview.
    """
    if image is None or amount <= 0:
        return image
    rgba = image.convert("RGBA")
    rgb = rgba.convert("RGB")
    rng = make_rng(seed, _SALT_JPEG)
    ref_h, ref_w = reference_size(rgb.height, rgb.width, render_scale)

    if (ref_w, ref_h) == rgb.size:
        damaged = _jpeg_generations(rgb, amount, rng)
    else:
        small = rgb.resize((ref_w, ref_h), Image.LANCZOS)
        delta = (np.asarray(_jpeg_generations(small, amount, rng), dtype=np.int16)
                 - np.asarray(small, dtype=np.int16))
        rows, cols, _ref_h, _ref_w = reference_index_maps(rgb.height, rgb.width, render_scale)
        delta_big = delta[rows[:, None], cols[None, :]]
        damaged = Image.fromarray(
            np.clip(np.asarray(rgb, dtype=np.int16) + delta_big, 0, 255).astype(np.uint8)
        )
    out = damaged.convert("RGBA")
    out.putalpha(rgba.getchannel("A"))
    return out


# ---------------------------------------------------------------- bits

def bit_crush(image, bits=0, xor_mode="Off", render_scale=1.0):
    """
    Drop the lowest `bits` bits of each channel (0-7), and/or XOR channels
    together for harsh digital colors.
    """
    if image is None or (int(bits) <= 0 and xor_mode in ("Off", None)):
        return image
    arr = _rgba_array(image).copy()
    bits = int(np.clip(bits, 0, 7))
    if bits:
        mask = np.uint8((0xFF << bits) & 0xFF)
        arr[..., :3] &= mask
    if xor_mode == "R ^ G":
        arr[..., 0] ^= arr[..., 1]
    elif xor_mode == "G ^ B":
        arr[..., 1] ^= arr[..., 2]
    elif xor_mode == "B ^ R":
        arr[..., 2] ^= arr[..., 0]
    elif xor_mode == "Pattern":
        h, w = arr.shape[:2]
        rows, cols, _ref_h, _ref_w = reference_index_maps(h, w, render_scale)
        pattern = ((rows[:, None] ^ cols[None, :]) & 0xFF).astype(np.uint8)
        arr[..., :3] ^= pattern[:, :, None]
    return Image.fromarray(arr, "RGBA")


# ---------------------------------------------------------------- interlace

def interlace(image, amount, line_size=2, seed=0, render_scale=1.0):
    """
    Shift every other band of `line_size` preview rows sideways, like a
    broken interlaced TV signal. amount 0-100 = up to 40 preview px.
    """
    if image is None or amount <= 0:
        return image
    arr = _rgba_array(image)
    h, w = arr.shape[:2]
    rows, _cols, ref_h, _ref_w = reference_index_maps(h, w, render_scale)
    line = max(1, int(line_size))
    band = np.arange(ref_h) // line
    rng = make_rng(seed, _SALT_INTERLACE)
    strength = rng.uniform(0.5, 1.0, int(band.max()) + 1)
    ref_offsets = np.where(band % 2 == 1, float(amount) * 0.4 * strength[band], 0.0)
    shifts = np.round(ref_offsets[rows] * render_scale).astype(np.int64)
    return Image.fromarray(_row_shift(arr, shifts), "RGBA")
