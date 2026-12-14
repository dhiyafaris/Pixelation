import tkinter.font as tkfont

DEFAULT_THEME = "Pixelation Punk"

# (regular family, weight), (heavy family, weight), in order of preference.
_FONT_CHOICES = [
    (("Segoe UI Semibold", "normal"), ("Segoe UI Black", "normal")),  # Windows
    (("Helvetica Neue", "bold"), ("Helvetica Neue", "bold")),          # macOS
    (("DejaVu Sans", "bold"), ("DejaVu Sans", "bold")),                # Linux
]


def setup_fonts(root):
    """
    Pick a bold, easy-to-read font that is installed, and make it the
    default for every widget. Returns {"body": (family, weight), "heavy": ...}.
    """
    families = set(tkfont.families(root))
    body, heavy = ("Helvetica", "bold"), ("Helvetica", "bold")
    for regular_choice, heavy_choice in _FONT_CHOICES:
        if regular_choice[0] in families:
            body = regular_choice
            heavy = heavy_choice if heavy_choice[0] in families else regular_choice
            break

    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
                 "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont"):
        try:
            tkfont.nametofont(name, root=root).configure(family=body[0], weight=body[1], size=10)
        except Exception:
            pass
    return {"body": body, "heavy": heavy}


def create_theme_presets():
    """
    Return the available app themes.
    "flat": True gives the flat look: thin "line" outlines, filled
    accent sliders, solid accent main buttons and active tab.
    """
    return {
        "Pixelation Punk": {
            "flat": True,
            "line": "#2e2e36",
            "bg": "#0a0a0c",
            "panel": "#0e0e11",
            "panel_alt": "#1c1c22",
            "panel_soft": "#24242b",
            "border": "#2e2e36",
            "text": "#f5f5f7",
            "muted": "#b4b4c2",
            "canvas": "#050506",
            "field": "#0e0e11",
            "field_border": "#6a6a76",
            "accent": "#ff2d8d",
            "accent_soft": "#ff2d8d",
            "button": "#0e0e11",
            "button_alt": "#0e0e11",
            "shadow_dark": "#000000",
            "shadow_light": "#ff2d8d",
            "accent_text": "#ffffff",
            # Optional: title / card heading colors (fall back to "text").
            "title": "#ff2d8d",
            "heading": "#b8ff1f",
        },
        "Light": {
            "bg": "#efefeb",
            "panel": "#ffffff",
            "panel_alt": "#f2f2ee",
            "panel_soft": "#e9e9e4",
            "border": "#1a1a1a",
            "text": "#121212",
            "muted": "#5a5a61",
            "canvas": "#d6d6d0",
            "field": "#ffffff",
            "field_border": "#1a1a1a",
            "accent": "#d6006f",
            "accent_soft": "#d6006f",
            "accent_text": "#ffffff",
            "button": "#ecece7",
            "button_alt": "#e0e0da",
            "shadow_dark": "#9a9a96",
            "shadow_light": "#1a1a1a",
            "title": "#d6006f",
            "heading": "#121212",
        },
        "Black & Yellow": {
            "flat": True,
            "line": "#2e2e2e",
            "bg": "#0a0a0a",
            "panel": "#0d0d0d",
            "panel_alt": "#1a1a1a",
            "panel_soft": "#202020",
            "border": "#2e2e2e",
            "text": "#f5f5f0",
            "muted": "#bdbdbd",
            "canvas": "#050505",
            "field": "#0d0d0d",
            "field_border": "#6a6a6a",
            "accent": "#ffd400",
            "accent_soft": "#ffd400",
            "accent_text": "#111111",
            "button": "#0d0d0d",
            "button_alt": "#0d0d0d",
            "shadow_dark": "#000000",
            "shadow_light": "#ffd400",
            "title": "#ffd400",
            "heading": "#ffd400",
        },
    }
