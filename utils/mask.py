"""
Effect mask: decides where the effects show.

The mask is a grayscale image covering the whole source image (white =
effects, black = original), stored at most MASK_MAX_SIDE pixels on its long
side and scaled to whatever size is rendered, so the export matches the
preview. Edits always replace `app.mask_image` with a new image, so undo
snapshots can keep references to old ones.
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops

MASK_MAX_SIDE = 1024
TOOLS = ("Brush", "Eraser")
GRADIENTS = ("Top", "Bottom", "Left", "Right")


# ---------------------------------------------------------------- pure helpers

def mask_size_for(source_size):
    width, height = source_size
    scale = min(1.0, MASK_MAX_SIDE / max(1, width, height))
    return max(1, int(round(width * scale))), max(1, int(round(height * scale)))


def new_mask(source_size, fill=0):
    return Image.new("L", mask_size_for(source_size), fill)


def mask_region(mask, source_size, crop_box, target_size):
    """The part of `mask` under `crop_box` (source pixels), resized to `target_size`."""
    sx = mask.width / max(1, source_size[0])
    sy = mask.height / max(1, source_size[1])
    left, top, right, bottom = crop_box
    box = (left * sx, top * sy, right * sx, bottom * sy)
    return mask.resize(target_size, Image.BILINEAR, box=box)


def composite(effected, original, region, invert=False):
    """Effects where `region` is white, the original where it is black."""
    if invert:
        region = ImageChops.invert(region)
    effected = effected.convert("RGBA")
    original = original.convert("RGBA")
    if original.size != effected.size:
        original = original.resize(effected.size, Image.LANCZOS)
    return Image.composite(effected, original, region)


def overlay(image, region, color=(255, 42, 42), strength=0.45):
    """Tint the masked area so the user can see it (display only)."""
    rgba = image.convert("RGBA")
    tint = Image.new("RGBA", rgba.size, color + (255,))
    alpha = region.point(lambda value: int(value * strength))
    return Image.composite(tint, rgba, alpha)


@lru_cache(maxsize=32)
def _brush_stamp(diameter, softness):
    """Round brush tip: 255 in the middle, fading to 0 at the edge by `softness` (0-100)."""
    size = max(1, int(diameter))
    radius = size / 2.0
    hard = radius * (1.0 - min(100, max(0, softness)) / 100.0)
    coords = np.arange(size, dtype=np.float32) + 0.5 - radius
    dist = np.sqrt(coords[None, :] ** 2 + coords[:, None] ** 2)
    value = np.clip((radius - dist) / max(1e-3, radius - hard), 0.0, 1.0)
    return Image.fromarray((value * 255).astype(np.uint8), "L")


def paint_stroke(mask, start, end, diameter, softness, erase=False):
    """Paint (or erase) a line of brush stamps on `mask` in place. Points are in mask pixels."""
    stamp = _brush_stamp(max(1, int(round(diameter))), int(softness))
    if erase:
        stamp = ImageChops.invert(stamp)
    size = stamp.width
    (x0, y0), (x1, y1) = start, end
    steps = max(1, int(np.hypot(x1 - x0, y1 - y0) / max(1.0, size / 4.0)))
    for i in range(steps + 1):
        t = i / steps
        left = int(round(x0 + (x1 - x0) * t - size / 2.0))
        top = int(round(y0 + (y1 - y0) * t - size / 2.0))
        box = (left, top, left + size, top + size)
        area = mask.crop(box)
        area = ImageChops.darker(area, stamp) if erase else ImageChops.lighter(area, stamp)
        mask.paste(area, box)


def gradient_mask(size, side):
    """Effects strongest at `side` ("Top", "Bottom", "Left" or "Right"), fading across the image."""
    width, height = size
    if side in ("Top", "Bottom"):
        ramp = np.linspace(0.0, 255.0, height, dtype=np.float32)[:, None].repeat(width, axis=1)
        ramp = ramp[::-1] if side == "Top" else ramp
    else:
        ramp = np.linspace(0.0, 255.0, width, dtype=np.float32)[None, :].repeat(height, axis=0)
        ramp = ramp[:, ::-1] if side == "Left" else ramp
    return Image.fromarray(ramp.astype(np.uint8), "L")


def circle_mask(size, softness):
    """Effects inside an oval in the middle; softness (0-100) widens the fade."""
    width, height = size
    yy = (np.arange(height, dtype=np.float32) + 0.5) / height * 2.0 - 1.0
    xx = (np.arange(width, dtype=np.float32) + 0.5) / width * 2.0 - 1.0
    dist = np.sqrt(xx[None, :] ** 2 + yy[:, None] ** 2)
    fade = 0.02 + 0.6 * min(100, max(0, softness)) / 100.0
    value = np.clip((0.75 - dist) / fade + 0.5, 0.0, 1.0)
    return Image.fromarray((value * 255).astype(np.uint8), "L")


def brightness_mask(source, size, threshold, softness):
    """Effects on parts brighter than `threshold` (0-255); softness (0-100) blends the edge."""
    luma = np.asarray(source.convert("L").resize(size, Image.BILINEAR), dtype=np.float32)
    fade = 1.0 + 1.5 * min(100, max(0, softness))
    value = np.clip((luma - float(threshold)) / fade + 0.5, 0.0, 1.0)
    return Image.fromarray((value * 255).astype(np.uint8), "L")


# ---------------------------------------------------------------- app glue

def snapshot(app):
    """
    The mask as plain values for rendering (safe to hand to a worker thread).
    "steps" is None when the mask covers every effect, else the step keys it covers.
    """
    if app.mask_image is None or not app.mask_enabled_var.get():
        return None
    if not app.mask_only_var.get():
        return {"image": app.mask_image, "invert": bool(app.mask_invert_var.get()), "steps": None}
    # Effects re-render (in the background) while a stroke is still painting
    # into this image, so the render gets its own copy.
    image = app.mask_image.copy() if getattr(app, "_stroke_last", None) is not None else app.mask_image
    return {"image": image, "invert": bool(app.mask_invert_var.get()), "steps": frozenset(app.mask_steps)}


def step_masker(mask_values, reference_size, crop_box):
    """
    When the mask covers only some effects: a RenderContext.after_step hook that
    keeps those effects inside the mask. None when the mask covers everything.
    """
    if not mask_values or mask_values.get("steps") is None:
        return None
    steps, regions = mask_values["steps"], {}

    def after_step(key, before, after):
        if key not in steps:
            return after
        if after.size not in regions:
            regions[after.size] = mask_region(mask_values["image"], reference_size, crop_box, after.size)
        return composite(after, before, regions[after.size], mask_values["invert"])

    return after_step


def apply_to_render(app, mask_values, effected, original, reference_size):
    """Blend a rendered frame with its original through the mask."""
    if not mask_values or effected is None or mask_values.get("steps") is not None:
        return effected
    crop_box = app._get_active_crop_box(reference_size)
    region = mask_region(mask_values["image"], reference_size, crop_box, effected.size)
    return composite(effected, original, region, mask_values["invert"])


def display_overlay(app, image):
    """Tint the masked area of a displayed preview when Show Mask is on."""
    if not app.mask_show_var.get() or app.mask_image is None or app.current_pil_image is None:
        return image
    source_size = app.current_pil_image.size
    region = mask_region(app.mask_image, source_size, app._get_active_crop_box(source_size), image.size)
    if app.mask_invert_var.get():
        region = ImageChops.invert(region)
    return overlay(image, region, color=_hex_rgb(app.theme["accent"]))


def _hex_rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) if len(color) == 6 else (255, 42, 42)


def canvas_to_mask(app, x, y):
    """Canvas position -> mask pixel position, plus mask pixels per screen pixel."""
    left, top, width, height = app._display_rect
    source_size = app.current_pil_image.size
    crop_left, crop_top, crop_right, crop_bottom = app._get_active_crop_box(source_size)
    u = (x - left) / max(1, width)
    v = (y - top) / max(1, height)
    sx = app.mask_image.width / source_size[0]
    sy = app.mask_image.height / source_size[1]
    mx = (crop_left + u * (crop_right - crop_left)) * sx
    my = (crop_top + v * (crop_bottom - crop_top)) * sy
    per_screen_px = (crop_right - crop_left) / max(1, width) * sx
    return (mx, my), per_screen_px


def set_mask(app, image, enable=True):
    """Replace the mask (one undo step) and refresh the preview."""
    app.mask_image = image
    if enable:
        app.mask_enabled_var.set(True)
    app.request_preview_update(immediate=True)


def apply_shape(app, kind, side=None):
    if app.current_pil_image is None:
        return
    size = mask_size_for(app.current_pil_image.size)
    softness = app.mask_softness_slider.get()
    if kind == "gradient":
        image = gradient_mask(size, side)
    elif kind == "circle":
        image = circle_mask(size, softness)
    elif kind == "brightness":
        image = brightness_mask(app.current_pil_image, size, app.mask_threshold_slider.get(), softness)
    elif kind == "fill":
        image = new_mask(app.current_pil_image.size, 255)
    else:
        image = new_mask(app.current_pil_image.size, 0)
    app._mask_from_brightness = kind == "brightness"
    set_mask(app, image)


def refresh_from_brightness(app):
    """Threshold/softness moved: rebuild a brightness mask live."""
    if getattr(app, "_mask_from_brightness", False) and app.current_pil_image is not None:
        apply_shape(app, "brightness")


# ---------------------------------------------------------------- painting

def begin_stroke(app, event):
    if app.current_pil_image is None or getattr(app, "_display_rect", None) is None:
        return
    # Paint on a copy: undo snapshots keep the old image.
    app.mask_image = app.mask_image.copy() if app.mask_image is not None else new_mask(app.current_pil_image.size)
    app.mask_enabled_var.set(True)
    app._mask_from_brightness = False
    point, _scale = canvas_to_mask(app, event.x, event.y)
    app._stroke_last = point
    continue_stroke(app, event)


def continue_stroke(app, event):
    if getattr(app, "_stroke_last", None) is None:
        return
    point, per_screen_px = canvas_to_mask(app, event.x, event.y)
    diameter = max(1.0, app.mask_size_slider.get() * per_screen_px)
    paint_stroke(app.mask_image, app._stroke_last, point, diameter, app.mask_softness_slider.get(),
                 erase=app.mask_tool_var.get() == "Eraser")
    app._stroke_last = point
    redraw_masked_preview(app)


def end_stroke(app, _event=None):
    if getattr(app, "_stroke_last", None) is None:
        return
    app._stroke_last = None
    app.history.commit()


def redraw_masked_preview(app):
    """Recombine the cached preview layers with the edited mask, without re-running the effects."""
    layers = getattr(app, "_mask_layers", None)
    values = snapshot(app)
    if values is not None and values["steps"] is not None:
        # The mask sits between effects, so they have to run again.
        app.request_preview_update()
        return
    if layers is None or values is None:
        app.request_preview_update(immediate=True)
        return
    original, effected = layers
    app.pipeline_image = apply_to_render(app, values, effected, original, app.current_pil_image.size)
    app.display_image(app.pipeline_image)
