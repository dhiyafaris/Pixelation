"""One place that knows every effect control: used by reset, undo/redo,
presets and theme rebuilds, so a new control only has to be added here.
"""

import json

# Slider attribute on the app -> default value.
EFFECT_SLIDERS = {
    "pixel_slider": 1.0,
    "jitter_slider": 0,
    "block_slider": 0,
    "sort_slider": 0,
    "hue_slider": 0,
    "saturation_slider": 1.0,
    "contrast_slider": 1.0,
    "random_pixel_slider": 0.0,
    "blur_slider": 0,
    "color_reducer_slider": 256,
    "legacy_color_slider": 256,
    "bend_slider": 0,
    "datamosh_slider": 0,
    "blend_slider": 0.0,
    "curvature_slider": 0,
    "distortion_slider": 0,
    "glow_slider": 0,
    "noise_slider": 0,
    "scanline_slider": 0,
    "rgb_shift_slider": 0,
    "vignette_slider": 0,
    "dither_levels_slider": 2,
    "dither_size_slider": 1,
    "vhs_slider": 0,
    "wave_slider": 0,
    "wave_length_slider": 40,
    "drag_slider": 0,
    "tile_slider": 0,
    "tile_size_slider": 40,
    "jpeg_loss_slider": 0,
    "bit_crush_slider": 0,
    "interlace_slider": 0,
    "interlace_size_slider": 2,
    "psort_low_slider": 60,
    "psort_high_slider": 200,
    "psort_angle_slider": 0,
    "psort_span_slider": 0,
    "gmap_slider": 100,
    "halftone_slider": 0,
    "neon_slider": 0,
    "grain_slider": 0,
    "leak_slider": 0,
    "ascii_slider": 0,
}

# Tk variable attribute on the app -> default value.
EFFECT_VARS = {
    "invert_state": False,
    "bend_mode_var": "Byte Shift",
    "datamosh_mode_var": "AVI Style",
    "export_compression_var": "No Compression",
    "dither_mode_var": "Off",
    "channel_swap_var": "Off",
    "wave_mode_var": "Horizontal",
    "mirror_mode_var": "Off",
    "drag_dir_var": "Right",
    "tile_mode_var": "Shuffle",
    "xor_mode_var": "Off",
    "psort_mode_var": "Off",
    "gmap_mode_var": "Off",
    "palette_map_var": "Off",
    "halftone_mode_var": "Mono",
    "ascii_mode_var": "Mono",
    "effect_order_var": "",  # comma-separated step keys; "" = default order
}

# Randomize groups -> the controls each one sets. Locking any of these controls
# keeps the whole group as it is when the user hits Randomize.
RANDOMIZE_GROUPS = {
    "pixel_scale": ("pixel_slider",),
    "jitter": ("jitter_slider",),
    "block": ("block_slider",),
    "sort": ("sort_slider",),
    "hue": ("hue_slider",),
    "saturation": ("saturation_slider",),
    "contrast": ("contrast_slider",),
    "invert": ("invert_state",),
    "random_pixels": ("random_pixel_slider",),
    "blur": ("blur_slider",),
    "color_reducer": ("color_reducer_slider",),
    "legacy_collapse": ("legacy_color_slider",),
    "bending": ("bend_slider", "bend_mode_var"),
    "datamosh": ("datamosh_slider", "datamosh_mode_var"),
    "curvature": ("curvature_slider",),
    "distortion": ("distortion_slider",),
    "glow": ("glow_slider",),
    "noise": ("noise_slider",),
    "scanlines": ("scanline_slider",),
    "rgb_shift": ("rgb_shift_slider",),
    "vignette": ("vignette_slider",),
    "dither": ("dither_mode_var", "dither_levels_slider", "dither_size_slider"),
    "vhs": ("vhs_slider",),
    "channel_swap": ("channel_swap_var",),
    "wave": ("wave_mode_var", "wave_slider", "wave_length_slider"),
    "mirror": ("mirror_mode_var",),
    "drag": ("drag_dir_var", "drag_slider"),
    "tile": ("tile_mode_var", "tile_slider", "tile_size_slider"),
    "jpeg_loss": ("jpeg_loss_slider",),
    "bit_crush": ("bit_crush_slider", "xor_mode_var"),
    "interlace": ("interlace_slider", "interlace_size_slider"),
    "psort": ("psort_mode_var", "psort_low_slider", "psort_high_slider", "psort_angle_slider", "psort_span_slider"),
    "gmap": ("gmap_mode_var", "gmap_slider"),
    "palette_map": ("palette_map_var",),
    "halftone": ("halftone_slider", "halftone_mode_var"),
    "neon": ("neon_slider",),
    "grain": ("grain_slider",),
    "leak": ("leak_slider",),
    "ascii": ("ascii_slider", "ascii_mode_var"),
    "blend": ("blend_slider",),
    "compression": ("export_compression_var",),
}

PRESET_APP = "Pixelation"
PRESET_VERSION = 1


def get_effect_settings(app):
    """Snapshot every effect control, plus the glitch seed."""
    settings = {"seed": int(app.effect_seed)}
    for name in EFFECT_SLIDERS:
        if hasattr(app, name):
            settings[name] = float(getattr(app, name).get())
    for name in EFFECT_VARS:
        if hasattr(app, name):
            settings[name] = getattr(app, name).get()
    return settings


def set_effect_values(app, settings):
    """Set effect controls from a snapshot, without refreshing. Unknown keys are ignored."""
    for name in EFFECT_SLIDERS:
        if name in settings and hasattr(app, name):
            getattr(app, name).set(float(settings[name]))
    for name, default in EFFECT_VARS.items():
        if name in settings and hasattr(app, name):
            value = settings[name]
            getattr(app, name).set(bool(value) if isinstance(default, bool) else str(value))
    if "seed" in settings:
        app.effect_seed = int(settings["seed"]) & 0xFFFFFFFF


def apply_effect_settings(app, settings, refresh=True):
    """Set effect controls from a snapshot as one update, then refresh the preview."""
    app.begin_bulk_update()
    try:
        set_effect_values(app, settings)
    finally:
        app.end_bulk_update(refresh=refresh)


def default_effect_settings(app):
    settings = dict(EFFECT_SLIDERS)
    settings.update(EFFECT_VARS)
    settings["seed"] = app.effect_seed
    return settings


# ---------------------------------------------------------------- presets

def save_preset(app, file_path, name):
    data = {
        "app": PRESET_APP,
        "version": PRESET_VERSION,
        "name": name,
        "settings": get_effect_settings(app),
    }
    with open(file_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)


def load_preset(file_path):
    """Read a preset file; returns (name, settings). Raises ValueError if invalid."""
    with open(file_path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or data.get("app") != PRESET_APP or not isinstance(data.get("settings"), dict):
        raise ValueError("This is not a Pixelation preset file.")
    settings = {}
    for key, value in data["settings"].items():
        if key in EFFECT_SLIDERS or key == "seed":
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                settings[key] = value
        elif key in EFFECT_VARS:
            if isinstance(value, (str, bool)):
                settings[key] = value
    return str(data.get("name") or "Preset"), settings


# ---------------------------------------------------------------- undo/redo

class EffectHistory:
    """
    Undo/redo for effect settings. A change is recorded once the controls
    have been still for `settle_ms`, so one slider drag is one undo step.
    """

    def __init__(self, app, limit=100, settle_ms=400):
        self.app = app
        self.limit = limit
        self.settle_ms = settle_ms
        self.undo_stack = []
        self.redo_stack = []
        self.current = None
        self._job = None

    def reset(self):
        """Forget history; the current controls become the starting point."""
        self._cancel_job()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.current = self._snapshot()
        self.update_buttons()

    def _snapshot(self):
        """Effect settings plus the mask (an image reference; masks are never edited in place)."""
        settings = get_effect_settings(self.app)
        mask_state = getattr(self.app, "mask_state", None)
        if mask_state is not None:
            settings["_mask"] = mask_state()
        return settings

    def schedule_commit(self):
        self._cancel_job()
        self._job = self.app.root.after(self.settle_ms, self.commit)

    def commit(self):
        self._cancel_job()
        settings = self._snapshot()
        if self.current is None:
            self.current = settings
        elif settings != self.current:
            self.undo_stack.append(self.current)
            del self.undo_stack[:-self.limit]
            self.redo_stack.clear()
            self.current = settings
        self.update_buttons()

    def undo(self):
        self.commit()  # record a change still waiting to settle
        if not self.undo_stack:
            return
        self.redo_stack.append(self.current)
        self._restore(self.undo_stack.pop())

    def redo(self):
        self.commit()
        if not self.redo_stack:
            return
        self.undo_stack.append(self.current)
        self._restore(self.redo_stack.pop())

    def _restore(self, settings):
        self.current = settings
        if "_mask" in settings:
            self.app.restore_mask_state(settings["_mask"])
        apply_effect_settings(self.app, settings, refresh=True)
        self._cancel_job()
        self.update_buttons()

    def _cancel_job(self):
        if self._job is not None:
            self.app.root.after_cancel(self._job)
            self._job = None

    def update_buttons(self):
        for attr, stack in (("undo_button", self.undo_stack), ("redo_button", self.redo_stack)):
            button = getattr(self.app, attr, None)
            if button is not None and button.winfo_exists():
                button.configure(state="normal" if stack else "disabled")
