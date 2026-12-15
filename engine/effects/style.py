"""Style effects: gradient map (incl. thermal / night vision), palette map,
halftone, neon edges, film grain, light leak and ASCII art.

Sizes are in preview pixels; grids and random choices are made on the
preview-size reference grid, so the full-size export matches the preview.
"""

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from engine.effects.seeded import field_cache, make_rng, read_only, reference_index_maps, reference_size

# Dark -> light color stops.
GRADIENTS = {
    "Off": None,
    "Thermal": ["#000000", "#2b0a66", "#a3127f", "#f2503b", "#ffd21f", "#ffffff"],
    "Night Vision": ["#000800", "#0a3d0a", "#2fbf3a", "#d8ffcf"],
    "Duotone Red": ["#120000", "#ff2a2a"],
    "Duotone Yellow": ["#101010", "#ffd400"],
    "Cyberpunk": ["#0b0221", "#7a00ff", "#ff2bd6", "#00f0ff"],
    "Toxic": ["#001a00", "#3a7d00", "#b8ff1f", "#f6ffd6"],
    "Sunset": ["#1a0533", "#b3214a", "#ff7a2a", "#ffe08a"],
    "Ice": ["#020b1a", "#0f4c81", "#5fc9f8", "#ffffff"],
    "Gold": ["#140c00", "#7a4b00", "#e0a400", "#fff3c4"],
}

PALETTES = {
    "Off": None,
    "1-Bit": ["#000000", "#ffffff"],
    "Game Boy": ["#0f380f", "#306230", "#8bac0f", "#9bbc0f"],
    "CGA": ["#000000", "#55ffff", "#ff55ff", "#ffffff"],
    "PICO-8": ["#000000", "#1d2b53", "#7e2553", "#008751", "#ab5236", "#5f574f", "#c2c3c7", "#fff1e8",
               "#ff004d", "#ffa300", "#ffec27", "#00e436", "#29adff", "#83769c", "#ff77a8", "#ffccaa"],
    "Commodore 64": ["#000000", "#ffffff", "#880000", "#aaffee", "#cc44cc", "#00cc55", "#0000aa", "#eeee77",
                     "#dd8855", "#664400", "#ff7777", "#333333", "#777777", "#aaff66", "#0088ff", "#bbbbbb"],
}

HALFTONE_MODES = ("Mono", "Color")
ASCII_MODES = ("Mono", "Color")
ASCII_RAMP = " .:-=+*#%@"

_SALT_GRAIN, _SALT_LEAK = 12, 13


def _hex_rgb(colors):
    return np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in colors], dtype=np.float32)


def _luma(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def _split(image):
    rgba = image.convert("RGBA")
    arr = np.asarray(rgba)
    return arr[..., :3].astype(np.float32), arr[..., 3]


def _join(rgb, alpha):
    out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), alpha])
    return Image.fromarray(out, "RGBA")


# ---------------------------------------------------------------- color

def gradient_map(image, name, amount=100):
    """Recolor by brightness along a gradient; amount 0-100 mixes with the original."""
    stops = GRADIENTS.get(name)
    if image is None or not stops or amount <= 0:
        return image
    rgb, alpha = _split(image)
    colors = _hex_rgb(stops)
    positions = np.linspace(0.0, 255.0, len(colors))
    lut = np.stack([np.interp(np.arange(256), positions, colors[:, c]) for c in range(3)], axis=-1)
    mapped = lut[np.clip(_luma(rgb), 0, 255).astype(np.uint8)]
    mix = min(1.0, float(amount) / 100.0)
    return _join(rgb + (mapped - rgb) * mix, alpha)


def palette_map(image, name):
    """Snap every pixel to the nearest color of a retro palette."""
    colors = PALETTES.get(name)
    if image is None or not colors:
        return image
    rgb, alpha = _split(image)
    palette = _hex_rgb(colors)
    rgb8 = rgb.astype(np.uint32)
    keys = (rgb8[..., 0] << 16 | rgb8[..., 1] << 8 | rgb8[..., 2]).ravel()
    # Remember the nearest palette color of every RGB value seen so far, so
    # each distinct color is only measured once (big speed-up while editing).
    lut = _palette_lut(name)
    missing = np.unique(keys[lut[keys] < 0])
    for start in range(0, len(missing), 1 << 18):  # in chunks, to keep memory low
        chunk_keys = missing[start:start + (1 << 18)]
        chunk = np.stack([(chunk_keys >> 16) & 255, (chunk_keys >> 8) & 255, chunk_keys & 255],
                         axis=1).astype(np.float32)
        dist = ((chunk[:, None, :] - palette[None, :, :]) ** 2).sum(axis=2)
        lut[chunk_keys] = dist.argmin(axis=1)
    return _join(palette[lut[keys]].reshape(rgb.shape), alpha)


@lru_cache(maxsize=2)
def _palette_lut(name):
    """Nearest-color table for one palette, indexed by 0xRRGGBB; -1 = not computed yet."""
    return np.full(1 << 24, -1, dtype=np.int8)


# ---------------------------------------------------------------- halftone

def halftone(image, dot_size, mode="Mono", render_scale=1.0):
    """
    Print-style dots on a grid of `dot_size` preview pixels; darker areas get
    bigger dots. Mono: black ink on white. Color: dots in each cell's color on black.
    """
    if image is None or dot_size <= 0:
        return image
    cell = max(3, int(dot_size))
    rgb, alpha = _split(image)
    h, w = rgb.shape[:2]
    ref_h, ref_w = reference_size(h, w, render_scale)
    n_y, n_x = max(1, -(-ref_h // cell)), max(1, -(-ref_w // cell))

    # Average color per cell, at grid size.
    small = np.asarray(Image.fromarray(rgb.astype(np.uint8)).resize((n_x, n_y), Image.BOX), dtype=np.float32)
    # Position of each real pixel inside its cell, in preview units.
    scale = max(1e-6, float(render_scale))
    ry = (np.arange(h) + 0.5) / scale
    rx = (np.arange(w) + 0.5) / scale
    cy = np.minimum((ry // cell).astype(int), n_y - 1)
    cx = np.minimum((rx // cell).astype(int), n_x - 1)
    dy = (ry - (cy + 0.5) * cell)[:, None]
    dx = (rx - (cx + 0.5) * cell)[None, :]
    dist = np.sqrt(dy * dy + dx * dx)

    cell_rgb = small[cy[:, None], cx[None, :]]
    if mode == "Color":
        radius = np.sqrt(_luma(cell_rgb) / 255.0) * cell * 0.72
        inside = dist <= radius
        out = np.where(inside[..., None], cell_rgb, 0.0)
    else:
        radius = np.sqrt(1.0 - _luma(cell_rgb) / 255.0) * cell * 0.72
        inside = dist <= radius
        out = np.where(inside[..., None], 0.0, 255.0) * np.ones(3, dtype=np.float32)
    return _join(out, alpha)


# ---------------------------------------------------------------- neon

def neon_edges(image, amount, render_scale=1.0):
    """Glowing colored outlines on a darkened image. amount 0-100."""
    if image is None or amount <= 0:
        return image
    strength = float(amount) / 100.0
    rgb, alpha = _split(image)
    gray = Image.fromarray(np.clip(_luma(rgb), 0, 255).astype(np.uint8))
    # Measure edges at preview scale so line thickness matches the preview.
    ref_h, ref_w = reference_size(rgb.shape[0], rgb.shape[1], render_scale)
    small = gray.resize((ref_w, ref_h), Image.BOX) if (ref_w, ref_h) != gray.size else gray
    edge_arr = np.asarray(small.filter(ImageFilter.FIND_EDGES)).copy()
    edge_arr[[0, -1], :] = 0  # the filter marks the image border as an edge
    edge_arr[:, [0, -1]] = 0
    edges = Image.fromarray(edge_arr).filter(ImageFilter.MaxFilter(3))
    if edges.size != gray.size:
        edges = edges.resize(gray.size, Image.BILINEAR)
    edge = np.asarray(edges, dtype=np.float32) / 255.0
    # Keep only clear edges, so photo texture doesn't light up everywhere.
    edge = np.clip((edge - 0.12) * 2.5, 0.0, 1.0)

    # Edge color: the image's own hue, fully saturated and bright.
    hsv = np.asarray(Image.fromarray(rgb.astype(np.uint8)).convert("HSV")).copy()
    hsv[..., 1] = np.clip(hsv[..., 1].astype(np.int32) * 3, 0, 255)
    hsv[..., 2] = 255
    vivid = np.asarray(Image.fromarray(hsv, "HSV").convert("RGB"), dtype=np.float32)
    lines = vivid * edge[..., None]
    radius = max(1, int(round(4 * render_scale)))
    glow = np.asarray(Image.fromarray(np.clip(lines, 0, 255).astype(np.uint8))
                      .filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)
    dark = rgb * (1.0 - 0.85 * strength)
    neon = dark + (lines * 0.9 + glow) * strength
    return _join(neon, alpha)


# ---------------------------------------------------------------- film

def film_grain(image, amount, seed=0, render_scale=1.0):
    """Soft monochrome film grain. amount 0-100."""
    if image is None or amount <= 0:
        return image
    rgb, alpha = _split(image)
    grain = _grain_field(rgb.shape[0], rgb.shape[1], render_scale, seed) * (float(amount) * 0.6)
    # Grain shows most in the midtones, like real film.
    mid = 1.0 - np.abs(_luma(rgb) / 127.5 - 1.0) * 0.6
    return _join(rgb + (grain * mid)[..., None], alpha)


@field_cache()
def _grain_field(h, w, render_scale, seed):
    rows, cols, ref_h, ref_w = reference_index_maps(h, w, render_scale)
    noise = make_rng(seed, _SALT_GRAIN).normal(0.0, 1.0, (ref_h, ref_w)).astype(np.float32)
    return read_only(noise[rows[:, None], cols[None, :]])


def light_leak(image, amount, seed=0, render_scale=1.0):
    """Warm light leaking in from one or two edges (screen blend). amount 0-100."""
    if image is None or amount <= 0:
        return image
    rgb, alpha = _split(image)
    leak = _leak_field(rgb.shape[0], rgb.shape[1], seed, amount)
    # Screen blend.
    out = 255.0 - (255.0 - rgb) * (255.0 - leak) / 255.0
    return _join(out, alpha)


@field_cache()
def _leak_field(h, w, seed, amount):
    rng = make_rng(seed, _SALT_LEAK)
    yy = (np.arange(h, dtype=np.float32) / max(1, h - 1))[:, None]
    xx = (np.arange(w, dtype=np.float32) / max(1, w - 1))[None, :]
    leak = np.zeros((h, w, 3), dtype=np.float32)
    warm = _hex_rgb(["#ff3b1f", "#ff8a1f", "#ffd27a", "#ff2a6d"])
    for _ in range(int(rng.integers(1, 3))):
        edge = int(rng.integers(0, 4))
        center = float(rng.uniform(0.15, 0.85))
        spread = float(rng.uniform(0.45, 0.8))
        color = warm[int(rng.integers(0, len(warm)))]
        if edge == 0:
            d = np.sqrt(xx ** 2 + ((yy - center) * 0.8) ** 2)
        elif edge == 1:
            d = np.sqrt((1 - xx) ** 2 + ((yy - center) * 0.8) ** 2)
        elif edge == 2:
            d = np.sqrt(yy ** 2 + ((xx - center) * 0.8) ** 2)
        else:
            d = np.sqrt((1 - yy) ** 2 + ((xx - center) * 0.8) ** 2)
        falloff = np.clip(1.0 - d / spread, 0.0, 1.0) ** 1.5
        leak += falloff[..., None] * color
    leak *= 1.3 * float(amount) / 100.0
    return read_only(np.minimum(leak, 255.0))


# ---------------------------------------------------------------- ASCII

@lru_cache(maxsize=16)
def _glyphs(tile_w, tile_h):
    """Coverage mask (0-1) for each ramp character, sized tile_w x tile_h."""
    font = ImageFont.load_default(size=max(6, int(tile_h * 0.95)))
    masks = []
    for char in ASCII_RAMP:
        tile = Image.new("L", (tile_w, tile_h), 0)
        draw = ImageDraw.Draw(tile)
        left, top, right, bottom = draw.textbbox((0, 0), char, font=font)
        draw.text(((tile_w - (right - left)) / 2 - left, (tile_h - (bottom - top)) / 2 - top),
                  char, fill=255, font=font)
        masks.append(np.asarray(tile, dtype=np.float32) / 255.0)
    return np.stack(masks)


def ascii_art(image, cell_size, mode="Mono", render_scale=1.0):
    """Redraw the image as text characters on black. cell_size: preview px per character."""
    if image is None or cell_size <= 0:
        return image
    cell = max(4, int(cell_size))
    rgb, alpha = _split(image)
    h, w = rgb.shape[:2]
    ref_h, ref_w = reference_size(h, w, render_scale)
    n_x = max(1, ref_w // cell)
    n_y = max(1, ref_h // int(round(cell * 1.6)))  # characters are taller than wide

    small = np.asarray(Image.fromarray(rgb.astype(np.uint8)).resize((n_x, n_y), Image.BOX), dtype=np.float32)
    # Stretch contrast so dark photos still use the whole character ramp.
    luma = _luma(small)
    low, high = np.percentile(luma, (2, 98))
    norm = np.clip((luma - low) / max(1.0, high - low), 0.0, 1.0)
    level = np.minimum((norm * len(ASCII_RAMP)).astype(int), len(ASCII_RAMP) - 1)

    tile_w, tile_h = -(-w // n_x), -(-h // n_y)
    masks = _glyphs(tile_w, tile_h)
    canvas = masks[level]                       # n_y, n_x, tile_h, tile_w
    canvas = canvas.transpose(0, 2, 1, 3).reshape(n_y * tile_h, n_x * tile_w)
    if mode == "Color":
        # Each cell's color at full brightness, so text stays readable on black.
        color = small * (255.0 / np.maximum(small.max(axis=2, keepdims=True), 1.0))
    else:
        color = np.full_like(small, 255.0)
    color_big = np.repeat(np.repeat(color, tile_h, axis=0), tile_w, axis=1)
    out = color_big * canvas[..., None]
    out_img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    if out_img.size != (w, h):
        out_img = out_img.resize((w, h), Image.BILINEAR)
    return _join(np.asarray(out_img, dtype=np.float32), alpha)
