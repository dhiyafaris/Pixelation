"""
Effect steps: each effect is one self-contained step with a key, a label
and an apply function.

- CORE_STEPS run on the base image and on the blend overlay, before blending.
- FINISH_STEPS run once on the blended result (CRT/screen effects).

The order of each list is the default order the effects are applied in.
The core order can be changed by the user (values["effect_order"]).
"""
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
from PIL import ImageFilter

from engine import effects
from engine.image_object import ImageObject


def value_int(values, key, default=0):
    try:
        return int(values.get(key, default))
    except (TypeError, ValueError):
        return int(default)


def value_float(values, key, default=0.0):
    try:
        return float(values.get(key, default))
    except (TypeError, ValueError):
        return float(default)


@dataclass(frozen=True)
class RenderContext:
    seed: int = 0
    render_scale: float = 1.0
    # Optional (step_key, before, after) -> image, called after every step that
    # runs. The mask uses it to limit chosen effects to the painted area.
    after_step: Optional[Callable] = None


@dataclass(frozen=True)
class EffectStep:
    key: str
    label: str
    apply: Callable  # (img, values, ctx) -> img
    active: Callable = lambda values: True  # skip the step when False
    # True when the step visibly changes the image (for the Effect Order list).
    # Defaults to `active`; set for steps that always run.
    used: Callable = None

    def in_use(self, values):
        return (self.used or self.active)(values)


# ---------------------------------------------------------------- core steps

def _pixelate(img, v, ctx):
    temp = ImageObject(name="temp", size=img.size, pixel_array=np.array(img.convert("RGBA")))
    return effects.pixelate(
        temp,
        value_float(v, "pixel_scale", 1.0),
        value_int(v, "jitter"),
        value_int(v, "block"),
        value_int(v, "sort"),
        render_scale=ctx.render_scale,
        seed=ctx.seed,
    )


def _blur(img, v, ctx):
    radius = max(1, int(round(value_int(v, "blur") * ctx.render_scale)))
    return img.filter(ImageFilter.GaussianBlur(radius))


def _dither(img, v, ctx):
    return effects.dither(
        img,
        v.get("dither_mode", "Off"),
        levels=value_int(v, "dither_levels", 2),
        dot_size=value_int(v, "dither_size", 1),
        render_scale=ctx.render_scale,
    )


CORE_STEPS = (
    EffectStep("pixelate", "Pixelate / Jitter / Block / Sort", _pixelate,
               used=lambda v: value_float(v, "pixel_scale", 1.0) < 1.0
               or any(value_int(v, k) > 0 for k in ("jitter", "block", "sort"))),
    EffectStep("psort", "Pixel Sort Pro",
               lambda img, v, ctx: effects.pixel_sort(
                   img, v.get("psort_mode", "Off"), value_int(v, "psort_low", 60), value_int(v, "psort_high", 200),
                   value_int(v, "psort_angle"), value_int(v, "psort_span"), render_scale=ctx.render_scale),
               active=lambda v: v.get("psort_mode", "Off") != "Off"),
    # Hue always runs: its HSV round trip slightly changes pixels even at 0,
    # and existing looks depend on that. The others are exact no-ops when off.
    EffectStep("hue", "Hue",
               lambda img, v, ctx: effects.adjust_hue(img, value_int(v, "hue")),
               used=lambda v: value_int(v, "hue") != 0),
    EffectStep("saturation", "Saturation",
               lambda img, v, ctx: effects.adjust_saturation(img, value_float(v, "saturation", 1.0)),
               active=lambda v: value_float(v, "saturation", 1.0) != 1.0),
    EffectStep("contrast", "Contrast",
               lambda img, v, ctx: effects.adjust_contrast(img, value_float(v, "contrast", 1.0)),
               active=lambda v: value_float(v, "contrast", 1.0) != 1.0),
    EffectStep("invert", "Invert",
               lambda img, v, ctx: effects.adjust_invert(img, float(bool(v.get("invert", False)))),
               active=lambda v: bool(v.get("invert", False))),
    EffectStep("blur", "Blur", _blur,
               active=lambda v: value_int(v, "blur") > 0),
    EffectStep("color_reducer", "Color Reducer",
               lambda img, v, ctx: effects.reduce_colors(img, value_int(v, "color_reducer", 256)),
               active=lambda v: value_int(v, "color_reducer", 256) < 256),
    EffectStep("legacy_collapse", "Legacy Color Collapse",
               lambda img, v, ctx: effects.reduce_colors_legacy(img, value_int(v, "legacy_collapse", 256)),
               active=lambda v: value_int(v, "legacy_collapse", 256) < 256),
    EffectStep("bending", "Data Bending",
               lambda img, v, ctx: effects.apply_data_bending(
                   img, value_float(v, "bending"), v.get("bend_mode", "Byte Shift")),
               active=lambda v: value_float(v, "bending") > 0.0),
    EffectStep("datamosh", "Datamosh",
               lambda img, v, ctx: effects.apply_datamosh(
                   img, value_float(v, "datamosh"), v.get("datamosh_mode", "AVI Style")),
               active=lambda v: value_float(v, "datamosh") > 0.0),
    EffectStep("random_pixels", "Random Pixels",
               lambda img, v, ctx: effects.randomize_pixels(
                   img, value_float(v, "random_pixels"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_float(v, "random_pixels") > 0.0),
    # Distort tab
    EffectStep("mirror", "Mirror / Kaleidoscope",
               lambda img, v, ctx: effects.mirror(img, v.get("mirror", "Off")),
               active=lambda v: v.get("mirror", "Off") != "Off"),
    EffectStep("wave", "Wave / Slit-Scan",
               lambda img, v, ctx: effects.wave(
                   img, value_int(v, "wave"), value_int(v, "wave_length", 40),
                   v.get("wave_mode", "Horizontal"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "wave") > 0),
    EffectStep("tile", "Tile Shuffle",
               lambda img, v, ctx: effects.tile_shuffle(
                   img, value_int(v, "tile"), value_int(v, "tile_size", 40),
                   v.get("tile_mode", "Shuffle"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "tile") > 0),
    EffectStep("drag", "Pixel Drag",
               lambda img, v, ctx: effects.pixel_drag(
                   img, value_int(v, "drag"), v.get("drag_dir", "Right"),
                   seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "drag") > 0),
    EffectStep("interlace", "Interlace",
               lambda img, v, ctx: effects.interlace(
                   img, value_int(v, "interlace"), value_int(v, "interlace_size", 2),
                   seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "interlace") > 0),
    EffectStep("bit_crush", "Bit Crush / XOR",
               lambda img, v, ctx: effects.bit_crush(
                   img, value_int(v, "bit_crush"), v.get("xor_mode", "Off"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "bit_crush") > 0 or v.get("xor_mode", "Off") != "Off"),
    EffectStep("jpeg_loss", "JPEG Generation Loss",
               lambda img, v, ctx: effects.jpeg_generation_loss(
                   img, value_int(v, "jpeg_loss"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "jpeg_loss") > 0),
    EffectStep("channel_swap", "Channel Swap",
               lambda img, v, ctx: effects.swap_channels(img, v.get("channel_swap", "Off")),
               used=lambda v: v.get("channel_swap", "Off") != "Off"),
    EffectStep("vhs", "VHS Tracking",
               lambda img, v, ctx: effects.vhs_tracking(
                   img, value_int(v, "vhs"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "vhs") > 0),
    EffectStep("dither", "Dither", _dither,
               used=lambda v: v.get("dither_mode", "Off") != "Off"),
    # Style tab
    EffectStep("neon", "Neon Edges",
               lambda img, v, ctx: effects.neon_edges(img, value_int(v, "neon"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "neon") > 0),
    EffectStep("gmap", "Gradient Map",
               lambda img, v, ctx: effects.gradient_map(img, v.get("gmap_mode", "Off"), value_int(v, "gmap", 100)),
               active=lambda v: v.get("gmap_mode", "Off") != "Off" and value_int(v, "gmap", 100) > 0),
    EffectStep("palette_map", "Palette Map",
               lambda img, v, ctx: effects.palette_map(img, v.get("palette_map", "Off")),
               active=lambda v: v.get("palette_map", "Off") != "Off"),
    EffectStep("halftone", "Halftone",
               lambda img, v, ctx: effects.halftone(
                   img, value_int(v, "halftone"), v.get("halftone_mode", "Mono"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "halftone") > 0),
    EffectStep("ascii", "ASCII",
               lambda img, v, ctx: effects.ascii_art(
                   img, value_int(v, "ascii"), v.get("ascii_mode", "Mono"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "ascii") > 0),
    EffectStep("leak", "Light Leak",
               lambda img, v, ctx: effects.light_leak(
                   img, value_int(v, "leak"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "leak") > 0),
    EffectStep("grain", "Film Grain",
               lambda img, v, ctx: effects.film_grain(
                   img, value_int(v, "grain"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "grain") > 0),
)


# -------------------------------------------------------------- finish steps

FINISH_STEPS = (
    EffectStep("distortion", "Horizontal Distortion",
               lambda img, v, ctx: effects.apply_horizontal_distortion(img, value_int(v, "distortion")),
               active=lambda v: value_int(v, "distortion") > 0),
    EffectStep("curvature", "Screen Curvature",
               lambda img, v, ctx: effects.apply_screen_curvature(img, value_int(v, "curvature")),
               active=lambda v: value_int(v, "curvature") > 0),
    EffectStep("scanlines", "Scanlines",
               lambda img, v, ctx: effects.apply_scanlines(
                   img, value_int(v, "scanlines"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "scanlines") > 0),
    EffectStep("rgb_shift", "RGB Shift",
               lambda img, v, ctx: effects.apply_rgb_shift(
                   img, value_int(v, "rgb_shift"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "rgb_shift") > 0),
    EffectStep("glow", "Phosphor Glow",
               lambda img, v, ctx: effects.apply_phosphor_glow(
                   img, value_int(v, "glow"), render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "glow") > 0),
    EffectStep("noise", "Static Noise",
               lambda img, v, ctx: effects.apply_static_noise(
                   img, value_int(v, "noise"), seed=ctx.seed, render_scale=ctx.render_scale),
               active=lambda v: value_int(v, "noise") > 0),
    EffectStep("vignette", "Vignette",
               lambda img, v, ctx: effects.apply_vignette(img, value_int(v, "vignette")),
               active=lambda v: value_int(v, "vignette") > 0),
)


def parse_order(order):
    """An effect order as a list of keys, from a list or a comma-separated string."""
    if isinstance(order, str):
        order = order.split(",")
    return [key.strip() for key in (order or []) if isinstance(key, str) and key.strip()]


def ordered_steps(steps, order):
    """
    `steps` rearranged to follow `order` (step keys). Unknown keys are ignored;
    steps missing from `order` keep their place after their default neighbour,
    so effects added in later versions still land somewhere sensible.
    """
    by_key = {step.key: step for step in steps}
    keys = []
    for key in parse_order(order):
        if key in by_key and key not in keys:
            keys.append(key)
    if not keys:
        return tuple(steps)
    for index, step in enumerate(steps):
        if step.key in keys:
            continue
        previous = steps[index - 1].key if index > 0 else None
        keys.insert(keys.index(previous) + 1 if previous in keys else 0, step.key)
    return tuple(by_key[key] for key in keys)


def move_step(steps, order, key, direction, values):
    """
    Move `key` one place up (-1) or down (+1) past the nearest step that is in
    use, and return the new order as a list of every step key.
    """
    keys = [step.key for step in ordered_steps(steps, order)]
    by_key = {step.key: step for step in steps}
    if key not in keys:
        return keys
    position = keys.index(key)
    target = position + direction
    while 0 <= target < len(keys) and not by_key[keys[target]].in_use(values):
        target += direction
    if not 0 <= target < len(keys):
        return keys
    keys.pop(position)
    keys.insert(target, key)
    return keys


def run_steps(img, steps, values, ctx):
    for step in steps:
        if img is None:
            return None
        if step.active(values):
            before = img
            img = step.apply(img, values, ctx)
            if ctx.after_step is not None and img is not None:
                img = ctx.after_step(step.key, before, img)
    return img
