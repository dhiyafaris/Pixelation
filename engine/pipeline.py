import numpy as np
from PIL import Image, ImageFilter

from engine.image_object import ImageObject
from engine import effects


def snapshot_video_intensity(app):
    """
    Read the per-effect video intensity controls into plain numbers.
    UI thread only; the result is safe to use from a background thread.
    """
    if not app.is_video_mode or not app.video_intensity_controls:
        return {}
    return {
        key: (float(controls["step"].get()), float(controls["drift"].get()))
        for key, controls in app.video_intensity_controls.items()
    }


def modulate_video_effect_values(app, frame_index, base_values, intensity=None):
    if intensity is None:
        intensity = snapshot_video_intensity(app)
    if not intensity:
        return dict(base_values)

    specs = app._video_effect_specs()
    values = dict(base_values)
    for key, (step_value, drift_value) in intensity.items():
        spec = specs.get(key)
        if spec is None:
            continue

        every_n = max(1, int(step_value))
        drift_pct = max(0.0, min(100.0, drift_value)) / 100.0
        if drift_pct <= 0.0:
            continue

        if spec["type"] == "bool":
            if ((frame_index // every_n) % 2) == 1:
                values[key] = not bool(base_values.get(key, False))
            continue

        base_value = float(base_values.get(key, spec["default"]))
        phase = (frame_index / float(every_n)) * 0.35
        wave = float(np.sin(phase))
        candidate = base_value * (1.0 + (wave * drift_pct))

        minimum = float(spec["min"])
        maximum = float(spec["max"])

        if abs(base_value) <= 0.001 and (maximum - minimum) > 0.0:
            midpoint = 0.5 * (minimum + maximum)
            span = 0.5 * (maximum - minimum)
            candidate = midpoint + (span * wave * drift_pct)

        candidate = max(minimum, min(maximum, candidate))
        if spec["type"] == "int":
            candidate = int(round(candidate))
        values[key] = candidate

    return values


def frame_seed(app, frame_index=0):
    """Seed for one frame: fixed per image, different per video/animation frame."""
    return (int(getattr(app, "effect_seed", 0)) + int(frame_index) * 1000003) & 0xFFFFFFFF


def preview_processing_size(image_size, canvas_size):
    """
    Size used for the interactive preview of an image shown on a canvas.
    It is also the reference that pixel-based effect strengths are relative to.
    """
    canvas_width = max(1, canvas_size[0])
    canvas_height = max(1, canvas_size[1])
    img_width, img_height = image_size
    ratio = min(canvas_width / img_width, canvas_height / img_height, 1.0)
    preview_scale = min(1.0, ratio * 1.25)
    return (
        max(1, int(img_width * preview_scale)),
        max(1, int(img_height * preview_scale)),
    )


def render_frame_with_values(app, source_image, effect_values, for_preview=False, frame_index=0,
                             canvas_size=None, reference_size=None):
    """
    Render one frame.
    From a background thread, pass `canvas_size` (read on the UI thread) so the
    Tk canvas is not touched here, and `reference_size` for images other than
    the one loaded in the editor (batch processing).
    """
    if source_image is None:
        return None

    seed = frame_seed(app, frame_index)

    if reference_size is not None:
        base_reference_size = reference_size
    elif app.current_pil_image is not None:
        base_reference_size = app.current_pil_image.size
    else:
        base_reference_size = source_image.size
    base_source = app._crop_to_visible_area(source_image, base_reference_size)
    blend_source = app._crop_to_visible_area(app.blend_image_pil, base_reference_size)

    # Compute the preview size — used both for scaling and as the reference
    # for normalizing pixel-based effect parameters.
    if canvas_size is None:
        canvas_size = app._get_canvas_size()
    preview_size = preview_processing_size(base_source.size, canvas_size)

    if for_preview:
        if preview_size != base_source.size:
            base_source = base_source.resize(preview_size, Image.LANCZOS)
            if blend_source is not None:
                blend_source = blend_source.resize(preview_size, Image.LANCZOS)
        render_scale = 1.0
    else:
        # Scale factor that normalizes pixel-based effect parameters so that
        # the full-resolution export matches the preview appearance.
        render_scale = base_source.size[0] / max(1, preview_size[0])

    img = process_effects_on_image(app, base_source, effect_values=effect_values, render_scale=render_scale, seed=seed)
    if blend_source is not None:
        overlay_processed = process_effects_on_image(app, blend_source, effect_values=effect_values, render_scale=render_scale, seed=seed)
        blend_factor = float(app.blend_slider.get()) if hasattr(app, "blend_slider") else 0.0
        if blend_factor > 0.0:
            img = effects.blend_images(img, overlay_processed, blend_factor)

    if img is None:
        return None

    img = app._apply_manual_blending(img, frame_index=frame_index)
    img = apply_crt_effects(app, img, effect_values=effect_values, render_scale=render_scale, seed=seed)
    return app.apply_export_compression(img)


def render_current_image(app, for_preview=False):
    if app.image_object is None or app.current_pil_image is None:
        return None

    base_values = app._collect_effect_values()
    values = modulate_video_effect_values(app, 0, base_values) if app.is_video_mode else base_values
    return render_frame_with_values(app, app.current_pil_image, values, for_preview=for_preview, frame_index=0)


def apply_pipeline(app):
    if app.image_object:
        preview_img = render_current_image(app, for_preview=True)
        if preview_img is not None:
            app.pipeline_image = preview_img
            app.display_image(preview_img)


def process_effects_on_image(app, pil_img, effect_values=None, render_scale=1.0, seed=0):
    if pil_img is None:
        return None

    if effect_values is None:
        effect_values = app._collect_effect_values()

    arr = np.array(pil_img.convert("RGBA"))
    temp_obj = ImageObject(name="temp", size=pil_img.size, pixel_array=arr)

    scale_factor = float(effect_values.get("pixel_scale", 1.0))
    jitter_val = int(effect_values.get("jitter", 0))
    block_val = int(effect_values.get("block", 0))
    sort_val = int(effect_values.get("sort", 0))

    img = effects.pixelate(temp_obj, scale_factor, jitter_val, block_val, sort_val, render_scale=render_scale, seed=seed)

    hue_shift = int(effect_values.get("hue", 0))
    saturation_factor = float(effect_values.get("saturation", 1.0))
    contrast_factor = float(effect_values.get("contrast", 1.0))
    invert_factor = float(effect_values.get("invert", False))

    img = effects.adjust_hue(img, hue_shift)
    img = effects.adjust_saturation(img, saturation_factor)
    img = effects.adjust_contrast(img, contrast_factor)
    img = effects.adjust_invert(img, invert_factor)

    blur_radius = app._effect_int(effect_values, "blur", 0)
    color_bins = app._effect_int(effect_values, "color_reducer", 256)
    legacy_bins = app._effect_int(effect_values, "legacy_collapse", 256)

    if blur_radius > 0:
        scaled_blur = max(1, int(round(blur_radius * render_scale)))
        img = img.filter(ImageFilter.GaussianBlur(scaled_blur))

    if color_bins < 256:
        img = effects.reduce_colors(img, color_bins)

    if legacy_bins < 256:
        img = effects.reduce_colors_legacy(img, legacy_bins)

    bend_amount = app._effect_float(effect_values, "bending", 0.0)

    if bend_amount > 0.0:
        img = effects.apply_data_bending(img, bend_amount, effect_values.get("bend_mode", app.bend_mode_var.get()))

    datamosh_amount = app._effect_float(effect_values, "datamosh", 0.0)

    if datamosh_amount > 0.0:
        img = effects.apply_datamosh(img, datamosh_amount, effect_values.get("datamosh_mode", app.datamosh_mode_var.get()))

    random_factor = app._effect_float(effect_values, "random_pixels", 0.0)

    if random_factor > 0.0:
        img = effects.randomize_pixels(img, random_factor, seed=seed, render_scale=render_scale)

    img = effects.swap_channels(img, effect_values.get("channel_swap", "Off"))

    vhs_strength = app._effect_int(effect_values, "vhs", 0)
    if vhs_strength > 0:
        img = effects.vhs_tracking(img, vhs_strength, seed=seed, render_scale=render_scale)

    img = effects.dither(
        img,
        effect_values.get("dither_mode", "Off"),
        levels=app._effect_int(effect_values, "dither_levels", 2),
        dot_size=app._effect_int(effect_values, "dither_size", 1),
        render_scale=render_scale,
    )

    return img


def apply_crt_effects(app, img, effect_values=None, render_scale=1.0, seed=0):
    if img is None:
        return None

    if effect_values is None:
        effect_values = app._collect_effect_values()

    scanline_strength = int(effect_values.get("scanlines", 0))
    curvature_strength = int(effect_values.get("curvature", 0))
    distortion_strength = int(effect_values.get("distortion", 0))
    glow_strength = int(effect_values.get("glow", 0))
    noise_strength = int(effect_values.get("noise", 0))
    rgb_shift = int(effect_values.get("rgb_shift", 0))
    vignette_strength = int(effect_values.get("vignette", 0))

    img = effects.apply_horizontal_distortion(img, distortion_strength)
    img = effects.apply_screen_curvature(img, curvature_strength)
    img = effects.apply_scanlines(img, scanline_strength, render_scale=render_scale)
    img = effects.apply_rgb_shift(img, rgb_shift, render_scale=render_scale)
    img = effects.apply_phosphor_glow(img, glow_strength, render_scale=render_scale)
    img = effects.apply_static_noise(img, noise_strength, seed=seed, render_scale=render_scale)
    img = effects.apply_vignette(img, vignette_strength)
    return img
