import numpy as np
from PIL import Image

from engine import effects
from engine.steps import CORE_STEPS, FINISH_STEPS, RenderContext, ordered_steps, run_steps
from utils import mask as mask_helpers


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
                             canvas_size=None, reference_size=None, keep_layers=False, draft_scale=None,
                             layers_out=None):
    """
    Render one frame.
    `draft_scale` (preview only, e.g. 0.5) renders a smaller, quicker draft
    that looks the same as the preview, just softer.
    `keep_layers` stores the original and the unmasked result on the app, so
    mask painting can redraw the preview without re-running the effects.
    From a background thread, pass `canvas_size` (read on the UI thread) so the
    Tk canvas is not touched here, and `reference_size` for images other than
    the one loaded in the editor (batch processing). `layers_out` (a dict)
    receives the mask layers instead of the app, for background renders.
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
        target_size = preview_size
        if draft_scale:
            target_size = (max(1, int(preview_size[0] * draft_scale)), max(1, int(preview_size[1] * draft_scale)))
        if target_size != base_source.size:
            base_source = base_source.resize(target_size, Image.LANCZOS)
            if blend_source is not None:
                blend_source = blend_source.resize(target_size, Image.LANCZOS)
        render_scale = target_size[0] / max(1, preview_size[0])
    else:
        # Scale factor that normalizes pixel-based effect parameters so that
        # the full-resolution export matches the preview appearance.
        render_scale = base_source.size[0] / max(1, preview_size[0])

    after_step = mask_helpers.step_masker(effect_values.get("mask"), base_reference_size,
                                          app._get_active_crop_box(base_reference_size))
    img = process_effects_on_image(app, base_source, effect_values=effect_values, render_scale=render_scale,
                                   seed=seed, after_step=after_step)
    if blend_source is not None:
        overlay_processed = process_effects_on_image(app, blend_source, effect_values=effect_values,
                                                     render_scale=render_scale, seed=seed, after_step=after_step)
        blend_factor = float(app.blend_slider.get()) if hasattr(app, "blend_slider") else 0.0
        if blend_factor > 0.0:
            img = effects.blend_images(img, overlay_processed, blend_factor)

    if img is None:
        return None

    img = app._apply_manual_blending(img, frame_index=frame_index)
    img = apply_crt_effects(app, img, effect_values=effect_values, render_scale=render_scale, seed=seed,
                            after_step=after_step)
    img = app.apply_export_compression(img)
    if layers_out is not None:
        layers_out["layers"] = (base_source, img)
    elif keep_layers:
        app._mask_layers = (base_source, img)
    return mask_helpers.apply_to_render(app, effect_values.get("mask"), img, base_source, base_reference_size)


def preview_values(app):
    """Effect values for the editor's current image (first frame in video mode)."""
    base_values = app._collect_effect_values()
    return modulate_video_effect_values(app, 0, base_values) if app.is_video_mode else base_values


def render_current_image(app, for_preview=False, draft_scale=None):
    if app.image_object is None or app.current_pil_image is None:
        return None

    values = preview_values(app)
    return render_frame_with_values(app, app.current_pil_image, values, for_preview=for_preview, frame_index=0,
                                    keep_layers=for_preview, draft_scale=draft_scale)


def apply_pipeline(app, draft_scale=None):
    if app.image_object:
        preview_img = render_current_image(app, for_preview=True, draft_scale=draft_scale)
        if preview_img is not None:
            app.pipeline_image = preview_img
            app.display_image(preview_img)


def process_effects_on_image(app, pil_img, effect_values=None, render_scale=1.0, seed=0, after_step=None):
    """Run the core effect steps (before blending) on one image."""
    if pil_img is None:
        return None
    if effect_values is None:
        effect_values = app._collect_effect_values()
    ctx = RenderContext(seed=seed, render_scale=render_scale, after_step=after_step)
    steps = ordered_steps(CORE_STEPS, effect_values.get("effect_order"))
    return run_steps(pil_img, steps, effect_values, ctx)


def apply_crt_effects(app, img, effect_values=None, render_scale=1.0, seed=0, after_step=None):
    """Run the finish (CRT/screen) effect steps on the blended result."""
    if img is None:
        return None
    if effect_values is None:
        effect_values = app._collect_effect_values()
    ctx = RenderContext(seed=seed, render_scale=render_scale, after_step=after_step)
    return run_steps(img, FINISH_STEPS, effect_values, ctx)
