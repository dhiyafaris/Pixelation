"""
Built-in looks: ready-made effect settings, picked from the Looks menu.

Each look lists only the controls it changes. Applying one starts from the
default settings, so no leftovers from the last look carry over, and keeps
the current glitch seed. Keys are the control names in
utils/effect_settings.py (EFFECT_SLIDERS and EFFECT_VARS).
"""

LOOKS = {
    "VHS Tape": {
        "vhs_slider": 45, "scanline_slider": 35, "rgb_shift_slider": 6, "noise_slider": 18,
        "saturation_slider": 1.25, "jitter_slider": 6, "vignette_slider": 30,
    },
    "Corrupted JPEG": {
        "jpeg_loss_slider": 70, "block_slider": 25, "datamosh_slider": 30, "rgb_shift_slider": 3,
    },
    "Thermal Cam": {
        "gmap_mode_var": "Thermal", "scanline_slider": 25, "noise_slider": 10, "vignette_slider": 35,
    },
    "Night Vision": {
        "gmap_mode_var": "Night Vision", "grain_slider": 45, "scanline_slider": 30,
        "vignette_slider": 60, "glow_slider": 25,
    },
    "Game Boy": {
        "pixel_slider": 0.3, "palette_map_var": "Game Boy", "dither_mode_var": "Bayer 4x4",
    },
    "PICO-8 Dream": {
        "pixel_slider": 0.4, "palette_map_var": "PICO-8", "dither_mode_var": "Bayer 8x8",
        "saturation_slider": 1.4,
    },
    "1-Bit Print": {
        "palette_map_var": "1-Bit", "dither_mode_var": "Floyd-Steinberg", "contrast_slider": 1.3,
    },
    "Pixel Melt": {
        "psort_mode_var": "Brightness", "psort_low_slider": 70, "psort_high_slider": 240,
        "psort_angle_slider": 90, "rgb_shift_slider": 4,
    },
    "Acid Melt": {
        "psort_mode_var": "Brightness", "psort_low_slider": 40, "psort_high_slider": 230,
        "psort_angle_slider": 0, "hue_slider": 40, "saturation_slider": 1.5,
    },
    "Old CRT": {
        "curvature_slider": 45, "scanline_slider": 55, "glow_slider": 35, "rgb_shift_slider": 5,
        "noise_slider": 12, "vignette_slider": 55,
    },
    "Neon Ghost": {
        "neon_slider": 80, "leak_slider": 45, "glow_slider": 30,
    },
    "Kaleido Trip": {
        "mirror_mode_var": "Kaleidoscope 8", "gmap_mode_var": "Cyberpunk", "glow_slider": 20,
    },
    "Comic Dots": {
        "halftone_slider": 6, "halftone_mode_var": "Color", "saturation_slider": 1.3,
    },
    "ASCII Terminal": {
        "ascii_slider": 9, "ascii_mode_var": "Color", "gmap_mode_var": "Toxic", "scanline_slider": 25,
    },
    "Slit-Scan": {
        "wave_mode_var": "Slit-Scan", "wave_slider": 55, "wave_length_slider": 30, "rgb_shift_slider": 4,
    },
    "Signal Lost": {
        "jitter_slider": 35, "block_slider": 35, "channel_swap_var": "RGB -> GBR", "interlace_slider": 45,
        "noise_slider": 25, "rgb_shift_slider": 10,
    },
}


def look_settings(name, defaults):
    """The full settings for `name`: the defaults with that look's changes on top."""
    settings = dict(defaults)
    settings.update(LOOKS[name])
    return settings
