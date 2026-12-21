import tkinter as tk
from tkinter import ttk

from engine import effects
from utils import export as export_helpers
from utils.animation import LOOP_FRAME_RANGE, LOOP_MOTIONS
from utils import version as version_info
from utils import mask as mask_helpers
from utils import looks

LOOKS_PROMPT = "Pick a Look..."


def build_ui_shell(app):
    app.root.configure(bg=app.theme["bg"])
    configure_notebook_style(app)

    if hasattr(app, "app_shell") and app.app_shell is not None:
        app.app_shell.destroy()

    app.app_shell = tk.Frame(app.root, bg=app.theme["bg"])
    app.app_shell.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
    app.app_shell.grid_columnconfigure(0, weight=3)
    app.app_shell.grid_columnconfigure(1, weight=2, minsize=360)
    app.app_shell.grid_rowconfigure(1, weight=1)

    build_header(app)
    build_preview_panel(app)
    build_control_sidebar(app)


def configure_notebook_style(app):
    style = ttk.Style(app.root)
    try:
        style.theme_use("classic")
    except tk.TclError:
        pass

    style.configure(
        "Weird.TNotebook",
        background=app.theme["bg"],
        borderwidth=1,
        tabmargins=(2, 2, 2, 0),
    )
    style.configure(
        "Weird.TNotebook.Tab",
        background=app.theme["panel"],
        foreground=app.theme["text"],
        padding=(6, 6),
        borderwidth=1,
        relief="raised",
        focuscolor=app.theme["panel"],
    )
    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=app.theme["panel_alt"],
        background=app.theme["accent"],
        bordercolor=app.theme["border"],
    )
    if app.theme.get("flat"):
        style.configure("Weird.TNotebook.Tab", background=app.theme["bg"], relief="flat",
                        bordercolor=app.theme["line"], lightcolor=app.theme["line"],
                        darkcolor=app.theme["line"])
        style.map(
            "Weird.TNotebook.Tab",
            background=[("selected", app.theme["accent"]), ("active", app.theme["panel_soft"])],
            foreground=[("selected", app.theme["accent_text"]), ("active", app.theme["text"])],
        )
    else:
        style.map(
            "Weird.TNotebook.Tab",
            background=[("selected", app.theme["panel_alt"]), ("active", app.theme["panel_soft"])],
            foreground=[("selected", app.theme["text"]), ("active", app.theme["text"])],
        )


def build_header(app):
    app.header_frame = tk.Frame(app.app_shell, bg=app.theme["bg"])
    app.header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
    app.header_frame.grid_columnconfigure(0, weight=1)

    title_block = tk.Frame(app.header_frame, bg=app.theme["bg"])
    title_block.grid(row=0, column=0, sticky="w")

    title_row = tk.Frame(title_block, bg=app.theme["bg"])
    title_row.pack(anchor="w")
    # Flat themes write "PIXEL" in the accent color and "ATION" in the text color.
    parts = [("PIXEL", app.theme["accent"]), ("ATION", app.theme["text"])] if app.theme.get("flat") \
        else [("PIXELATION", app.theme.get("title", app.theme["text"]))]
    for text, color in parts:
        tk.Label(title_row, text=text, fg=color, bg=app.theme["bg"], font=app.font(24, heavy=True),
                 bd=0, padx=0).pack(side=tk.LEFT)
    tk.Label(
        title_block,
        text="Loud glitch art. Break your pixels.",
        fg=app.theme["muted"],
        bg=app.theme["bg"],
        font=app.font(10),
    ).pack(anchor="w", pady=(2, 0))

    info_row = tk.Frame(title_block, bg=app.theme["bg"])
    info_row.pack(anchor="w", padx=(4, 0), pady=(1, 0))
    tk.Label(info_row, text=f"v{version_info.APP_VERSION}  \u2022  by {version_info.AUTHOR}  \u2022  ",
             fg=app.theme["muted"], bg=app.theme["bg"], font=app.font(9), bd=0, padx=0).pack(side=tk.LEFT)
    github_link = tk.Label(info_row, text="GitHub", fg=app.theme["accent"], bg=app.theme["bg"],
                           font=app.font(9, heavy=True), cursor="hand2", bd=0, padx=0)
    github_link.bind("<Button-1>", app.open_github)
    github_link.pack(side=tk.LEFT)
    app.update_label = tk.Label(info_row, fg=app.theme.get("heading", app.theme["accent"]), bg=app.theme["bg"],
                                font=app.font(9, heavy=True), cursor="hand2", bd=0, padx=0)
    app.update_label.bind("<Button-1>", app.open_update_page)
    app._show_update_notice()

    actions = tk.Frame(app.header_frame, bg=app.theme["bg"])
    actions.grid(row=0, column=1, sticky="e")

    app.undo_button = tk.Button(
        actions,
        text="Undo",
        command=app.undo,
        **app._button_style(app.theme["button"]),
    )
    app.undo_button.pack(side=tk.LEFT, padx=(0, 4))

    app.redo_button = tk.Button(
        actions,
        text="Redo",
        command=app.redo,
        **app._button_style(app.theme["button"]),
    )
    app.redo_button.pack(side=tk.LEFT, padx=(0, 12))

    app.upload_button = tk.Button(
        actions,
        text="Upload",
        command=app.upload_image,
        **app._button_style(app.theme["button"]),
    )
    app.upload_button.pack(side=tk.LEFT, padx=(0, 8))

    app.save_button = tk.Button(
        actions,
        text="Save As",
        command=app.save_as,
        **app._button_style(app.theme["accent_soft"]),
    )
    app.save_button.pack(side=tk.LEFT, padx=(0, 8))

    app.randomize_settings_button = tk.Button(
        actions,
        text="Randomize Settings",
        command=app.open_randomize_settings,
        **app._button_style(app.theme["button_alt"]),
    )
    app.randomize_settings_button.pack(side=tk.LEFT, padx=(0, 8))

    app.settings_button = tk.Button(
        actions,
        text="Settings",
        command=app.open_app_settings,
        **app._button_style(app.theme["button"]),
    )
    app.settings_button.pack(side=tk.LEFT)


def build_preview_panel(app):
    app.preview_frame, preview_body = app._create_card(
        app.app_shell,
        "Preview",
        app.preview_hint_var,
        stretch=True,
    )
    app.preview_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
    app.preview_frame.grid_rowconfigure(1, weight=1)
    app.preview_frame.grid_columnconfigure(0, weight=1)

    tk.Label(
        preview_body,
        textvariable=app.preview_title_var,
        fg=app.theme["text"],
        bg=app.theme["panel"],
        font=app.font(13, heavy=True),
        anchor="w",
    ).pack(anchor="w")

    app.canvas_wrap = tk.Frame(
        preview_body,
        bg=app.theme["canvas"],
        relief=tk.SUNKEN,
        bd=2,
        highlightthickness=0,
    )
    # Minimum size; the preview grows to fill the card (packed last, below).
    app.canvas_wrap.configure(width=300, height=300)
    app.canvas_wrap.pack_propagate(False)

    app.canvas = tk.Canvas(
        app.canvas_wrap,
        width=400,
        height=400,
        bg="#000000",
        bd=0,
        highlightthickness=0,
    )
    app.canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
    app.canvas.bind("<Configure>", app._on_preview_resize)

    # Buttons and hint are packed at the bottom first, so they always stay
    # visible and the preview takes whatever height is left.
    preview_buttons = tk.Frame(preview_body, bg=app.theme["panel"])
    preview_buttons.pack(side=tk.BOTTOM, anchor="center", pady=(8, 0))

    tk.Label(
        preview_body,
        text="Live preview updates automatically while you tweak controls.",
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        font=app.font(10),
    ).pack(side=tk.BOTTOM, anchor="w", pady=(10, 0))

    app.canvas_wrap.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

    small_button = app._small_button_style()
    app.fullsize_preview_button = tk.Button(
        preview_buttons,
        text="Full Size Preview",
        command=app.open_fullsize_preview,
        **small_button
    )
    app.fullsize_preview_button.pack(side=tk.LEFT, padx=(0, 6))

    app.compare_button = tk.Button(
        preview_buttons,
        text="Hold to Compare (C)",
        **small_button
    )
    app.compare_button.bind("<ButtonPress-1>", app.show_original)
    app.compare_button.bind("<ButtonRelease-1>", app.show_result)
    app.compare_button.pack(side=tk.LEFT)

    app.split_button = tk.Button(preview_buttons, command=app.toggle_split_view, **small_button)
    app._style_split_button()
    app.split_button.pack(side=tk.LEFT, padx=(6, 0))
    app.canvas.bind("<ButtonPress-1>", app._on_canvas_press)
    app.canvas.bind("<B1-Motion>", app._on_canvas_drag)
    app.canvas.bind("<ButtonRelease-1>", app._on_canvas_release)
    app.canvas.bind("<Motion>", app._draw_brush_cursor)
    app.canvas.bind("<Leave>", lambda _event: app._draw_brush_cursor())

    # Drop files on the preview (optional tkinterdnd2 library).
    app._enable_drop_target([app.canvas, app.canvas_wrap, preview_body])


def build_control_sidebar(app):
    app.sidebar_frame = tk.Frame(app.app_shell, bg=app.theme["bg"])
    app.sidebar_frame.grid(row=1, column=1, sticky="nsew")
    app.sidebar_frame.grid_rowconfigure(0, weight=1)
    app.sidebar_frame.grid_columnconfigure(0, weight=1)

    app.controls_notebook = ttk.Notebook(app.sidebar_frame, style="Weird.TNotebook")
    app.controls_notebook.grid(row=0, column=0, sticky="nsew")

    app.edit_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.glitch_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.distort_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.style_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.mask_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.finish_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.crop_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.animate_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.intensity_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.palette_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])
    app.batch_tab = tk.Frame(app.controls_notebook, bg=app.theme["bg"])

    app.controls_notebook.add(app.edit_tab, text="Adjust")
    app.controls_notebook.add(app.glitch_tab, text="Glitch")
    app.controls_notebook.add(app.distort_tab, text="Distort")
    app.controls_notebook.add(app.style_tab, text="Style")
    app.controls_notebook.add(app.finish_tab, text="Finish")
    app.controls_notebook.add(app.mask_tab, text="Mask")
    app.controls_notebook.add(app.crop_tab, text="Crop")
    app.controls_notebook.add(app.animate_tab, text="Animate")
    app.controls_notebook.add(app.intensity_tab, text="Intensity")
    app.controls_notebook.add(app.palette_tab, text="Palette")
    app.controls_notebook.add(app.batch_tab, text="Batch")

    # Each tab scrolls, so cards never get cut off on small windows.
    app._scroll_canvases = set()
    for name in ("edit", "glitch", "distort", "style", "finish", "mask", "crop", "animate", "intensity", "palette", "batch"):
        setattr(app, f"{name}_body", build_scroll_body(app, getattr(app, f"{name}_tab")))

    build_adjust_tab(app)
    build_glitch_tab(app)
    build_distort_tab(app)
    build_style_tab(app)
    build_finish_tab(app)
    build_mask_tab(app)
    build_crop_tab(app)
    build_animation_tab(app)
    build_intensity_tab(app)
    build_palette_tab(app)
    build_batch_tab(app)
    app._sync_media_tabs()


def build_scroll_body(app, tab):
    """
    Fill a notebook tab with a vertically scrolling area and return the frame
    that cards go into. The scrollbar only shows when the content is too tall.
    """
    canvas = tk.Canvas(tab, bg=app.theme["bg"], highlightthickness=0, bd=0)
    scrollbar = tk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)
    body = tk.Frame(canvas, bg=app.theme["bg"])
    window = canvas.create_window((0, 0), window=body, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def refresh(_event=None):
        canvas.configure(scrollregion=(0, 0, body.winfo_reqwidth(), body.winfo_reqheight()))
        if body.winfo_reqheight() > canvas.winfo_height() > 1:
            if not scrollbar.winfo_ismapped():
                scrollbar.pack(side=tk.RIGHT, fill=tk.Y, before=canvas)
        elif scrollbar.winfo_ismapped():
            scrollbar.pack_forget()
            canvas.yview_moveto(0)

    def fit_width(event):
        canvas.itemconfigure(window, width=event.width)
        refresh()

    body.bind("<Configure>", refresh)
    canvas.bind("<Configure>", fit_width)
    app._scroll_canvases.add(canvas)
    return body

def build_adjust_tab(app):
    app.edit_body.grid_columnconfigure(0, weight=1)
    app.edit_body.grid_columnconfigure(1, weight=1)

    app.pixelate_frame, pixelate_body = app._create_card(app.edit_body, "Pixelate")
    app.pixelate_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
    app.jitter_slider = app._create_compact_slider(pixelate_body, "Row Jitter", 0, 100, app.update_effects, initial=0)
    app.block_slider = app._create_compact_slider(pixelate_body, "Block Shift", 0, 100, app.update_effects, initial=0)
    app.sort_slider = app._create_compact_slider(pixelate_body, "Pixel Sort", 0, 100, app.update_effects, initial=0)
    app.pixel_slider = app._create_compact_slider(
        pixelate_body,
        "Pixelate",
        1.0,
        0.01,
        app.update_effects,
        resolution=0.01,
        initial=1.0,
        formatter=lambda value: f"{float(value):.2f}"
    )

    app.colorize_frame, colorize_body = app._create_card(app.edit_body, "Colorize")
    app.colorize_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
    app.hue_slider = app._create_compact_slider(colorize_body, "Hue Shift", -180, 180, app.update_colorize, initial=0)
    app.saturation_slider = app._create_compact_slider(
        colorize_body,
        "Saturation",
        0.0,
        2.0,
        app.update_colorize,
        resolution=0.1,
        initial=1.0,
        formatter=lambda value: f"{float(value):.1f}"
    )
    app.contrast_slider = app._create_compact_slider(
        colorize_body,
        "Contrast",
        0.5,
        2.0,
        app.update_colorize,
        resolution=0.1,
        initial=1.0,
        formatter=lambda value: f"{float(value):.1f}"
    )
    app.invert_button = tk.Checkbutton(
        colorize_body,
        text="Invert Colors",
        variable=app.invert_state,
        command=app.toggle_invert,
        bg=app.theme["panel"],
        fg=app.theme["text"],
        activebackground=app.theme["panel"],
        activeforeground=app.theme["text"],
        selectcolor=app.theme["field"],
        highlightthickness=0,
        bd=0,
        anchor="w"
    )
    app.invert_button.pack(fill=tk.X, pady=(4, 0))

    app.randomize_frame, randomize_body = app._create_card(app.edit_body, "Looks & Randomize")
    app.randomize_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
    app.looks_var = tk.StringVar(value=LOOKS_PROMPT)
    app.looks_menu = tk.OptionMenu(randomize_body, app.looks_var, *looks.LOOKS, command=app.apply_look)
    app._style_option_menu(app.looks_menu)
    app.looks_menu.pack(fill=tk.X, pady=(0, 6))
    app.randomize_button = tk.Button(
        randomize_body,
        text="Randomize Effects",
        command=app.randomize_effects,
        **app._button_style(app.theme["accent_soft"] if app.theme.get("flat") else app.theme["button"])
    )
    app.randomize_button.pack(fill=tk.X)
    tk.Label(randomize_body, text="Click a control's name to lock it.", fg=app.theme["muted"],
             bg=app.theme["panel"], anchor="w", font=app.font(8)).pack(fill=tk.X, pady=(2, 0))
    app.reroll_seed_button = tk.Button(
        randomize_body,
        text="New Glitch Seed",
        command=app.reroll_glitch_seed,
        **app._button_style(app.theme["button_alt"])
    )
    app.reroll_seed_button.pack(fill=tk.X, pady=(6, 0))
    app.random_pixel_slider = app._create_compact_slider(
        randomize_body,
        "Random Pixels",
        0.0,
        1.0,
        app.update_random_pixels,
        resolution=0.01,
        initial=0.0,
        formatter=lambda value: f"{float(value):.2f}"
    )
    app.randomize_settings_inline = tk.Button(
        randomize_body,
        text="Choose Randomized Controls",
        command=app.open_randomize_settings,
        **app._button_style(app.theme["button_alt"])
    )
    app.randomize_settings_inline.pack(fill=tk.X, pady=(6, 0))

    preset_row = tk.Frame(randomize_body, bg=app.theme["panel"])
    preset_row.pack(fill=tk.X, pady=(6, 0))
    preset_row.grid_columnconfigure(0, weight=1, uniform="preset")
    preset_row.grid_columnconfigure(1, weight=1, uniform="preset")
    app.save_preset_button = tk.Button(
        preset_row,
        text="Save Preset",
        command=app.save_preset,
        **app._button_style(app.theme["button"])
    )
    app.save_preset_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
    app.load_preset_button = tk.Button(
        preset_row,
        text="Load Preset",
        command=app.load_preset,
        **app._button_style(app.theme["button"])
    )
    app.load_preset_button.grid(row=0, column=1, sticky="ew", padx=(3, 0))

    app.confuser_frame, confuser_body = app._create_card(app.edit_body, "Confuser")
    app.confuser_frame.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
    app.blur_slider = app._create_compact_slider(confuser_body, "Blur", 0, 10, app.update_confuser, initial=0)
    app.color_reducer_slider = app._create_compact_slider(confuser_body, "Color Reducer", 2, 256, app.update_confuser, initial=256)
    app.legacy_color_slider = app._create_compact_slider(confuser_body, "Color Collapse", 2, 256, app.update_confuser, initial=256)

    app.blend_frame, blend_body = app._create_card(app.edit_body, "Blend")
    app.blend_frame.grid(row=2, column=0, columnspan=2, sticky="nsew")
    app.upload_blend_button = tk.Button(
        blend_body,
        text="Upload Blend Image",
        command=app.upload_blend_image,
        **app._button_style(app.theme["button"])
    )
    app.upload_blend_button.pack(fill=tk.X)
    tk.Label(
        blend_body,
        textvariable=app.blend_filename_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w"
    ).pack(fill=tk.X, pady=(6, 2))
    app.blend_slider = app._create_compact_slider(
        blend_body,
        "Blend Factor",
        0.0,
        1.0,
        app.update_blend,
        resolution=0.01,
        initial=0.0,
        formatter=lambda value: f"{float(value):.2f}"
    )


def build_glitch_tab(app):
    app.glitch_body.grid_columnconfigure(0, weight=1)
    app.glitch_body.grid_columnconfigure(1, weight=1)

    app.bending_frame, bending_body = app._create_card(app.glitch_body, "Bending")
    app.bending_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
    tk.Label(bending_body, text="Mode", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    app.bend_mode_menu = tk.OptionMenu(
        bending_body,
        app.bend_mode_var,
        "Byte Shift",
        "Byte Swap",
        "Repeat Burst",
        command=app.update_bending,
    )
    app._style_option_menu(app.bend_mode_menu)
    app.bend_mode_menu.pack(fill=tk.X, pady=(4, 8))
    app.bend_slider = app._create_compact_slider(
        bending_body,
        "Corruption",
        0,
        100,
        app.update_bending,
        initial=0,
    )

    app.datamosh_frame, datamosh_body = app._create_card(app.glitch_body, "Data Moshing")
    app.datamosh_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
    tk.Label(datamosh_body, text="Mode", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    app.datamosh_mode_menu = tk.OptionMenu(
        datamosh_body,
        app.datamosh_mode_var,
        "AVI Style",
        "P-Frame Smear",
        "Block Echo",
        "Reverse",
        command=app.update_datamosh,
    )
    app._style_option_menu(app.datamosh_mode_menu)
    app.datamosh_mode_menu.pack(fill=tk.X, pady=(4, 8))
    app.datamosh_slider = app._create_compact_slider(
        datamosh_body,
        "Intensity",
        0,
        100,
        app.update_datamosh,
        initial=0,
    )

    build_retro_card(app)

    app.converter_frame, converter_body = app._create_card(app.glitch_body, "Image Converter")
    app.converter_frame.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(0, 8))
    tk.Label(converter_body, text="Convert To", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    app.convert_format_menu = tk.OptionMenu(
        converter_body,
        app.convert_format_var,
        *export_helpers.CONVERT_FORMATS,
    )
    app._style_option_menu(app.convert_format_menu)
    app.convert_format_menu.pack(fill=tk.X, pady=(4, 8))
    app.convert_button = tk.Button(
        converter_body,
        text="Convert Image",
        command=app.convert_image_format,
        **app._button_style(app.theme["button_alt"])
    )
    app.convert_button.pack(fill=tk.X)
    tk.Label(
        converter_body,
        textvariable=app.convert_status_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
        justify=tk.LEFT,
        wraplength=320,
    ).pack(fill=tk.X, pady=(8, 0))

    app.manual_blend_frame, manual_blend_body = app._create_card(app.glitch_body, "Databend Editor")
    app.manual_blend_frame.grid(row=3, column=0, columnspan=2, sticky="nsew")
    app.manual_blend_button = tk.Button(
        manual_blend_body,
        text="Open Databend Editor",
        command=app.open_manual_blend_editor,
        **app._button_style(app.theme["button_alt"])
    )
    app.manual_blend_button.pack(fill=tk.X)
    app.manual_blend_clear_button = tk.Button(
        manual_blend_body,
        text="Disable Databend",
        command=app.disable_manual_blending,
        **app._button_style(app.theme["button"])
    )
    app.manual_blend_clear_button.pack(fill=tk.X, pady=(6, 0))
    tk.Label(
        manual_blend_body,
        textvariable=app.manual_blend_status_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
        justify=tk.LEFT,
        wraplength=320,
    ).pack(fill=tk.X, pady=(8, 0))


def build_retro_card(app):
    app.retro_frame, retro_body = app._create_card(app.glitch_body, "Retro FX")
    app.retro_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, retro_body)

    app.dither_mode_menu = _option_menu(app, left, "Dither", app.dither_mode_var, effects.DITHER_MODES)
    app.dither_levels_slider = app._create_compact_slider(left, "Dither Levels", 2, 6, app.update_effects, initial=2)
    app.dither_size_slider = app._create_compact_slider(left, "Dot Size", 1, 8, app.update_effects, initial=1)

    app.channel_swap_menu = _option_menu(app, right, "Channel Swap", app.channel_swap_var, effects.CHANNEL_SWAPS)
    app.vhs_slider = app._create_compact_slider(right, "VHS Tracking", 0, 100, app.update_effects, initial=0)


def _two_columns(app, body):
    body.grid_columnconfigure(0, weight=1, uniform="cols")
    body.grid_columnconfigure(1, weight=1, uniform="cols")
    left = tk.Frame(body, bg=app.theme["panel"])
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    right = tk.Frame(body, bg=app.theme["panel"])
    right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
    return left, right


def _option_menu(app, parent, label, variable, options):
    tk.Label(parent, text=label, fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    menu = tk.OptionMenu(parent, variable, *options, command=app.update_effects)
    app._style_option_menu(menu)
    menu.pack(fill=tk.X, pady=(4, 8))
    return menu


def build_distort_tab(app):
    app.distort_body.grid_columnconfigure(0, weight=1)
    slider = app._create_compact_slider
    update = app.update_effects

    warp_card, warp_body = app._create_card(app.distort_body, "Warp", "Bend, slice and mirror the image.")
    warp_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, warp_body)
    _option_menu(app, left, "Wave Mode", app.wave_mode_var, effects.WAVE_MODES)
    app.wave_slider = slider(left, "Wave", 0, 100, update, initial=0)
    app.wave_length_slider = slider(left, "Wave Length", 4, 200, update, initial=40)
    _option_menu(app, right, "Mirror", app.mirror_mode_var, effects.MIRROR_MODES)

    smear_card, smear_body = app._create_card(app.distort_body, "Smear & Shuffle")
    smear_card.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, smear_body)
    _option_menu(app, left, "Drag Direction", app.drag_dir_var, effects.DRAG_DIRECTIONS)
    app.drag_slider = slider(left, "Pixel Drag", 0, 100, update, initial=0)
    _option_menu(app, right, "Tile Mode", app.tile_mode_var, effects.TILE_MODES)
    app.tile_slider = slider(right, "Tile Shuffle", 0, 100, update, initial=0)
    app.tile_size_slider = slider(right, "Tile Size", 8, 160, update, initial=40)

    damage_card, damage_body = app._create_card(app.distort_body, "Digital Damage")
    damage_card.grid(row=2, column=0, sticky="nsew")
    left, right = _two_columns(app, damage_body)
    app.jpeg_loss_slider = slider(left, "JPEG Generation Loss", 0, 100, update, initial=0)
    app.bit_crush_slider = slider(left, "Bit Crush", 0, 7, update, initial=0)
    _option_menu(app, left, "XOR", app.xor_mode_var, effects.XOR_MODES)
    app.interlace_slider = slider(right, "Interlace", 0, 100, update, initial=0)
    app.interlace_size_slider = slider(right, "Line Size", 1, 8, update, initial=2)

    sort_card, sort_body = app._create_card(
        app.distort_body, "Pixel Sort Pro",
        "Sorts runs of pixels whose value is between the thresholds. "
        "Angle: 0 = left to right, 90 = top to bottom, 180 = right to left.",
    )
    sort_card.grid(row=3, column=0, sticky="nsew", pady=(8, 0))
    left, right = _two_columns(app, sort_body)
    _option_menu(app, left, "Sort By", app.psort_mode_var, effects.SORT_BY)
    app.psort_angle_slider = slider(left, "Angle", 0, 359, update, initial=0)
    app.psort_span_slider = slider(left, "Max Span (0 = no limit)", 0, 500, update, initial=0)
    app.psort_low_slider = slider(right, "Low Threshold", 0, 255, update, initial=60)
    app.psort_high_slider = slider(right, "High Threshold", 0, 255, update, initial=200)


def build_style_tab(app):
    app.style_body.grid_columnconfigure(0, weight=1)
    slider = app._create_compact_slider
    update = app.update_effects

    color_card, color_body = app._create_card(app.style_body, "Color Looks",
                                              "Recolor by brightness, or snap to a retro palette.")
    color_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, color_body)
    _option_menu(app, left, "Gradient Map", app.gmap_mode_var, list(effects.GRADIENTS))
    app.gmap_slider = slider(left, "Gradient Amount", 0, 100, update, initial=100)
    _option_menu(app, right, "Palette Map", app.palette_map_var, list(effects.PALETTES))

    print_card, print_body = app._create_card(app.style_body, "Print & Text")
    print_card.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, print_body)
    _option_menu(app, left, "Halftone Ink", app.halftone_mode_var, effects.HALFTONE_MODES)
    app.halftone_slider = slider(left, "Halftone Dot Size (0 = off)", 0, 30, update, initial=0)
    _option_menu(app, right, "ASCII Color", app.ascii_mode_var, effects.ASCII_MODES)
    app.ascii_slider = slider(right, "ASCII Cell Size (0 = off)", 0, 24, update, initial=0)

    film_card, film_body = app._create_card(app.style_body, "Glow & Film")
    film_card.grid(row=2, column=0, sticky="nsew")
    left, right = _two_columns(app, film_body)
    app.neon_slider = slider(left, "Neon Edges", 0, 100, update, initial=0)
    app.grain_slider = slider(right, "Film Grain", 0, 100, update, initial=0)
    app.leak_slider = slider(right, "Light Leak", 0, 100, update, initial=0)


def _check(app, parent, text, variable, command):
    panel, fg = app.theme["panel"], app.theme["text"]
    box = tk.Checkbutton(parent, text=text, variable=variable, command=command, bg=panel, fg=fg,
                         activebackground=panel, activeforeground=fg, selectcolor=app.theme["field"], anchor="w")
    box.pack(fill=tk.X)
    return box


def _button_row(app, parent, buttons):
    row = tk.Frame(parent, bg=app.theme["panel"])
    row.pack(fill=tk.X, pady=(0, 8))
    style = dict(app._small_button_style(), padx=8)
    for index, (text, command) in enumerate(buttons):
        tk.Button(row, text=text, command=command, **style).pack(side=tk.LEFT, padx=(0 if index == 0 else 4, 0))
    return row


def build_mask_tab(app):
    app.mask_body.grid_columnconfigure(0, weight=1)
    slider = app._create_compact_slider
    refresh = app.update_effects
    shape = lambda kind, side=None: (lambda: mask_helpers.apply_shape(app, kind, side))

    mask_card, mask_body = app._create_card(
        app.mask_body, "Mask",
        "Choose where the effects show: painted (white) areas get the effects, the rest stays original.",
    )
    mask_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, mask_body)
    _check(app, left, "Use Mask", app.mask_enabled_var, refresh)
    _check(app, left, "Invert Mask", app.mask_invert_var, refresh)
    _check(app, left, "Show Mask on Preview", app.mask_show_var, app.update_mask_view)
    _button_row(app, right, [("Fill", shape("fill")), ("Clear", shape("clear"))])

    steps_card, steps_body = app._create_card(
        app.mask_body, "Mask Applies To",
        "Leave this off and the mask covers every effect. Turn it on to mask only the effects "
        "you tick: the rest show everywhere (so do the Blend image, manual databending and Save Style).",
    )
    steps_card.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
    _check(app, steps_body, "Only these effects", app.mask_only_var, refresh)
    app.mask_steps_list = tk.Frame(steps_body, bg=app.theme["panel"])
    app.mask_steps_list.pack(fill=tk.X, pady=(4, 0))
    app._mask_steps_signature = None
    app.refresh_mask_steps_list()

    brush_card, brush_body = app._create_card(app.mask_body, "Brush",
                                              "Turn on Paint, then drag on the preview.")
    brush_card.grid(row=2, column=0, sticky="nsew", pady=(0, 8))
    left, right = _two_columns(app, brush_body)
    app.paint_button = tk.Button(left, command=app.toggle_mask_painting, **app._small_button_style())
    app.paint_button.pack(anchor="w", pady=(0, 8))
    app._style_paint_button()
    tk.Label(left, text="Tool", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    tool_menu = tk.OptionMenu(left, app.mask_tool_var, *mask_helpers.TOOLS)
    app._style_option_menu(tool_menu)
    tool_menu.pack(fill=tk.X, pady=(4, 8))
    app.mask_size_slider = slider(right, "Brush Size", 2, 300, None, initial=40)
    app.mask_softness_slider = slider(right, "Softness", 0, 100, lambda _v: mask_helpers.refresh_from_brightness(app),
                                      initial=50)

    shape_card, shape_body = app._create_card(
        app.mask_body, "Quick Shapes",
        "Each shape replaces the mask. Softness above also softens Circle and Brightness.",
    )
    shape_card.grid(row=3, column=0, sticky="nsew")
    tk.Label(shape_body, text="Gradient (effects strongest at)", fg=app.theme["text"], bg=app.theme["panel"],
             anchor="w").pack(fill=tk.X, pady=(0, 4))
    _button_row(app, shape_body, [(side, shape("gradient", side)) for side in mask_helpers.GRADIENTS])
    _button_row(app, shape_body, [("Circle (center)", shape("circle"))])
    app.mask_threshold_slider = slider(shape_body, "Brightness Threshold", 0, 255,
                                       lambda _v: mask_helpers.refresh_from_brightness(app), initial=128)
    _button_row(app, shape_body, [("Bright Areas", shape("brightness"))])


def build_finish_tab(app):
    app.finish_body.grid_columnconfigure(0, weight=1)

    order_card, order_body = app._create_card(
        app.finish_body, "Effect Order",
        "Effects run top to bottom. Only effects that are switched on are listed; "
        "CRT Finish always comes last.",
    )
    order_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
    app.effect_order_list = tk.Frame(order_body, bg=app.theme["panel"])
    app.effect_order_list.pack(fill=tk.X)
    app.reset_order_button = tk.Button(order_body, text="Reset Order", command=app.reset_effect_order,
                                       **app._small_button_style())
    app.reset_order_button.pack(anchor="w", pady=(8, 0))

    app.crt_frame, crt_body = app._create_card(app.finish_body, "CRT Finish")
    app.crt_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 8))

    crt_grid = tk.Frame(crt_body, bg=app.theme["panel"])
    crt_grid.pack(fill=tk.X)
    crt_grid.grid_columnconfigure(0, weight=1)
    crt_grid.grid_columnconfigure(1, weight=1)

    crt_left = tk.Frame(crt_grid, bg=app.theme["panel"])
    crt_left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    crt_right = tk.Frame(crt_grid, bg=app.theme["panel"])
    crt_right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

    app.curvature_slider = app._create_compact_slider(crt_left, "Curvature", 0, 100, app.update_crt, initial=0)
    app.glow_slider = app._create_compact_slider(crt_left, "Glow", 0, 100, app.update_crt, initial=0)
    app.rgb_shift_slider = app._create_compact_slider(crt_left, "RGB Shift", 0, 20, app.update_crt, initial=0)
    app.vignette_slider = app._create_compact_slider(crt_left, "Vignette", 0, 100, app.update_crt, initial=0)

    app.distortion_slider = app._create_compact_slider(crt_right, "Distortion", 0, 100, app.update_crt, initial=0)
    app.noise_slider = app._create_compact_slider(crt_right, "Noise", 0, 100, app.update_crt, initial=0)
    app.scanline_slider = app._create_compact_slider(crt_right, "Scanlines", 0, 100, app.update_crt, initial=0)

    app.export_frame, export_body = app._create_card(app.finish_body, "Export")
    app.export_frame.grid(row=2, column=0, sticky="nsew")
    app.refresh_effect_order_list()
    tk.Label(export_body, text="Save Style", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    app.export_compression_menu = tk.OptionMenu(
        export_body,
        app.export_compression_var,
        "No Compression",
        "Soft CCD",
        "Compact Camera",
        "Memory Saver",
        "Harsh Artifacts",
        command=app.update_export_compression
    )
    app._style_option_menu(app.export_compression_menu)
    app.export_compression_menu.pack(fill=tk.X, pady=(4, 8))

    tk.Label(
        export_body, text="Export Size (pixel-perfect, images and animations)",
        fg=app.theme["text"], bg=app.theme["panel"], anchor="w",
    ).pack(fill=tk.X)
    app.export_scale_menu = tk.OptionMenu(export_body, app.export_scale_var, *export_helpers.EXPORT_SCALES)
    app._style_option_menu(app.export_scale_menu)
    app.export_scale_menu.pack(fill=tk.X, pady=(4, 8))

    tk.Label(export_body, text="Save Folder", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(fill=tk.X)
    folder_row = tk.Frame(export_body, bg=app.theme["panel"])
    folder_row.pack(fill=tk.X, pady=(4, 0))
    app.folder_entry = tk.Entry(folder_row, textvariable=app.folder_path, **app._entry_style())
    app.folder_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
    app.browse_button = tk.Button(
        folder_row,
        text="Browse",
        command=app.select_folder,
        **app._button_style(app.theme["button_alt"])
    )
    app.browse_button.pack(side=tk.LEFT, padx=(8, 0))

    button_row = tk.Frame(export_body, bg=app.theme["panel"])
    button_row.pack(fill=tk.X, pady=(10, 0))
    app.save_png_button = tk.Button(
        button_row,
        text="Save As",
        command=app.save_as,
        **app._button_style(app.theme["button"])
    )
    app.save_png_button.pack(side=tk.LEFT)
    app.before_after_button = tk.Button(
        button_row,
        text="Save Before/After",
        command=app.save_before_after,
        **app._button_style(app.theme["button"])
    )
    app.before_after_button.pack(side=tk.LEFT, padx=(8, 0))
    app.video_preview_button = tk.Button(
        button_row,
        text="See Video Preview",
        command=app.open_video_preview_window,
        **app._button_style(app.theme["button_alt"])
    )
    app.video_preview_button.pack(side=tk.LEFT, padx=(8, 0))
    tk.Label(
        export_body,
        text="Compression affects preview and final export.",
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w"
    ).pack(fill=tk.X, pady=(8, 0))
    app._update_video_action_buttons()


def build_crop_tab(app):
    app.crop_body.grid_columnconfigure(0, weight=1)
    app.crop_frame, crop_body = app._create_card(app.crop_body, "Crop & Aspect")
    app.crop_frame.grid(row=0, column=0, sticky="nsew")

    crop_grid = tk.Frame(crop_body, bg=app.theme["panel"])
    crop_grid.pack(fill=tk.X)
    crop_grid.grid_columnconfigure(0, weight=1)
    crop_grid.grid_columnconfigure(1, weight=1)

    app.crop_left_slider, app.crop_left_entry = app._create_crop_control(crop_grid, 0, 0, "left", "Left")
    app.crop_right_slider, app.crop_right_entry = app._create_crop_control(crop_grid, 0, 1, "right", "Right")
    app.crop_top_slider, app.crop_top_entry = app._create_crop_control(crop_grid, 1, 0, "top", "Top")
    app.crop_bottom_slider, app.crop_bottom_entry = app._create_crop_control(crop_grid, 1, 1, "bottom", "Bottom")

    footer = tk.Frame(crop_body, bg=app.theme["panel"])
    footer.pack(fill=tk.X, pady=(8, 0))
    footer.grid_columnconfigure(0, weight=1)
    footer.grid_columnconfigure(1, weight=0)

    app.crop_size_label = tk.Label(
        footer,
        textvariable=app.crop_size_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w"
    )
    app.crop_size_label.grid(row=0, column=0, sticky="w")

    preset_row = tk.Frame(footer, bg=app.theme["panel"])
    preset_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    preset_row.grid_columnconfigure(1, weight=1)
    tk.Label(preset_row, text="Preset", fg=app.theme["text"], bg=app.theme["panel"]).grid(row=0, column=0, sticky="w", padx=(0, 8))
    app.crop_preset_menu = tk.OptionMenu(
        preset_row,
        app.crop_preset_var,
        "Free",
        "1:1",
        "3:2",
        "4:5",
        "16:9",
        "9:16",
        "21:9",
        command=app.apply_crop_preset
    )
    app._style_option_menu(app.crop_preset_menu)
    app.crop_preset_menu.grid(row=0, column=1, sticky="ew")

    app.reset_crop_button = tk.Button(
        crop_body,
        text="Reset Crop",
        command=app.reset_crop,
        **app._button_style(app.theme["button_alt"])
    )
    app.reset_crop_button.pack(fill=tk.X, pady=(10, 0))


def build_animation_tab(app):
    app.animate_body.grid_columnconfigure(0, weight=1)
    app.animation_frame, animation_body = app._create_card(app.animate_body, "Animation Frames")
    app.animation_frame.grid(row=0, column=0, sticky="nsew")

    app.animation_button_row = tk.Frame(animation_body, bg=app.theme["panel"])
    app.animation_button_row.pack(fill=tk.X)
    app.add_frame_button = tk.Button(
        app.animation_button_row,
        text="Add Frame",
        command=app.add_animation_frame,
        **app._button_style(app.theme["button"])
    )
    app.add_frame_button.pack(side=tk.LEFT)

    app.delete_frame_button = tk.Button(
        app.animation_button_row,
        text="Delete Last",
        command=app.delete_last_animation_frame,
        **app._button_style(app.theme["button_alt"])
    )
    app.delete_frame_button.pack(side=tk.LEFT, padx=(8, 0))

    app.export_animation_button = tk.Button(
        app.animation_button_row,
        text="Export",
        command=app.open_animation_export_modal,
        **app._button_style(app.theme["accent_soft"])
    )
    app.export_animation_button.pack(side=tk.RIGHT)

    app.animation_status_label = tk.Label(
        animation_body,
        textvariable=app.animation_status_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
        justify=tk.LEFT
    )
    app.animation_status_label.pack(fill=tk.X, pady=(8, 6))

    app.animation_preview_inner = tk.Frame(
        animation_body,
        bg=app.theme["panel_soft"],
        highlightbackground=app.theme["border"],
        highlightthickness=1,
        bd=0
    )
    app.animation_preview_inner.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        animation_body,
        text="The panel shows the latest frames so the layout stays compact.",
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w"
    ).pack(fill=tk.X, pady=(8, 0))

    build_glitch_loop_card(app)


def build_glitch_loop_card(app):
    loop_card, loop_body = app._create_card(
        app.animate_body, "Glitch Loop",
        "Render the current look many times, with a new glitch pattern and/or some motion "
        "in each frame. Export it as a looping GIF, MP4 or WebP.",
    )
    loop_card.grid(row=1, column=0, sticky="nsew", pady=(12, 0))

    row = tk.Frame(loop_body, bg=app.theme["panel"])
    row.pack(fill=tk.X)
    tk.Label(row, text="Frames", fg=app.theme["text"], bg=app.theme["panel"]).pack(side=tk.LEFT)
    tk.Spinbox(
        row,
        from_=LOOP_FRAME_RANGE[0],
        to=LOOP_FRAME_RANGE[1],
        textvariable=app.loop_frames_var,
        width=5,
        buttonbackground=app.theme["button"],
        **app._entry_style()
    ).pack(side=tk.LEFT, padx=(8, 0))
    tk.Button(
        row,
        text="Generate Loop",
        command=app.generate_glitch_loop,
        **app._button_style(app.theme["accent_soft"])
    ).pack(side=tk.RIGHT)

    motion_row = tk.Frame(loop_body, bg=app.theme["panel"])
    motion_row.pack(fill=tk.X, pady=(8, 0))
    tk.Label(motion_row, text="Motion", fg=app.theme["text"], bg=app.theme["panel"]).pack(side=tk.LEFT)
    motion_menu = tk.OptionMenu(motion_row, app.loop_motion_var, *LOOP_MOTIONS)
    app._style_option_menu(motion_menu)
    motion_menu.pack(side=tk.LEFT, padx=(8, 0))
    tk.Checkbutton(
        motion_row,
        text="New glitch each frame",
        variable=app.loop_new_seed_var,
        bg=app.theme["panel"],
        fg=app.theme["text"],
        activebackground=app.theme["panel"],
        activeforeground=app.theme["text"],
        selectcolor=app.theme["field"],
    ).pack(side=tk.RIGHT)


def build_intensity_tab(app):
    app.intensity_body.grid_columnconfigure(0, weight=1)
    app.intensity_frame, intensity_body = app._create_card(app.intensity_body, "Frame Intensity", app.video_status_var)
    app.intensity_frame.grid(row=0, column=0, sticky="nsew")

    app.intensity_scroll_wrap = tk.Frame(
        intensity_body,
        bg=app.theme["panel_soft"],
        highlightbackground=app.theme["border"],
        highlightthickness=1,
        bd=0,
    )
    app.intensity_scroll_wrap.pack(fill=tk.BOTH, expand=True)

    app.intensity_canvas = tk.Canvas(
        app.intensity_scroll_wrap,
        bg=app.theme["panel_soft"],
        highlightthickness=0,
        bd=0,
        relief=tk.FLAT,
    )
    app.intensity_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    app.intensity_scrollbar = tk.Scrollbar(
        app.intensity_scroll_wrap,
        orient=tk.VERTICAL,
        command=app.intensity_canvas.yview,
    )
    app.intensity_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    app.intensity_canvas.configure(yscrollcommand=app.intensity_scrollbar.set)

    app.intensity_inner = tk.Frame(app.intensity_canvas, bg=app.theme["panel_soft"])
    app.intensity_window_id = app.intensity_canvas.create_window((0, 0), window=app.intensity_inner, anchor="nw")

    app.intensity_inner.bind(
        "<Configure>",
        lambda _event: app.intensity_canvas.configure(scrollregion=app.intensity_canvas.bbox("all")),
    )
    app.intensity_canvas.bind(
        "<Configure>",
        lambda event: app.intensity_canvas.itemconfigure(app.intensity_window_id, width=event.width),
    )

    tk.Label(
        intensity_body,
        text="Each active effect can vary over time for video frames.",
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
    ).pack(fill=tk.X, pady=(8, 0))

    app._refresh_video_intensity_controls(force=True)


def build_palette_tab(app):
    app.palette_body.grid_columnconfigure(0, weight=1)
    app.palette_frame, palette_body = app._create_card(app.palette_body, "Palette", app.palette_status_var)
    app.palette_frame.grid(row=0, column=0, sticky="nsew")

    app.palette_count_slider = app._create_compact_slider(
        palette_body,
        "Color Count",
        2,
        24,
        app.update_palette_count,
        initial=8,
    )

    format_row = tk.Frame(palette_body, bg=app.theme["panel"])
    format_row.pack(fill=tk.X, pady=(0, 6))
    tk.Label(format_row, text="Format", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(anchor="w")
    app.palette_format_menu = tk.OptionMenu(
        format_row,
        app.palette_format_var,
        "PNG Image (1x)",
        "PNG Image (8x)",
        "PNG Image (32x)",
        "PAL File (JASC)",
        "Photoshop ASE",
        "Paint.net TXT",
        "GIMP GPL",
        "HEX File",
    )
    app._style_option_menu(app.palette_format_menu)
    app.palette_format_menu.pack(fill=tk.X, pady=(4, 0))

    sort_row = tk.Frame(palette_body, bg=app.theme["panel"])
    sort_row.pack(fill=tk.X, pady=(0, 8))
    tk.Label(sort_row, text="Sort Colors", fg=app.theme["text"], bg=app.theme["panel"], anchor="w").pack(anchor="w")
    app.palette_sort_menu = tk.OptionMenu(
        sort_row,
        app.palette_sort_var,
        "Frequency",
        "Hue",
        "Brightness",
        command=app.update_palette_display,
    )
    app._style_option_menu(app.palette_sort_menu)
    app.palette_sort_menu.pack(fill=tk.X, pady=(4, 0))

    app.extract_palette_button = tk.Button(
        palette_body,
        text="Extract Palette",
        command=app.extract_palette_from_preview,
        **app._button_style(app.theme["accent_soft"])
    )
    app.extract_palette_button.pack(fill=tk.X, pady=(0, 6))

    app.save_palette_button = tk.Button(
        palette_body,
        text="Save Palette As",
        command=app.save_palette_as,
        **app._button_style(app.theme["button_alt"])
    )
    app.save_palette_button.pack(fill=tk.X, pady=(0, 10))

    preview_label = tk.Label(
        palette_body,
        text="Preview (click a swatch to copy HEX)",
        fg=app.theme["text"],
        bg=app.theme["panel"],
        anchor="w"
    )
    preview_label.pack(fill=tk.X)

    app.palette_preview_inner = tk.Frame(
        palette_body,
        bg=app.theme["panel_soft"],
        highlightbackground=app.theme["panel_soft"],
        highlightthickness=0,
        bd=0
    )
    app.palette_preview_inner.pack(fill=tk.X, pady=(4, 10))

    values_label = tk.Label(
        palette_body,
        text="Palette Values",
        fg=app.theme["text"],
        bg=app.theme["panel"],
        anchor="w"
    )
    values_label.pack(fill=tk.X)

    app.palette_values_text = tk.Text(
        palette_body,
        height=12,
        wrap=tk.WORD,
        bg=app.theme["field"],
        fg=app.theme["text"],
        insertbackground=app.theme["text"],
        relief=tk.FLAT,
        highlightthickness=1,
        highlightbackground=app.theme["field_border"],
        highlightcolor=app.theme["accent"],
        bd=0,
        padx=10,
        pady=10,
    )
    app.palette_values_text.pack(fill=tk.BOTH, expand=True)
    app.palette_values_text.configure(state=tk.DISABLED)
    app._reset_palette_output()


def build_batch_tab(app):
    app.batch_body.grid_columnconfigure(0, weight=1)

    app.batch_frame, batch_body = app._create_card(app.batch_body, "Batch Processing")
    app.batch_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 8))

    tk.Label(
        batch_body,
        text="Apply current glitch settings to every image in a folder.",
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
        wraplength=320,
        justify=tk.LEFT,
    ).pack(fill=tk.X, pady=(0, 8))

    folder_row = tk.Frame(batch_body, bg=app.theme["panel"])
    folder_row.pack(fill=tk.X, pady=(0, 6))
    folder_row.grid_columnconfigure(1, weight=1)

    app.batch_browse_button = tk.Button(
        folder_row,
        text="Browse",
        command=app.batch_browse_folder,
        **app._button_style(app.theme["button"]),
    )
    app.batch_browse_button.grid(row=0, column=0, padx=(0, 6))

    tk.Label(
        folder_row,
        textvariable=app.batch_folder_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
    ).grid(row=0, column=1, sticky="ew")

    app.batch_run_button = tk.Button(
        batch_body,
        text="Run Batch",
        command=app.run_batch_processing,
        **app._button_style(app.theme["accent_soft"]),
    )
    app.batch_run_button.pack(fill=tk.X, pady=(4, 6))

    app.batch_progress_bar = ttk.Progressbar(
        batch_body,
        variable=app.batch_progress_var,
        maximum=100,
        mode="determinate",
    )
    app.batch_progress_bar.pack(fill=tk.X, pady=(0, 6))

    tk.Label(
        batch_body,
        textvariable=app.batch_status_var,
        fg=app.theme["muted"],
        bg=app.theme["panel"],
        anchor="w",
        justify=tk.LEFT,
        wraplength=320,
    ).pack(fill=tk.X)
