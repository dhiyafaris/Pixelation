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
    """
    return {
        "Pixelation Punk": {
            "bg": "#0a0a0c",
            "panel": "#141418",
            "panel_alt": "#1e1e25",
            "panel_soft": "#26262f",
            "border": "#ff2d8d",
            "text": "#f5f5f7",
            "muted": "#a9a9b8",
            "canvas": "#050506",
            "field": "#0e0e11",
            "field_border": "#b8ff1f",
            "accent": "#ff2d8d",
            "accent_soft": "#c2156a",
            "button": "#24242d",
            "button_alt": "#30303b",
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
            "bg": "#0a0a0a",
            "panel": "#151515",
            "panel_alt": "#1f1f1f",
            "panel_soft": "#272727",
            "border": "#ffd400",
            "text": "#f5f5f0",
            "muted": "#b5b09a",
            "canvas": "#050505",
            "field": "#0e0e0e",
            "field_border": "#ffd400",
            "accent": "#ffd400",
            "accent_soft": "#ffd400",
            "accent_text": "#111111",
            "button": "#242424",
            "button_alt": "#2f2f2f",
            "shadow_dark": "#000000",
            "shadow_light": "#ffd400",
            "title": "#ffd400",
            "heading": "#ffd400",
        },
    }
