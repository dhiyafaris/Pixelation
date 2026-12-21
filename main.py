import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
import os
import subprocess
import sys
import queue
import threading
import time
import webbrowser
from io import BytesIO
from PIL import Image, ImageFile, ImageTk
import numpy as np

ImageFile.LOAD_TRUNCATED_IMAGES = True
import imageio.v2 as imageio
from engine.image_object import ImageObject
from engine import effects as image_effects
from engine import pipeline as render_pipeline_helpers
from engine.steps import CORE_STEPS, FINISH_STEPS, move_step, ordered_steps
from utils import media_io as media_io_helpers
from utils import export as export_helpers
from utils import palette as palette_helpers
from utils import animation as animation_helpers
from utils import crop as crop_helpers
from utils import video_export as video_export_helpers
from utils import effect_settings as settings_helpers
from utils import app_config
from utils import error_log
from utils import looks
from utils.preview_worker import PreviewRenderer
from utils import version as version_info
from utils import mask as mask_helpers
from ui import builders as ui_builders
from ui import theme as ui_theme
from ui.widgets import FlatSlider

class App:
    def _set_window_icon(self):
        """Show the Pixelation icon in the title bar and taskbar instead of Tk's feather."""
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            icon = Image.open(os.path.join(base, "icon.png"))
            # Keep references: Tk drops images that Python garbage-collects.
            self._window_icons = [ImageTk.PhotoImage(icon.resize((s, s), Image.LANCZOS)) for s in (256, 64, 32, 16)]
            self.root.iconphoto(True, *self._window_icons)
        except (OSError, tk.TclError):
            pass  # a missing icon should never stop the app from starting

    def __init__(self, root):
        self.root = root
        self.root.title(f"Pixelation v{version_info.APP_VERSION}")
        self.root.report_callback_exception = self._report_callback_exception
        self._last_error_dialog = 0.0
        self._set_window_icon()
        self.is_macos = self.root.tk.call("tk", "windowingsystem") == "aqua"

        self.image_object = None
        self.image_source_path = None
        self.current_pil_image = None
        self.pipeline_image = None
        self.full_resolution_image = None
        self.blend_image_pil = None
        self.randomize_settings = self._create_randomize_settings()
        self.locked_controls = set()   # control names (see effect_settings) that Randomize leaves alone
        self.preview_delay_ms = 75
        # Draft preview: while a control keeps changing and the effects are
        # slow, show a half-size render, then the full preview once it settles.
        self.draft_scale = 0.5
        self.draft_min_render_ms = 120     # only when a full preview takes this long
        self.draft_rapid_ms = 400          # a change this soon after the last preview = still dragging
        self.draft_settle_ms = 250         # full-quality render this long after the last change
        self._last_full_render_ms = 0.0
        self._last_preview_shown = 0.0
        self._pending_full_job = None
        self.preview_renderer = PreviewRenderer(self)
        self.effect_seed = self._new_effect_seed()
        self._pending_preview_job = None
        self._suspend_preview_updates = False
        self._updating_crop_entries = False
        self._syncing_crop_controls = False
        self.crop_left_var = tk.StringVar(value="0")
        self.crop_right_var = tk.StringVar(value="0")
        self.crop_top_var = tk.StringVar(value="0")
        self.crop_bottom_var = tk.StringVar(value="0")
        self.crop_size_var = tk.StringVar(value="Final Size: -")
        self.crop_preset_var = tk.StringVar(value="Free")
        self._updating_crop_preset = False
        self.export_compression_var = tk.StringVar(value="No Compression")
        self.export_scale_var = tk.StringVar(value=export_helpers.EXPORT_SCALES[0])
        self.animation_frames = []
        self.animation_preview_images = []
        self.animation_status_var = tk.StringVar(value="No frames added yet.")
        self.loop_frames_var = tk.IntVar(value=12)
        self.loop_motion_var = tk.StringVar(value=animation_helpers.LOOP_MOTIONS[0])
        self.loop_new_seed_var = tk.BooleanVar(value=True)
        self.video_source_path = None
        self.video_fps = 12.0
        self.video_frame_count = 0
        self.is_video_mode = False
        self.video_intensity_controls = {}
        self.video_intensity_active_keys = []
        self.video_intensity_rows = {}
        self.video_preview_window = None
        self.video_preview_images = []
        self.video_preview_index = 0
        self.video_status_var = tk.StringVar(value="Load a video to configure frame intensity controls.")
        self.manual_blend_bytes = b""
        self.manual_blend_enabled = False
        self.manual_blend_editor_window = None
        self.manual_blend_text_widget = None
        self.manual_blend_status_var = tk.StringVar(value="No databend data loaded.")
        self.convert_format_var = tk.StringVar(value="PNG")
        self.convert_status_var = tk.StringVar(value="Select a format and convert.")
        self.manual_blend_encoding_var = tk.StringVar(value="Hex")
        self.manual_blend_encoding_trace_id = None
        self.manual_blend_format_var = tk.StringVar(value="BMP")
        self.manual_blend_header_sizes = {
            "JPEG": 512, "PNG": 33, "BMP": 54, "GIF": 13, "WebP": 12,
        }
        self.manual_blend_chunk_size = 128
        self.manual_blend_header_skip = 54
        self.manual_blend_live_editing = False
        self.manual_blend_source_bytes = b""
        self._manual_blend_pending_job = None
        self.batch_folder_var = tk.StringVar(value="")
        self.batch_status_var = tk.StringVar(value="Select a folder to begin batch processing.")
        self.batch_progress_var = tk.DoubleVar(value=0.0)
        self._batch_worker = None
        self.palette_entries = []
        self.palette_status_var = tk.StringVar(value="Load an image and extract a palette from the preview.")
        self.palette_format_var = tk.StringVar(value="HEX File")
        self.palette_sort_var = tk.StringVar(value="Frequency")
        self.bend_mode_var = tk.StringVar(value="Byte Shift")
        self.datamosh_mode_var = tk.StringVar(value="AVI Style")
        self.dither_mode_var = tk.StringVar(value="Off")
        self.channel_swap_var = tk.StringVar(value="Off")
        self.wave_mode_var = tk.StringVar(value="Horizontal")
        self.mirror_mode_var = tk.StringVar(value="Off")
        self.drag_dir_var = tk.StringVar(value="Right")
        self.tile_mode_var = tk.StringVar(value="Shuffle")
        self.xor_mode_var = tk.StringVar(value="Off")
        self.psort_mode_var = tk.StringVar(value="Off")
        self.gmap_mode_var = tk.StringVar(value="Off")
        self.palette_map_var = tk.StringVar(value="Off")
        self.halftone_mode_var = tk.StringVar(value="Mono")
        self.ascii_mode_var = tk.StringVar(value="Mono")
        self.effect_order_var = tk.StringVar(value="")
        self.split_view_var = tk.BooleanVar(value=False)
        self._split_pos = 0.5
        self._split_images = None  # (before, after) at display size while split view is shown
        # Mask (Mask tab): where the effects show.
        self.mask_image = None
        self.mask_enabled_var = tk.BooleanVar(value=False)
        self.mask_invert_var = tk.BooleanVar(value=False)
        self.mask_only_var = tk.BooleanVar(value=False)  # mask only the effects in mask_steps
        self.mask_steps = frozenset()
        self.mask_show_var = tk.BooleanVar(value=False)
        self.mask_paint_var = tk.BooleanVar(value=False)
        self.mask_tool_var = tk.StringVar(value=mask_helpers.TOOLS[0])
        self._mask_layers = None      # (original, unmasked result) of the last preview
        self._mask_from_brightness = False
        self._stroke_last = None
        self._display_rect = None     # where the preview image sits on the canvas
        self.fonts = ui_theme.setup_fonts(self.root)
        self.themes = self._create_theme_presets()
        saved = app_config.load_config()
        theme_name = saved.get("theme")
        if not isinstance(theme_name, str) or theme_name not in self.themes:
            theme_name = ui_theme.DEFAULT_THEME
        self.theme_name_var = tk.StringVar(value=theme_name)
        self.invert_state = tk.BooleanVar(value=False)
        self.folder_path = tk.StringVar(value=app_config.existing_dir(saved.get("output_folder")))
        self.last_open_dir = app_config.existing_dir(saved.get("open_folder"))
        self.blend_filename_var = tk.StringVar(value="No file")
        self.preview_title_var = tk.StringVar(value="No image loaded")
        self.shortcut_key = "Cmd" if self.is_macos else "Ctrl"
        self.preview_hint_var = tk.StringVar(
            value=f"Upload, drop or paste ({self.shortcut_key}+V) an image or video to start.")
        self._slider_value_bindings = []
        self.theme = self.themes[self.theme_name_var.get()]

        self._restore_window(saved)
        self._comparing = False
        self._update_notice = self._saved_update_notice(saved)  # (tag, url) of a newer release
        self._update_check_running = False
        self.history = settings_helpers.EffectHistory(self)
        self._build_ui_shell()
        self._sync_crop_controls_to_image(reset_values=True)
        self._refresh_animation_preview_strip()
        self._render_empty_preview()
        self.history.reset()
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self.on_app_close)
        if self._update_check_due(saved):
            self.root.after(1500, self.check_for_updates)
        if not saved.get("tips_seen"):
            self.root.after(700, self.show_tips)

    MIN_WINDOW_SIZE = (1010, 660)

    def _restore_window(self, saved):
        """
        Use the saved window size/position if it still fits on screen.
        """
        self.root.minsize(*self.MIN_WINDOW_SIZE)
        screen = (self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        geometry = app_config.valid_geometry(saved.get("geometry"), self.MIN_WINDOW_SIZE, screen)
        self.root.geometry(geometry or "1080x720")
        if saved.get("maximized") is True and not self.is_macos:
            try:
                self.root.state("zoomed")
            except tk.TclError:
                pass

    def save_app_config(self):
        """
        Remember theme, folders and window size for next time.
        """
        data = app_config.load_config()
        data["theme"] = self.theme_name_var.get()
        data["output_folder"] = self.folder_path.get().strip()
        data["open_folder"] = self.last_open_dir
        try:
            maximized = self.root.state() == "zoomed"
            if not maximized:
                data["geometry"] = self.root.geometry()
            data["maximized"] = maximized
        except tk.TclError:
            pass
        app_config.save_config(data)

    # ---------------------------------------------------------- updates

    @staticmethod
    def _saved_update_notice(saved):
        latest = saved.get("update_latest")
        if isinstance(latest, dict) and version_info.is_newer(latest.get("version")) \
                and version_info.is_release_url(latest.get("url")):
            return str(latest["version"]), latest["url"]
        return None

    @staticmethod
    def _update_check_due(saved):
        if saved.get("update_check") is False:
            return False
        last = saved.get("update_last_check")
        now = time.time()
        return not isinstance(last, (int, float)) or not 0 <= now - last < version_info.CHECK_INTERVAL_SECONDS

    def check_for_updates(self, manual=False):
        """Ask GitHub for the newest release in the background. `manual` reports the result."""
        if self._update_check_running:
            return
        self._update_check_running = True
        results = queue.Queue()

        def worker():
            try:
                results.put(("ok", version_info.fetch_latest_release()))
            except version_info.NoReleases:
                results.put(("none", None))
            except (OSError, ValueError) as exc:
                results.put(("error", exc))

        def poll():
            try:
                status, release = results.get_nowait()
            except queue.Empty:
                self.root.after(200, poll)
                return
            self._update_check_running = False
            self._finish_update_check(status, release, manual)

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(200, poll)

    def _finish_update_check(self, status, release, manual):
        if status != "error":
            data = app_config.load_config()
            data["update_last_check"] = time.time()
            data["update_latest"] = {"version": release[0], "url": release[1]} if status == "ok" else None
            app_config.save_config(data)
            newer = status == "ok" and version_info.is_newer(release[0])
            self._update_notice = release if newer else None
            self._show_update_notice()
        if not manual:
            return
        if status == "error":
            messagebox.showwarning("Check for Updates", "Couldn't reach GitHub. Check your internet connection.")
        elif self._update_notice:
            if messagebox.askyesno("Update Available",
                                   f"Pixelation {self._update_notice[0]} is available "
                                   f"(you have v{version_info.APP_VERSION}).\n\nOpen the download page?"):
                self.open_update_page()
        else:
            messagebox.showinfo("Check for Updates",
                                f"You have the latest version (v{version_info.APP_VERSION}).")

    def _show_update_notice(self):
        label = getattr(self, "update_label", None)
        if label is None or not label.winfo_exists():
            return
        if self._update_notice:
            label.configure(text=f"  \u2022  Update available: {self._update_notice[0]}")
            label.pack(side=tk.LEFT)
        else:
            label.pack_forget()

    def open_update_page(self, _event=None):
        webbrowser.open(self._update_notice[1] if self._update_notice else version_info.RELEASES_URL)

    def open_github(self, _event=None):
        webbrowser.open(version_info.GITHUB_URL)

    def tips(self):
        key = self.shortcut_key
        return [
            ("Start", f"Drop an image or video on the window, click Upload, or paste one with {key}+V."),
            ("Looks", "Pick a Look (Adjust tab) for a ready-made style, then tweak it."),
            ("Play", "Randomize Effects makes a surprise look. Click a control's name to lock it first."),
            ("Compare", "Hold C to see the original. Split View shows both side by side."),
            ("Undo", f"{key}+Z undoes anything, {key}+Y brings it back."),
            ("Save", "Save As exports the image. The Animate tab makes looping GIFs and videos."),
        ]

    def show_tips(self):
        """A short how-to, shown once on first launch and any time from Settings."""
        if getattr(self, "_tips_window", None) is not None and self._tips_window.winfo_exists():
            self._tips_window.lift()
            return
        panel, text, muted = self.theme["panel"], self.theme["text"], self.theme["muted"]
        win = tk.Toplevel(self.root)
        self._tips_window = win
        win.title("Quick tips")
        win.configure(bg=panel)
        win.transient(self.root)
        win.resizable(False, False)
        tk.Label(win, text="Quick tips", fg=self.theme.get("heading", text), bg=panel,
                 font=self.font(14, heavy=True)).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 8))
        for row, (title, body) in enumerate(self.tips(), start=1):
            tk.Label(win, text=title, fg=self.theme["accent"], bg=panel, font=self.font(10, heavy=True),
                     anchor="nw").grid(row=row, column=0, sticky="nw", padx=(16, 10), pady=4)
            tk.Label(win, text=body, fg=text, bg=panel, justify="left", wraplength=360,
                     anchor="w").grid(row=row, column=1, sticky="w", padx=(0, 16), pady=4)
        tk.Label(win, text="You can open these again from Settings.", fg=muted, bg=panel,
                 font=self.font(8)).grid(row=len(self.tips()) + 1, column=0, columnspan=2, sticky="w", padx=16, pady=(8, 0))

        def close():
            data = app_config.load_config()
            data["tips_seen"] = True
            app_config.save_config(data)
            win.destroy()
            self._tips_window = None

        tk.Button(win, text="Got it", command=close, **self._button_style(self.theme["button_alt"])).grid(
            row=len(self.tips()) + 2, column=0, columnspan=2, sticky="e", padx=16, pady=(10, 14))
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda _event: close())
        win.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 3
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def report_bug(self):
        webbrowser.open(error_log.bug_report_url())

    def open_log_folder(self):
        folder = os.path.dirname(error_log.log_path())
        os.makedirs(folder, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder])
        except OSError:
            messagebox.showinfo("Log Folder", f"The log is in:\n{folder}")

    def _report_callback_exception(self, exc_type, exc_value, exc_tb):
        """An error in a button, slider or timer: log it, and offer a bug report (at most every 30s)."""
        error_log.write_exception(exc_type, exc_value, exc_tb, "ui")
        now = time.monotonic()
        if now - self._last_error_dialog < 30:
            return
        self._last_error_dialog = now
        if messagebox.askyesno(
                "Something went wrong",
                "Pixelation hit an error. The details are saved in its log file.\n\n"
                "Report it on GitHub? It helps to paste the last part of the log into the report.",
                parent=self.root):
            self.open_log_folder()
            self.report_bug()

    def on_app_close(self):
        self.save_app_config()
        self.root.destroy()

    def font(self, size=10, heavy=False):
        """
        The app font at `size`; heavy=True for titles and headings.
        """
        family, weight = self.fonts["heavy" if heavy else "body"]
        return (family, size, weight)

    def _create_theme_presets(self):
        """
        Return the available app themes.
        """
        return ui_theme.create_theme_presets()

    def _build_ui_shell(self):
        """
        Build or rebuild the main app shell for the current theme.
        """
        ui_builders.build_ui_shell(self)
        self._install_locks()

    # ---------------------------------------------------------- locks

    def _control_name_labels(self):
        """The name label of each effect slider and dropdown, keyed by control name."""
        labels = {}
        for name in settings_helpers.EFFECT_SLIDERS:
            slider = getattr(self, name, None)
            try:
                header = slider.master.winfo_children()[0]
                label = header.winfo_children()[0]
            except (AttributeError, IndexError, tk.TclError):
                continue
            if isinstance(label, tk.Label):
                labels[name] = label
        var_names = {str(getattr(self, name)): name
                     for name in settings_helpers.EFFECT_VARS if hasattr(self, name)}
        stack = [self.root]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if not isinstance(widget, tk.OptionMenu):
                continue
            name = var_names.get(str(widget.cget("textvariable")))
            siblings = widget.master.pack_slaves()
            index = siblings.index(widget) if widget in siblings else 0
            if name and index > 0 and isinstance(siblings[index - 1], tk.Label):
                labels[name] = siblings[index - 1]
        return labels

    def _install_locks(self):
        """Click a control's name to lock it. Runs again after every theme rebuild."""
        self._lock_labels = {}
        for name, label in self._control_name_labels().items():
            self._lock_labels[name] = (label, label.cget("text"))
            label.configure(cursor="hand2")
            label.bind("<Button-1>", lambda _event, n=name: self.toggle_lock(n))
            self._show_lock(name)

    def _show_lock(self, name):
        label, text = self._lock_labels.get(name, (None, None))
        if label is None or not label.winfo_exists():
            return
        locked = name in self.locked_controls
        label.configure(text=f"{text}  (locked)" if locked else text,
                        fg=self.theme["accent"] if locked else self.theme["text"])

    def toggle_lock(self, name):
        self.locked_controls ^= {name}
        self._show_lock(name)

    def _randomize_group_locked(self, key):
        return any(name in self.locked_controls for name in settings_helpers.RANDOMIZE_GROUPS.get(key, ()))

    def _capture_ui_state(self):
        """
        Capture current widget state so the UI can be rebuilt for theme changes.
        """
        selected_tab = 0
        if hasattr(self, 'controls_notebook'):
            try:
                selected_tab = self.controls_notebook.index(self.controls_notebook.select())
            except tk.TclError:
                selected_tab = 0

        palette_entries = [dict(entry) for entry in self.palette_entries]

        return {
            'effects': settings_helpers.get_effect_settings(self),
            'crop_values': {
                'left': self.crop_left_var.get(),
                'right': self.crop_right_var.get(),
                'top': self.crop_top_var.get(),
                'bottom': self.crop_bottom_var.get(),
            },
            'crop_preset': self.crop_preset_var.get(),
            'folder_path': self.folder_path.get(),
            'blend_image_pil': self.blend_image_pil,
            'blend_filename': self.blend_filename_var.get(),
            'palette_entries': palette_entries,
            'palette_status': self.palette_status_var.get(),
            'palette_format': self.palette_format_var.get(),
            'palette_sort': self.palette_sort_var.get(),
            'selected_tab': selected_tab,
            'mask_sliders': {name: getattr(self, name).get() for name in self.MASK_SLIDERS if hasattr(self, name)},
            'is_video_mode': self.is_video_mode,
            'video_source_path': self.video_source_path,
            'video_fps': self.video_fps,
            'video_frame_count': self.video_frame_count,
            'video_intensity_settings': {
                key: {
                    'step': int(float(control['step'].get())),
                    'drift': float(control['drift'].get()),
                }
                for key, control in self.video_intensity_controls.items()
            },
        }

    def _restore_ui_state(self, state):
        """
        Restore widget state after a themed UI rebuild.
        """
        self.begin_bulk_update()
        try:
            settings_helpers.set_effect_values(self, state['effects'])
            self.folder_path.set(state['folder_path'])
            for name, value in state.get('mask_sliders', {}).items():
                getattr(self, name).set(value)
            self.blend_image_pil = state['blend_image_pil']
            self.blend_filename_var.set(state['blend_filename'])
            self.palette_format_var.set(state['palette_format'])
            self.palette_sort_var.set(state['palette_sort'])
            self.is_video_mode = bool(state.get('is_video_mode', False))
            self.video_source_path = state.get('video_source_path')
            self.video_fps = float(state.get('video_fps', 12.0) or 12.0)
            self.video_frame_count = int(state.get('video_frame_count', 0) or 0)

            self._sync_crop_controls_to_image(reset_values=True)
            left = int(float(state['crop_values']['left'])) if state['crop_values']['left'] else 0
            right = int(float(state['crop_values']['right'])) if state['crop_values']['right'] else 0
            top = int(float(state['crop_values']['top'])) if state['crop_values']['top'] else 0
            bottom = int(float(state['crop_values']['bottom'])) if state['crop_values']['bottom'] else 0
            self._set_crop_controls(left, right, top, bottom)
            self._normalize_crop_controls()
            self._set_crop_preset_value(state['crop_preset'])
        finally:
            self.end_bulk_update(refresh=False)

        self.palette_entries = state['palette_entries']
        self.palette_status_var.set(state['palette_status'])
        if self.palette_entries:
            self.update_palette_display()
        else:
            self._reset_palette_output(state['palette_status'])

        self._refresh_animation_preview_strip()
        self._sync_media_tabs()
        self._refresh_video_intensity_controls(force=True)
        for key, values in state.get('video_intensity_settings', {}).items():
            control = self.video_intensity_controls.get(key)
            if control is None:
                continue
            control['step'].set(values.get('step', 1))
            control['drift'].set(values.get('drift', 25.0))
        self._update_video_action_buttons()

        if hasattr(self, 'controls_notebook'):
            try:
                self.controls_notebook.select(state['selected_tab'])
            except tk.TclError:
                pass

        if self.image_object is not None and self.current_pil_image is not None:
            self.apply_pipeline()
        else:
            self._render_empty_preview()

    def set_theme(self, theme_name):
        """
        Apply a named theme and rebuild the interface.
        """
        if theme_name not in self.themes:
            return

        state = self._capture_ui_state() if hasattr(self, 'app_shell') else None
        self.theme_name_var.set(theme_name)
        self.theme = self.themes[theme_name]
        self._build_ui_shell()

        if state is not None:
            self._restore_ui_state(state)
        self.history.update_buttons()
        self.save_app_config()

    def open_app_settings(self):
        """
        Open app settings, including theme selection.
        """
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.configure(bg=self.theme["panel"])
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        tk.Label(
            win,
            text="Theme",
            fg=self.theme["text"],
            bg=self.theme["panel"],
            anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 4))

        theme_var = tk.StringVar(value=self.theme_name_var.get())
        theme_menu = tk.OptionMenu(win, theme_var, *self.themes.keys())
        self._style_option_menu(theme_menu)
        theme_menu.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))

        panel, text, muted = self.theme["panel"], self.theme["text"], self.theme["muted"]
        update_var = tk.BooleanVar(value=app_config.load_config().get("update_check") is not False)
        tk.Checkbutton(
            win, text="Check for updates when the app starts", variable=update_var,
            bg=panel, fg=text, activebackground=panel, activeforeground=text,
            selectcolor=self.theme["field"], anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=8, pady=(0, 12))

        about = tk.Frame(win, bg=panel)
        about.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 12))
        tk.Label(about, text=f"Pixelation v{version_info.APP_VERSION}", fg=self.theme.get("heading", text),
                 bg=panel, font=self.font(11, heavy=True)).pack(anchor="w")
        tk.Label(about, text=f"Made by {version_info.AUTHOR}", fg=muted, bg=panel).pack(anchor="w")
        link = tk.Label(about, text=version_info.GITHUB_URL, fg=self.theme["accent"], bg=panel, cursor="hand2",
                        font=self.font(10))
        link.bind("<Button-1>", self.open_github)
        link.pack(anchor="w")
        credit = tk.Label(about, text=f"Based on {version_info.ORIGINAL_NAME} by {version_info.ORIGINAL_AUTHOR}",
                          fg=muted, bg=panel, cursor="hand2", font=self.font(8))
        credit.bind("<Button-1>", lambda _event: webbrowser.open(version_info.ORIGINAL_URL))
        credit.pack(anchor="w", pady=(4, 0))
        about_buttons = tk.Frame(about, bg=panel)
        about_buttons.pack(anchor="w", pady=(8, 0))
        for label, command in (("Check for Updates", lambda: self.check_for_updates(manual=True)),
                               ("Show Tips", self.show_tips),
                               ("Report a Bug", self.report_bug),
                               ("Open Log Folder", self.open_log_folder)):
            tk.Button(about_buttons, text=label, command=command,
                      **self._small_button_style()).pack(side=tk.LEFT, padx=(0, 6))

        button_row = tk.Frame(win, bg=panel)
        button_row.grid(row=4, column=0, sticky="e", padx=12, pady=(0, 12))

        def apply_and_close():
            selected_theme = theme_var.get()
            data = app_config.load_config()
            data["update_check"] = bool(update_var.get())
            app_config.save_config(data)
            win.destroy()
            self.set_theme(selected_theme)

        tk.Button(button_row, text="Cancel", command=win.destroy, **self._button_style(self.theme["button"])).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(button_row, text="Apply", command=apply_and_close, **self._button_style(self.theme["button_alt"])).pack(side=tk.LEFT)

    def _configure_notebook_style(self):
        """
        Configure a compact classic notebook style for the right sidebar tabs.
        """
        ui_builders.configure_notebook_style(self)

    def _build_header(self):
        """
        Build the compact top bar.
        """
        ui_builders.build_header(self)

    def _build_preview_panel(self):
        """
        Build the left preview area.
        """
        ui_builders.build_preview_panel(self)

    def _build_control_sidebar(self):
        """
        Build the compact tabbed control sidebar.
        """
        ui_builders.build_control_sidebar(self)

    def _build_adjust_tab(self):
        """
        Build the main effect controls tab.
        """
        ui_builders.build_adjust_tab(self)

    def _build_glitch_tab(self):
        """
        Build databending and datamoshing controls.
        """
        ui_builders.build_glitch_tab(self)

    def _build_finish_tab(self):
        """
        Build the finishing and export controls tab.
        """
        ui_builders.build_finish_tab(self)

    def _build_crop_tab(self):
        """
        Build the crop controls tab.
        """
        ui_builders.build_crop_tab(self)

    def _build_animation_tab(self):
        """
        Build the compact animation tab without scrollbars.
        """
        ui_builders.build_animation_tab(self)

    def _build_intensity_tab(self):
        """
        Build the video intensity modulation tab.
        """
        ui_builders.build_intensity_tab(self)

    def _build_palette_tab(self):
        """
        Build the palette extraction tab.
        """
        ui_builders.build_palette_tab(self)

    def _create_card(self, parent, title, subtitle=None, stretch=False):
        """
        Create a classic desktop group container and return the card plus its body frame.
        """
        if self.theme.get("flat"):
            outline = {"relief": tk.FLAT, "bd": 0, "highlightthickness": 1,
                       "highlightbackground": self.theme["line"], "highlightcolor": self.theme["line"]}
        else:
            outline = {"relief": tk.RAISED, "bd": 2, "highlightthickness": 0}
        card = tk.Frame(parent, bg=self.theme["panel"], **outline)
        if stretch:
            card.grid_propagate(True)

        header = tk.Frame(card, bg=self.theme["panel"])
        header.pack(fill=tk.X, padx=12, pady=(10, 6))
        tk.Label(
            header,
            text=title,
            fg=self.theme.get("heading", self.theme["text"]),
            bg=self.theme["panel"],
            font=self.font(11, heavy=True)
        ).pack(anchor="w")

        if subtitle is not None:
            subtitle_label = tk.Label(
                header,
                textvariable=subtitle if isinstance(subtitle, tk.Variable) else None,
                text=subtitle if not isinstance(subtitle, tk.Variable) else None,
                fg=self.theme["muted"],
                bg=self.theme["panel"],
                justify=tk.LEFT,
                wraplength=340
            )
            subtitle_label.pack(anchor="w", pady=(3, 0))
            # Wrap at the card's real width instead of a fixed 340px.
            header.bind("<Configure>", lambda e, lbl=subtitle_label: lbl.configure(wraplength=max(120, e.width - 4)))

        body = tk.Frame(card, bg=self.theme["panel"])
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
        return card, body

    def _set_palette_text(self, text):
        """
        Update the palette text output.
        """
        palette_helpers.set_palette_text(self, text)

    def _reset_palette_output(self, message=None):
        """
        Clear palette output widgets and status.
        """
        palette_helpers.reset_palette_output(self, message)

    def _get_color_luminance(self, rgb):
        """
        Return perceived luminance for an RGB tuple.
        """
        return palette_helpers.get_color_luminance(self, rgb)

    def _palette_text_color(self, rgb):
        """
        Choose dark or light text for a swatch.
        """
        return palette_helpers.palette_text_color(self, rgb)

    def _rgb_to_hex(self, rgb):
        """
        Convert RGB to hex.
        """
        return palette_helpers.rgb_to_hex(self, rgb)

    def _rgb_to_hsl(self, rgb):
        """
        Convert RGB to HSL components.
        """
        return palette_helpers.rgb_to_hsl(self, rgb)

    def _rgb_to_hsv(self, rgb):
        """
        Convert RGB to HSV components.
        """
        return palette_helpers.rgb_to_hsv(self, rgb)

    def _rgb_to_cmyk(self, rgb):
        """
        Convert RGB to CMYK components.
        """
        return palette_helpers.rgb_to_cmyk(self, rgb)

    def _get_palette_export_formats(self):
        """
        Return supported palette export formats.
        """
        return palette_helpers.get_palette_export_formats(self)

    def _format_palette_color(self, rgb):
        """
        Format a palette color for the on-screen value list.
        """
        return palette_helpers.format_palette_color(self, rgb)

    def _copy_palette_hex(self, rgb):
        """
        Copy a swatch HEX value to the clipboard.
        """
        palette_helpers.copy_palette_hex(self, rgb)

    def _palette_file_stem(self):
        """
        Return a base filename for palette exports.
        """
        return palette_helpers.palette_file_stem(self)

    def _write_palette_png(self, file_path, entries, scale):
        """
        Save the palette as a PNG swatch strip.
        """
        palette_helpers.write_palette_png(self, file_path, entries, scale)

    def _write_palette_jasc(self, file_path, entries):
        """
        Save the palette as a JASC PAL file.
        """
        palette_helpers.write_palette_jasc(self, file_path, entries)

    def _write_palette_hex_file(self, file_path, entries):
        """
        Save the palette as a plain HEX list.
        """
        palette_helpers.write_palette_hex_file(self, file_path, entries)

    def _write_palette_gpl(self, file_path, entries):
        """
        Save the palette as a GIMP GPL file.
        """
        palette_helpers.write_palette_gpl(self, file_path, entries)

    def _write_palette_paintnet(self, file_path, entries):
        """
        Save the palette as a Paint.net text palette.
        """
        palette_helpers.write_palette_paintnet(self, file_path, entries)

    def _write_palette_ase(self, file_path, entries):
        """
        Save the palette as an Adobe Swatch Exchange file.
        """
        palette_helpers.write_palette_ase(self, file_path, entries)

    def _export_palette_file(self, entries):
        """
        Save the current palette in the selected export format.
        """
        return palette_helpers.export_palette_file(self, entries)

    def _sorted_palette_entries(self):
        """
        Return palette entries in the currently selected sort order.
        """
        return palette_helpers.sorted_palette_entries(self)

    def update_palette_count(self, _=None):
        """
        Re-extract the palette when a palette already exists and the count changes.
        """
        palette_helpers.update_palette_count(self, _)

    def update_palette_display(self, _=None):
        """
        Refresh the palette swatches and value list.
        """
        palette_helpers.update_palette_display(self, _)

    def _extract_palette_from_preview(self, save_to_file=False):
        """
        Extract a palette from the current rendered preview image.
        """
        palette_helpers.extract_palette_from_preview_internal(self, save_to_file=save_to_file)

    def extract_palette_from_preview(self):
        """
        Extract a palette from the current preview.
        """
        palette_helpers.extract_palette_from_preview(self)

    def save_palette_as(self):
        """
        Save the current extracted palette using the selected export format.
        """
        palette_helpers.save_palette_as(self)

    def _style_option_menu(self, menu):
        """
        Apply the shared dark style to an OptionMenu.
        """
        if self.is_macos:
            field_bg = "#d7dbe4"
            text_color = "#11131a"
            active_bg = "#c8cfdb"
        else:
            field_bg = self.theme["field"]
            text_color = self.theme["text"]
            active_bg = self.theme["panel_alt"]

        menu.configure(
            bg=field_bg,
            fg=text_color,
            activebackground=active_bg,
            activeforeground=text_color,
            highlightthickness=1,
            highlightbackground=self.theme["border"],
            bd=2,
            relief=tk.RAISED,
            width=14,
            anchor="w"
        )
        menu["menu"].configure(bg=field_bg, fg=text_color, activebackground=active_bg, activeforeground=text_color)

    def _entry_style(self):
        """
        Shared entry styling.
        """
        return {
            "bg": self.theme["field"],
            "fg": self.theme["text"],
            "insertbackground": self.theme["text"],
            "relief": tk.SUNKEN,
            "highlightthickness": 1,
            "highlightbackground": self.theme["field_border"],
            "highlightcolor": self.theme["accent"],
            "bd": 2,
        }

    def _create_compact_slider(self, parent, label_text, from_, to, command, resolution=1, initial=0, formatter=None):
        """
        Create a compact slider row with a live numeric readout.
        """
        row = tk.Frame(parent, bg=self.theme["panel"])
        row.pack(fill=tk.X, pady=(0, 6))

        header = tk.Frame(row, bg=self.theme["panel"])
        header.pack(fill=tk.X)
        tk.Label(header, text=label_text, fg=self.theme["text"], bg=self.theme["panel"], anchor="w").pack(side=tk.LEFT)

        value_var = tk.StringVar()
        tk.Label(header, textvariable=value_var, fg=self.theme["muted"], bg=self.theme["panel"], anchor="e").pack(side=tk.RIGHT)

        scale_var = tk.DoubleVar(value=initial)
        format_value = formatter or (lambda value: str(int(round(float(value)))))
        value_var.set(format_value(initial))

        def sync_label(*_args):
            value_var.set(format_value(scale_var.get()))

        scale_var.trace_add("write", sync_label)
        self._slider_value_bindings.append((scale_var, value_var))

        scale = self._make_slider(row, from_, to, command, resolution=resolution, variable=scale_var)
        scale.pack(fill=tk.X, pady=(3, 0))
        scale.set(initial)
        return scale

    def _make_slider(self, parent, from_, to, command, resolution=1, variable=None):
        """
        A horizontal slider in the current theme's style.
        """
        if self.theme.get("flat"):
            return FlatSlider(
                parent, from_=from_, to=to, resolution=resolution, variable=variable, command=command,
                fill=self.theme["accent"], track=self.theme["panel_alt"],
                line=self.theme.get("line", self.theme["border"]), bg=self.theme["panel"],
            )
        return tk.Scale(
            parent,
            from_=from_,
            to=to,
            resolution=resolution,
            orient=tk.HORIZONTAL,
            variable=variable,
            showvalue=False,
            bg=self.theme["panel"],
            fg=self.theme["text"],
            troughcolor=self.theme["button_alt"],
            activebackground=self.theme["accent"],
            highlightthickness=0,
            bd=1,
            relief=tk.FLAT,
            sliderlength=18,
            width=10,
            command=command,
        )

    def _crop_var(self, edge):
        return {
            "left": self.crop_left_var,
            "right": self.crop_right_var,
            "top": self.crop_top_var,
            "bottom": self.crop_bottom_var,
        }[edge]

    def _crop_slider(self, edge):
        return {
            "left": self.crop_left_slider,
            "right": self.crop_right_slider,
            "top": self.crop_top_slider,
            "bottom": self.crop_bottom_slider,
        }[edge]

    def _crop_margin_values(self):
        return tuple(self._crop_slider(edge).get() for edge in ("left", "right", "top", "bottom"))

    def _read_crop_margins(self, width_limit, height_limit):
        return crop_helpers.clamp_margins(self._crop_margin_values(), width_limit, height_limit)

    def _create_crop_control(self, parent, row, column, edge, label):
        """
        Create a compact crop control with entry and slider.
        """
        target_var = self._crop_var(edge)

        container = tk.Frame(parent, bg=self.theme["panel"])
        container.grid(row=row, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0), pady=(0, 8))
        parent.grid_rowconfigure(row, weight=1)

        header = tk.Frame(container, bg=self.theme["panel"])
        header.pack(fill=tk.X)
        tk.Label(header, text=label, fg=self.theme["text"], bg=self.theme["panel"], anchor="w").pack(side=tk.LEFT)
        entry = tk.Entry(header, textvariable=target_var, width=7, justify=tk.RIGHT, **self._entry_style())
        entry.pack(side=tk.RIGHT)
        entry.bind("<Return>", lambda _event: self.commit_crop_entry(edge))
        entry.bind("<FocusOut>", lambda _event: self.commit_crop_entry(edge))

        slider = self._make_slider(container, 0, 0, lambda _value: self.update_crop(edge))
        slider.pack(fill=tk.X, pady=(4, 0))
        slider.set(0)
        return slider, entry

    def _render_empty_preview(self):
        """
        Draw an empty-state placeholder in the preview canvas.
        """
        self.canvas.delete("all")
        self.canvas.update_idletasks()
        canvas_width = max(1, self.canvas.winfo_width())
        canvas_height = max(1, self.canvas.winfo_height())
        self.canvas.create_rectangle(0, 0, canvas_width, canvas_height, fill=self.theme["canvas"], outline="")
        self.canvas.create_text(
            canvas_width / 2,
            canvas_height / 2 - 12,
            text="No image loaded",
            fill=self.theme["text"],
            font=self.font(16, heavy=True)
        )
        self.canvas.create_text(
            canvas_width / 2,
            canvas_height / 2 + 16,
            text="Upload a file to start editing.",
            fill=self.theme["muted"],
            font=self.font(11)
        )

    def _update_preview_metadata(self, rendered_size=None):
        """
        Refresh the preview title and status text.
        """
        if self.image_object is None or self.current_pil_image is None:
            self.preview_title_var.set("No image loaded")
            self.preview_hint_var.set("Upload an image or video to start creating a glitchy preview.")
            return

        source_width, source_height = self.current_pil_image.size
        self.preview_title_var.set(self.image_object.name)

        if self.is_video_mode:
            preview_text = f"Video {source_width} x {source_height} • {self.video_fps:.2f} fps"
            if self.video_frame_count > 0:
                preview_text += f" • {self.video_frame_count} frame(s)"
        else:
            preview_text = f"Source {source_width} x {source_height}"
        crop_text = self.crop_size_var.get()
        if crop_text and crop_text != "Final Size: -":
            preview_text += f" • {crop_text}"
        if rendered_size is not None and rendered_size != (source_width, source_height):
            preview_text += f" • Preview {rendered_size[0]} x {rendered_size[1]}"

        self.preview_hint_var.set(preview_text)

    def _small_button_style(self, background=None):
        """Style for the compact buttons under the preview and in lists."""
        style = dict(self._button_style(background or self.theme["button"]), padx=10, pady=4, cursor="hand2")
        if not self.theme.get("flat"):
            style["relief"] = tk.FLAT
        return style

    def _button_style(self, background):
        """
        Shared button styling for the classic UI.
        """
        if self.is_macos:
            background = "#d4d0c8" if background != self.theme["accent_soft"] else "#dbe7f7"
            foreground = "#11131a"
            active_background = "#c6c1b8" if background != "#dbe7f7" else "#c8d8f2"
            disabled_foreground = "#5f6776"
        elif background == self.theme["accent_soft"]:
            # Main action button (e.g. Save As): accent color with matching text.
            foreground = self.theme.get("accent_text", self.theme["text"])
            active_background = self.theme["accent"]
            disabled_foreground = self.theme["muted"]
        else:
            foreground = self.theme["text"]
            active_background = self.theme["panel_alt"]
            disabled_foreground = self.theme["muted"]

        style = {
            "bg": background,
            "fg": foreground,
            "activebackground": active_background,
            "activeforeground": foreground,
            "disabledforeground": disabled_foreground,
            "highlightbackground": self.theme["shadow_light"],
            "highlightcolor": self.theme["shadow_light"],
            "bd": 2,
            "relief": tk.RAISED,
            "padx": 12,
            "pady": 8,
        }
        if self.theme.get("flat") and not self.is_macos:
            # Main buttons are solid accent; the others get a thin outline.
            # (Windows ignores the highlight border on buttons; a groove shows.)
            if background == self.theme["accent_soft"]:
                style.update(bd=0, relief=tk.FLAT)
            else:
                style.update(bd=2, relief=tk.GROOVE)
        return style

    def _create_randomize_settings(self):
        """
        Create the default Randomize settings state.
        """
        keys = [
            'pixel_scale', 'jitter', 'block', 'sort',
            'hue', 'saturation', 'contrast', 'invert',
            'random_pixels', 'blur', 'color_reducer', 'legacy_collapse', 'bending', 'datamosh', 'blend',
            'curvature', 'distortion', 'glow', 'noise', 'rgb_shift', 'scanlines', 'vignette',
            'compression', 'dither', 'vhs', 'channel_swap',
            'wave', 'mirror', 'drag', 'tile', 'jpeg_loss', 'bit_crush', 'interlace', 'psort',
            'gmap', 'palette_map', 'halftone', 'neon', 'grain', 'leak', 'ascii',
        ]
        defaults = {key: True for key in keys}
        defaults['random_pixels'] = False
        defaults['blur'] = False
        defaults['legacy_collapse'] = False
        defaults['bending'] = False
        defaults['datamosh'] = False
        defaults['dither'] = False
        defaults['vhs'] = False
        defaults['channel_swap'] = False
        for key in ('wave', 'mirror', 'drag', 'tile', 'jpeg_loss', 'bit_crush', 'interlace', 'psort',
                    'gmap', 'palette_map', 'halftone', 'neon', 'grain', 'leak', 'ascii'):
            defaults[key] = False
        return {key: tk.BooleanVar(value=defaults[key]) for key in keys}

    def _video_effect_specs(self):
        """
        Return metadata for effects that can be modulated over video frames.
        """
        return {
            "pixel_scale": {"label": "Pixelate", "default": 1.0, "min": 0.01, "max": 1.0, "type": "float"},
            "jitter": {"label": "Row Jitter", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "block": {"label": "Block Shift", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "sort": {"label": "Pixel Sort", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "hue": {"label": "Hue Shift", "default": 0.0, "min": -180.0, "max": 180.0, "type": "int"},
            "saturation": {"label": "Saturation", "default": 1.0, "min": 0.0, "max": 2.0, "type": "float"},
            "contrast": {"label": "Contrast", "default": 1.0, "min": 0.5, "max": 2.0, "type": "float"},
            "invert": {"label": "Invert Colors", "default": False, "type": "bool"},
            "random_pixels": {"label": "Random Pixels", "default": 0.0, "min": 0.0, "max": 1.0, "type": "float"},
            "blur": {"label": "Blur", "default": 0.0, "min": 0.0, "max": 10.0, "type": "int"},
            "color_reducer": {"label": "Color Reducer", "default": 256.0, "min": 2.0, "max": 256.0, "type": "int"},
            "legacy_collapse": {"label": "Color Collapse", "default": 256.0, "min": 2.0, "max": 256.0, "type": "int"},
            "bending": {"label": "Corruption", "default": 0.0, "min": 0.0, "max": 100.0, "type": "float"},
            "datamosh": {"label": "Datamosh", "default": 0.0, "min": 0.0, "max": 100.0, "type": "float"},
            "curvature": {"label": "Curvature", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "distortion": {"label": "Distortion", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "glow": {"label": "Glow", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "noise": {"label": "Noise", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "scanlines": {"label": "Scanlines", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "rgb_shift": {"label": "RGB Shift", "default": 0.0, "min": 0.0, "max": 20.0, "type": "int"},
            "vignette": {"label": "Vignette", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "vhs": {"label": "VHS Tracking", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "wave": {"label": "Wave", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "drag": {"label": "Pixel Drag", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "tile": {"label": "Tile Shuffle", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "jpeg_loss": {"label": "JPEG Loss", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "bit_crush": {"label": "Bit Crush", "default": 0.0, "min": 0.0, "max": 7.0, "type": "int"},
            "interlace": {"label": "Interlace", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "psort_low": {"label": "Sort Low Threshold", "default": 60.0, "min": 0.0, "max": 255.0, "type": "int"},
            "psort_high": {"label": "Sort High Threshold", "default": 200.0, "min": 0.0, "max": 255.0, "type": "int"},
            "psort_angle": {"label": "Sort Angle", "default": 0.0, "min": 0.0, "max": 359.0, "type": "int"},
            "gmap": {"label": "Gradient Map", "default": 100.0, "min": 0.0, "max": 100.0, "type": "int"},
            "neon": {"label": "Neon Edges", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "grain": {"label": "Film Grain", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
            "leak": {"label": "Light Leak", "default": 0.0, "min": 0.0, "max": 100.0, "type": "int"},
        }

    def _collect_effect_values(self):
        """
        Snapshot current effect control values.
        """
        return {
            "pixel_scale": float(self.pixel_slider.get()),
            "jitter": float(self.jitter_slider.get()),
            "block": float(self.block_slider.get()),
            "sort": float(self.sort_slider.get()),
            "hue": float(self.hue_slider.get()),
            "saturation": float(self.saturation_slider.get()),
            "contrast": float(self.contrast_slider.get()),
            "invert": bool(self.invert_state.get()),
            "random_pixels": float(self.random_pixel_slider.get()),
            "blur": float(self.blur_slider.get()),
            "color_reducer": float(self.color_reducer_slider.get()),
            "legacy_collapse": float(self.legacy_color_slider.get()),
            "bending": float(self.bend_slider.get()),
            "bend_mode": self.bend_mode_var.get(),
            "datamosh": float(self.datamosh_slider.get()),
            "datamosh_mode": self.datamosh_mode_var.get(),
            "curvature": float(self.curvature_slider.get()),
            "distortion": float(self.distortion_slider.get()),
            "glow": float(self.glow_slider.get()),
            "noise": float(self.noise_slider.get()),
            "scanlines": float(self.scanline_slider.get()),
            "rgb_shift": float(self.rgb_shift_slider.get()),
            "vignette": float(self.vignette_slider.get()),
            "dither_mode": self.dither_mode_var.get(),
            "dither_levels": float(self.dither_levels_slider.get()),
            "dither_size": float(self.dither_size_slider.get()),
            "vhs": float(self.vhs_slider.get()),
            "channel_swap": self.channel_swap_var.get(),
            "wave": float(self.wave_slider.get()),
            "wave_length": float(self.wave_length_slider.get()),
            "wave_mode": self.wave_mode_var.get(),
            "mirror": self.mirror_mode_var.get(),
            "drag": float(self.drag_slider.get()),
            "drag_dir": self.drag_dir_var.get(),
            "tile": float(self.tile_slider.get()),
            "tile_size": float(self.tile_size_slider.get()),
            "tile_mode": self.tile_mode_var.get(),
            "jpeg_loss": float(self.jpeg_loss_slider.get()),
            "bit_crush": float(self.bit_crush_slider.get()),
            "xor_mode": self.xor_mode_var.get(),
            "interlace": float(self.interlace_slider.get()),
            "interlace_size": float(self.interlace_size_slider.get()),
            "psort_mode": self.psort_mode_var.get(),
            "psort_low": float(self.psort_low_slider.get()),
            "psort_high": float(self.psort_high_slider.get()),
            "psort_angle": float(self.psort_angle_slider.get()),
            "psort_span": float(self.psort_span_slider.get()),
            "gmap_mode": self.gmap_mode_var.get(),
            "gmap": float(self.gmap_slider.get()),
            "palette_map": self.palette_map_var.get(),
            "halftone": float(self.halftone_slider.get()),
            "halftone_mode": self.halftone_mode_var.get(),
            "neon": float(self.neon_slider.get()),
            "grain": float(self.grain_slider.get()),
            "leak": float(self.leak_slider.get()),
            "ascii": float(self.ascii_slider.get()),
            "ascii_mode": self.ascii_mode_var.get(),
            "effect_order": self.effect_order_var.get(),
            "mask": mask_helpers.snapshot(self),
        }

    def _get_active_video_effect_keys(self, effect_values=None):
        """
        Return effect keys currently active enough to appear in the Intensity tab.
        """
        if effect_values is None:
            effect_values = self._collect_effect_values()

        specs = self._video_effect_specs()
        active = []
        for key, spec in specs.items():
            value = effect_values.get(key)
            default = spec["default"]
            if spec["type"] == "bool":
                if bool(value) != bool(default):
                    active.append(key)
                continue

            if abs(float(value) - float(default)) > 0.001:
                active.append(key)

        return active

    def _on_video_intensity_change(self, _=None):
        """
        Refresh preview when an Intensity control changes.
        """
        self.request_preview_update()

    def _refresh_video_intensity_controls(self, force=False):
        """
        Build dynamic Intensity controls for active effects in video mode.
        """
        if not hasattr(self, "intensity_inner"):
            return

        if not self.is_video_mode:
            for child in self.intensity_inner.winfo_children():
                child.destroy()
            self.video_intensity_controls = {}
            self.video_intensity_rows = {}
            self.video_intensity_active_keys = []
            self.video_status_var.set("Load a video to configure frame intensity controls.")
            return

        effect_values = self._collect_effect_values()
        active_keys = self._get_active_video_effect_keys(effect_values)
        if not force and active_keys == self.video_intensity_active_keys:
            return

        previous_values = {
            key: {
                "step": int(float(control["step"].get())),
                "drift": float(control["drift"].get()),
            }
            for key, control in self.video_intensity_controls.items()
        }

        for child in self.intensity_inner.winfo_children():
            child.destroy()

        self.video_intensity_controls = {}
        self.video_intensity_rows = {}
        self.video_intensity_active_keys = list(active_keys)

        if not active_keys:
            self.video_status_var.set("No active effects yet. Move sliders or randomize controls to populate this tab.")
            tk.Label(
                self.intensity_inner,
                text="Intensity controls appear here as soon as an effect is active.",
                fg=self.theme["muted"],
                bg=self.theme["panel_soft"],
                justify=tk.LEFT,
                wraplength=300,
            ).pack(anchor="w", padx=10, pady=10)
            return

        self.video_status_var.set(f"{len(active_keys)} effect(s) active. Configure frame cadence and change amount.")
        specs = self._video_effect_specs()
        for key in active_keys:
            spec = specs[key]
            saved = previous_values.get(key, {"step": 1, "drift": 25.0})
            section = tk.Frame(self.intensity_inner, bg=self.theme["panel"], relief=tk.RAISED, bd=1)
            section.pack(fill=tk.X, padx=8, pady=(8, 0))

            tk.Label(
                section,
                text=spec["label"],
                fg=self.theme["text"],
                bg=self.theme["panel"],
                anchor="w",
                font=self.font(10, heavy=True),
            ).pack(fill=tk.X, padx=8, pady=(8, 4))

            body = tk.Frame(section, bg=self.theme["panel"])
            body.pack(fill=tk.X, padx=8, pady=(0, 8))

            step_slider = self._create_compact_slider(
                body,
                "Every N Frames",
                1,
                24,
                self._on_video_intensity_change,
                resolution=1,
                initial=saved["step"],
                formatter=lambda value: str(int(round(float(value)))),
            )
            drift_slider = self._create_compact_slider(
                body,
                "Value Change %",
                0,
                100,
                self._on_video_intensity_change,
                resolution=1,
                initial=saved["drift"],
                formatter=lambda value: f"{int(round(float(value)))}%",
            )

            self.video_intensity_rows[key] = section
            self.video_intensity_controls[key] = {
                "step": step_slider,
                "drift": drift_slider,
            }

    def _sync_media_tabs(self):
        """
        Toggle notebook tabs according to current media mode and loaded state.
        """
        if not hasattr(self, "controls_notebook"):
            return

        if self.is_video_mode:
            try:
                self.controls_notebook.tab(self.animate_tab, state="hidden")
            except tk.TclError:
                pass
            try:
                self.controls_notebook.tab(self.intensity_tab, state="normal")
            except tk.TclError:
                pass
            try:
                if self.controls_notebook.select() == str(self.animate_tab):
                    self.controls_notebook.select(self.glitch_tab)
            except tk.TclError:
                pass
        else:
            try:
                self.controls_notebook.tab(self.intensity_tab, state="hidden")
            except tk.TclError:
                pass
            try:
                self.controls_notebook.tab(self.animate_tab, state="normal")
            except tk.TclError:
                pass

        # Batch tab: visible only when an image is loaded (not video)
        if hasattr(self, "batch_tab"):
            has_image = self.current_pil_image is not None and not self.is_video_mode
            try:
                self.controls_notebook.tab(
                    self.batch_tab, state="normal" if has_image else "hidden"
                )
            except tk.TclError:
                pass

    def _update_video_action_buttons(self):
        """
        Enable or disable video-related buttons based on active media mode.
        """
        state = tk.NORMAL if self.is_video_mode and self.video_source_path else tk.DISABLED
        if hasattr(self, "video_preview_button"):
            self.video_preview_button.configure(state=state)
        if hasattr(self, "before_after_button"):
            self.before_after_button.configure(state=tk.DISABLED if self.is_video_mode else tk.NORMAL)

    def _update_animation_status(self):
        """
        Refresh the frame counter shown in the animation section.
        """
        animation_helpers.update_animation_status(self)

    def _update_animation_scroll_region(self, _event=None):
        """
        Legacy no-op kept for compatibility with the updated compact layout.
        """
        return

    def _resize_animation_preview_window(self, event):
        """
        Legacy no-op kept for compatibility with the updated compact layout.
        """
        return

    def _refresh_animation_preview_strip(self):
        """
        Rebuild the compact thumbnail grid for captured animation frames.
        """
        animation_helpers.refresh_animation_preview_strip(self)

    def _get_animation_export_formats(self):
        """
        Return the supported animation export formats.
        """
        return animation_helpers.get_animation_export_formats(self)

    def _prepare_animation_frames(self, target_size=None, flatten_alpha=False):
        """
        Normalize captured frames to a shared export size.
        """
        return animation_helpers.prepare_animation_frames(self, target_size=target_size, flatten_alpha=flatten_alpha)

    def add_animation_frame(self):
        """
        Capture the current full-resolution render as the next animation frame.
        """
        animation_helpers.add_animation_frame(self)

    def generate_glitch_loop(self):
        """
        Fill the animation with frames that each use a different glitch seed.
        """
        animation_helpers.generate_glitch_loop(self)

    def delete_last_animation_frame(self):
        """
        Remove the most recently captured animation frame.
        """
        animation_helpers.delete_last_animation_frame(self)

    def clear_animation_frames(self):
        """
        Remove all captured animation frames.
        """
        animation_helpers.clear_animation_frames(self)

    def open_animation_export_modal(self):
        """
        Open a modal window for choosing animation export settings.
        """
        animation_helpers.open_animation_export_modal(self)

    def _default_output_dir(self):
        return export_helpers.default_output_dir(self)

    def _ask_save_file(self, title, defaultextension, filetypes, initialfile):
        return export_helpers.ask_save_file(self, title, defaultextension, filetypes, initialfile)

    def _run_export_with_feedback(self, export_callable, failure_message, success_message, on_success=None):
        return export_helpers.run_export_with_feedback(export_callable, failure_message, success_message, on_success=on_success)

    def _export_animation_from_modal(self, modal, format_name, fps_value):
        """
        Validate modal settings and export the animation.
        """
        animation_helpers.export_animation_from_modal(self, modal, format_name, fps_value)

    def export_animation(self, file_path, format_name, fps):
        """
        Export the captured frame sequence to the selected animation format.
        """
        return animation_helpers.export_animation(self, file_path, format_name, fps)

    def _reset_controls_for_new_image(self):
        """
        Reset all effect controls so a newly loaded image starts clean.
        """
        self.begin_bulk_update()
        try:
            settings_helpers.set_effect_values(self, settings_helpers.default_effect_settings(self))
            self.blend_image_pil = None
            self.blend_filename_var.set("No file")
            self.mask_image = None
            self.mask_enabled_var.set(False)
            self.mask_invert_var.set(False)
            self.mask_only_var.set(False)
            self.mask_steps = frozenset()
            self.mask_paint_var.set(False)
            self._mask_layers = None
            self._mask_from_brightness = False
            self._style_paint_button()
            self._sync_crop_controls_to_image(reset_values=True)
            self.clear_animation_frames()
            self._reset_palette_output("Ready to extract a palette from the current preview.")
            self.video_intensity_controls = {}
            self.video_intensity_rows = {}
            self.video_intensity_active_keys = []
            self.manual_blend_bytes = b""
            self.manual_blend_enabled = False
            self.manual_blend_live_editing = False
            self.manual_blend_source_bytes = b""
            self.manual_blend_status_var.set("No manual text data loaded.")

            self.pipeline_image = None
            self.full_resolution_image = None
        finally:
            self.end_bulk_update(refresh=False)
        self._refresh_video_intensity_controls(force=True)
        self._update_video_action_buttons()

    def _set_crop_entry_value(self, edge, value):
        """
        Update a crop entry without triggering recursive commits.
        """
        crop_helpers.set_crop_entry_value(self, edge, value)

    def _set_crop_preset_value(self, value):
        """
        Update the crop preset selector without triggering preset reapplication.
        """
        crop_helpers.set_crop_preset_value(self, value)

    def _set_crop_controls(self, left, right, top, bottom):
        """
        Update all crop controls in one synchronized operation.
        """
        crop_helpers.set_crop_controls(self, left, right, top, bottom)

    def _get_crop_presets(self):
        """
        Return supported crop aspect presets.
        """
        return crop_helpers.get_crop_presets(self)

    def _update_crop_metadata(self):
        """
        Refresh the live crop size readout and preset state.
        """
        crop_helpers.update_crop_metadata(self)

    def _sync_crop_controls_to_image(self, reset_values=True):
        """
        Sync crop slider ranges and values to the currently loaded image.
        """
        crop_helpers.sync_crop_controls_to_image(self, reset_values=reset_values)

    def _normalize_crop_controls(self, preferred_edge=None):
        """
        Clamp crop margins so the remaining visible area is always at least 1 pixel.
        """
        crop_helpers.normalize_crop_controls(self, preferred_edge=preferred_edge)

    def _get_active_crop_box(self, image_size):
        """
        Return the active crop rectangle as left, top, right, bottom.
        """
        return crop_helpers.get_active_crop_box(self, image_size)

    def _crop_to_visible_area(self, pil_img, reference_size=None):
        """
        Crop an image to the currently visible area.
        """
        return crop_helpers.crop_to_visible_area(self, pil_img, reference_size=reference_size)

    def update_crop(self, edge=None):
        """
        Update crop entries and refresh the preview.
        """
        crop_helpers.update_crop(self, edge=edge)

    def reset_crop(self):
        """
        Reset all crop values back to the full image.
        """
        crop_helpers.reset_crop(self)

    def apply_crop_preset(self, preset_name):
        """
        Apply a predefined aspect ratio to the visible crop area.
        """
        crop_helpers.apply_crop_preset(self, preset_name)

    def commit_crop_entry(self, edge):
        """
        Apply a typed crop size, clamping it to the image bounds.
        """
        crop_helpers.commit_crop_entry(self, edge)

    def begin_bulk_update(self):
        """
        Temporarily suspend preview refreshes while multiple controls are updated.
        """
        self._suspend_preview_updates = True
        self._cancel_preview_jobs()

    def end_bulk_update(self, refresh=True):
        """
        Resume preview refreshes after a batch of control updates.
        """
        self._suspend_preview_updates = False
        if refresh:
            self.request_preview_update(immediate=True)

    def request_preview_update(self, immediate=False):
        """
        Schedule or perform an interactive preview refresh.
        """
        if self._suspend_preview_updates:
            return

        self.history.schedule_commit()
        self.refresh_effect_order_list()
        self.refresh_mask_steps_list()

        if self.is_video_mode:
            self._refresh_video_intensity_controls()

        if immediate:
            self._cancel_preview_jobs()
            self.apply_pipeline()
            return

        # A newer change replaces the pending full-quality render.
        if self._pending_full_job is not None:
            self.root.after_cancel(self._pending_full_job)
            self._pending_full_job = None
        # Throttle, not debounce: a render already scheduled reads the newest
        # values when it runs, so the preview keeps updating while dragging.
        if self._pending_preview_job is None:
            rapid = (time.perf_counter() - self._last_preview_shown) * 1000 < self.draft_rapid_ms
            self._pending_preview_job = self.root.after(self.preview_delay_ms, self._run_scheduled_preview, rapid)

    def _cancel_preview_jobs(self):
        for name in ("_pending_preview_job", "_pending_full_job"):
            job = getattr(self, name)
            if job is not None:
                self.root.after_cancel(job)
                setattr(self, name, None)

    def _run_scheduled_preview(self, rapid=False):
        """
        Execute the deferred preview render: a quick draft while a control is
        still being dragged over slow effects, otherwise the full preview.
        """
        self._pending_preview_job = None
        if self._suspend_preview_updates:
            return
        if self.manual_blend_enabled:
            self.apply_pipeline()  # databending updates its status label while rendering: UI thread only
        elif rapid and self._last_full_render_ms >= self.draft_min_render_ms and self._draft_looks_right():
            self.preview_renderer.request(draft_scale=self.draft_scale)
            self._pending_full_job = self.root.after(self.draft_settle_ms, self._run_full_preview)
        else:
            self.preview_renderer.request()

    # Effects whose fine detail (single-pixel dots, edges, lines, grain) a
    # half-size draft can't draw, so the draft would look different.
    DRAFT_UNSAFE_STEPS = frozenset({"dither", "neon", "halftone", "scanlines", "grain", "noise"})

    def _draft_looks_right(self):
        """True when every active effect looks the same in a half-size draft."""
        values = self._collect_effect_values()
        return not any(step.key in self.DRAFT_UNSAFE_STEPS and step.in_use(values)
                       for step in CORE_STEPS + FINISH_STEPS)

    def _run_full_preview(self):
        self._pending_full_job = None
        if self._suspend_preview_updates:
            return
        if self.manual_blend_enabled:
            self.apply_pipeline()
        else:
            self.preview_renderer.request()

    def _show_background_preview(self, image, layers, draft_scale, elapsed_ms):
        """Show a preview rendered by the background worker (UI thread)."""
        if image is None:
            return
        if layers is not None:
            self._mask_layers = layers
        self.pipeline_image = image
        self.display_image(image)
        self._last_preview_shown = time.perf_counter()
        if not draft_scale:
            self._last_full_render_ms = elapsed_ms

    def _crt_effects_enabled(self):
        """
        Return True when any CRT control is active.
        """
        return any([
            int(self.curvature_slider.get()) > 0,
            int(self.distortion_slider.get()) > 0,
            int(self.glow_slider.get()) > 0,
            int(self.noise_slider.get()) > 0,
            int(self.scanline_slider.get()) > 0,
            int(self.rgb_shift_slider.get()) > 0,
            int(self.vignette_slider.get()) > 0,
        ])

    def _get_canvas_size(self):
        """
        Return the preview canvas size. UI thread only.
        """
        self.canvas.update_idletasks()
        return (max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height()))

    def update_export_compression(self, _=None):
        """
        Refresh the preview when the export compression style changes.
        """
        self.request_preview_update()

    def apply_export_compression(self, img):
        """
        Apply the selected export compression profile to an image.
        """
        profile = self.export_compression_var.get() if hasattr(self, 'export_compression_var') else "No Compression"
        return image_effects.apply_export_compression(img, profile)

    def _detect_native_format(self):
        """
        Detect the native image format from the loaded source path or converter.
        Returns a PIL-compatible format string (e.g. 'JPEG', 'PNG', 'BMP').
        """
        ext_to_fmt = {
            ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG",
            ".bmp": "BMP", ".gif": "GIF", ".webp": "WebP",
            ".tiff": "TIFF", ".tif": "TIFF", ".heif": "HEIF",
        }
        # If image was converted via the Image Converter, honour that format
        if self.image_source_path is None and self.image_object is not None:
            name = self.image_object.name or ""
            ext = os.path.splitext(name)[1].lower()
            if ext in ext_to_fmt:
                return ext_to_fmt[ext]
        # Use source file extension
        if self.image_source_path:
            ext = os.path.splitext(self.image_source_path)[1].lower()
            if ext in ext_to_fmt:
                return ext_to_fmt[ext]
        return "BMP"

    def _get_manual_blend_seed_bytes(self):
        """
        Return source bytes used to initialize the databend text editor.
        Auto-detects and uses the native encoding of the currently loaded image.
        """
        max_bytes = 262144
        fmt = self._detect_native_format()
        self.manual_blend_format_var.set(fmt)

        def encode_compact(source_image):
            if source_image is None:
                return b""

            if fmt in ("JPEG", "WebP"):
                working = source_image.convert("RGB")
            else:
                working = source_image.convert("RGBA")

            save_kwargs = {"format": fmt}
            if fmt == "JPEG":
                save_kwargs["optimize"] = False
            elif fmt == "WebP":
                save_kwargs["quality"] = 80

            for quality in (90, 84, 78, 70, 62):
                for scale in (1.0, 0.85, 0.7, 0.55):
                    if scale < 1.0:
                        new_size = (
                            max(1, int(working.size[0] * scale)),
                            max(1, int(working.size[1] * scale)),
                        )
                        candidate = working.resize(new_size, Image.LANCZOS)
                    else:
                        candidate = working

                    buffer = BytesIO()
                    kw = dict(save_kwargs)
                    if fmt in ("JPEG", "WebP"):
                        kw["quality"] = quality
                    candidate.save(buffer, **kw)
                    data = buffer.getvalue()
                    if len(data) <= max_bytes:
                        return data

            buffer = BytesIO()
            kw = dict(save_kwargs)
            if fmt in ("JPEG", "WebP"):
                kw["quality"] = 55
            working.save(buffer, **kw)
            return buffer.getvalue()

        rendered = None
        if self.current_pil_image is not None:
            previous_enabled = self.manual_blend_enabled
            previous_live = self.manual_blend_live_editing
            try:
                self.manual_blend_enabled = False
                self.manual_blend_live_editing = False
                rendered = self.render_current_image(for_preview=False)
            finally:
                self.manual_blend_enabled = previous_enabled
                self.manual_blend_live_editing = previous_live

        if rendered is not None:
            data = encode_compact(rendered)
            if data:
                return data

        if self.current_pil_image is not None:
            data = encode_compact(self.current_pil_image)
            if data:
                return data

        return b""

    def _format_manual_blend_bytes(self, data, mode=None):
        """
        Render byte data as editable text based on the selected encoding mode.
        """
        if not data:
            return ""

        if mode is None:
            mode = self.manual_blend_encoding_var.get() if hasattr(self, "manual_blend_encoding_var") else "Hex"

        if mode == "Latin-1 Text":
            return data.decode("latin-1", errors="ignore")

        if mode == "UTF-8 Text":
            return data.decode("utf-8", errors="replace")

        if mode == "Base64":
            import base64
            encoded = base64.b64encode(data).decode("ascii")
            chunk = 76
            return "\n".join(encoded[index:index + chunk] for index in range(0, len(encoded), chunk))

        per_line = 32
        lines = []
        for start in range(0, len(data), per_line):
            chunk = data[start:start + per_line]
            lines.append(" ".join(f"{byte:02x}" for byte in chunk))
        return "\n".join(lines)

    def _parse_manual_blend_text(self, text, mode=None):
        """
        Parse edited text into bytes using the selected encoding mode.
        """
        if mode is None:
            mode = self.manual_blend_encoding_var.get() if hasattr(self, "manual_blend_encoding_var") else "Hex"

        if mode == "Latin-1 Text":
            return text.encode("latin-1", errors="ignore")

        if mode == "UTF-8 Text":
            return text.encode("utf-8")

        if mode == "Base64":
            import base64
            compact = "".join(ch for ch in text if ch not in " \n\t\r")
            if compact == "":
                return b""
            return base64.b64decode(compact, validate=True)

        compact = "".join(ch for ch in text if ch not in " \n\t\r")
        if compact == "":
            return b""
        if len(compact) % 2 != 0:
            raise ValueError("Hex text length must be even.")
        return bytes.fromhex(compact)

    def _decode_image_bytes(self, data):
        """
        Decode image bytes tolerantly and return an RGBA PIL image, or None.
        Uses LOAD_TRUNCATED_IMAGES so partially-corrupted files still render.
        """
        if not data:
            return None

        try:
            decoded = Image.open(BytesIO(data))
            decoded.load()
            return decoded.convert("RGBA")
        except Exception:
            pass

        # Second attempt: strip trailing garbage and retry
        try:
            buf = BytesIO(data)
            decoded = Image.open(buf)
            # Force partial load — PIL may still produce pixels
            try:
                decoded.load()
            except Exception:
                pass
            if decoded.size[0] > 0 and decoded.size[1] > 0:
                return decoded.convert("RGBA")
        except Exception:
            pass

        return None

    def _databend_bytes_with_payload(self, base_bytes, payload_bytes, frame_index=0):
        """
        Apply payload bytes onto encoded image bytes while preserving header safety.
        """
        if not base_bytes:
            return payload_bytes

        output = bytearray(base_bytes)
        if not payload_bytes:
            return bytes(output)

        keep_header = min(1024, max(64, len(output) // 20))
        if len(output) <= keep_header:
            return bytes(output)

        payload = np.frombuffer(payload_bytes, dtype=np.uint8)
        if payload.size == 0:
            return bytes(output)

        body = np.frombuffer(bytes(output[keep_header:]), dtype=np.uint8).copy()
        offset = int((frame_index * 73) % payload.size)
        shifted = np.roll(payload, -offset)
        stream = np.resize(shifted, body.size)
        body = np.bitwise_xor(body, stream)
        output[keep_header:] = body.tobytes()
        return bytes(output)

    @staticmethod
    def _mutate_bytes(data, operation, chunk_size, header_skip):
        """
        Apply a single byte-mutation operation to data, skipping the header.
        All randomness is un-seeded (different every call).
        """
        import random as _rand

        buf = bytearray(data)
        start = min(header_skip, len(buf))
        body_len = len(buf) - start
        if body_len < 1:
            return bytes(buf)
        n = min(chunk_size, body_len)

        if operation == "Randomize":
            pos = _rand.randint(start, start + body_len - n)
            buf[pos:pos + n] = bytes(_rand.getrandbits(8) for _ in range(n))

        elif operation == "Reverse":
            pos = _rand.randint(start, start + body_len - n)
            buf[pos:pos + n] = buf[pos:pos + n][::-1]

        elif operation == "Repeat Fill":
            pos = _rand.randint(start, start + body_len - n)
            k = max(1, n // 8)
            pattern = buf[pos:pos + k]
            if pattern:
                filled = (pattern * ((n // len(pattern)) + 1))[:n]
                buf[pos:pos + n] = filled

        elif operation == "Zero Out":
            pos = _rand.randint(start, start + body_len - n)
            buf[pos:pos + n] = b"\x00" * n

        elif operation == "Delete":
            pos = _rand.randint(start, start + body_len - n)
            del buf[pos:pos + n]

        elif operation == "Insert Noise":
            pos = _rand.randint(start, start + body_len)
            noise = bytes(_rand.getrandbits(8) for _ in range(n))
            buf[pos:pos] = noise

        elif operation == "Replace":
            pos = _rand.randint(start, start + body_len - n)
            buf[pos:pos + n] = bytes(_rand.getrandbits(8) for _ in range(n))

        elif operation == "Move":
            pos_a = _rand.randint(start, start + body_len - n)
            chunk = bytes(buf[pos_a:pos_a + n])
            del buf[pos_a:pos_a + n]
            new_body_len = len(buf) - start
            if new_body_len < 1:
                pos_b = start
            else:
                pos_b = _rand.randint(start, start + new_body_len)
            buf[pos_b:pos_b] = chunk

        return bytes(buf)

    def _interpret_raw_pixels(self, data, reference_img):
        """
        Interpret raw byte data as pixel values mapped onto the reference image
        dimensions. This always produces a visible result regardless of how
        corrupted the data is — the glitch-tool "last resort" approach.
        """
        h, w = reference_img.size[1], reference_img.size[0]
        pixels_needed = h * w * 3
        raw = np.frombuffer(data, dtype=np.uint8)
        if raw.size == 0:
            return None
        # Tile/truncate to fill the pixel grid
        if raw.size < pixels_needed:
            raw = np.resize(raw, pixels_needed)
        else:
            raw = raw[:pixels_needed]
        rgb = raw.reshape((h, w, 3))
        return Image.fromarray(rgb, mode="RGB").convert("RGBA")

    def _apply_manual_blending(self, img, frame_index=0):
        """
        Apply databend effect by decoding the edited bytes directly as an image.
        Falls back to raw-pixel interpretation so the user always sees a result.
        """
        if img is None or not self.manual_blend_enabled:
            return img

        if not self.manual_blend_bytes:
            if self.manual_blend_live_editing:
                self.manual_blend_status_var.set("Empty — load bytes to start databending")
            return img

        fmt = self.manual_blend_format_var.get() if hasattr(self, "manual_blend_format_var") else "BMP"
        nbytes = len(self.manual_blend_bytes)
        arr = np.array(img.convert("RGBA"), copy=True)

        result = self._decode_image_bytes(self.manual_blend_bytes)
        if result is not None:
            if result.size != img.size:
                result = result.resize(img.size, Image.LANCZOS)
            if arr.ndim == 3 and arr.shape[2] >= 4:
                alpha = Image.fromarray(arr[..., 3], mode="L")
                result.putalpha(alpha)
            self.manual_blend_status_var.set(
                f"Active — {fmt} decoded OK • {nbytes} bytes"
            )
            return result.convert(img.mode)

        # Format-level decode failed — show the corrupted bytes as raw pixels
        raw_result = self._interpret_raw_pixels(self.manual_blend_bytes, img)
        if raw_result is not None:
            if raw_result.size != img.size:
                raw_result = raw_result.resize(img.size, Image.LANCZOS)
            if arr.ndim == 3 and arr.shape[2] >= 4:
                alpha = Image.fromarray(arr[..., 3], mode="L")
                raw_result.putalpha(alpha)
            self.manual_blend_status_var.set(
                f"Active — raw pixel fallback • {fmt} header broken • {nbytes} bytes"
            )
            return raw_result.convert(img.mode)

        self.manual_blend_status_var.set(
            f"Decode failed — bytes are not valid {fmt} • {nbytes} bytes"
        )
        return img

    def _apply_xor_databend(self, img, payload_bytes, frame_index=0):
        """
        XOR-based byte databending for automated/non-editing effects.
        Encodes img as JPEG, XORs with payload, and attempts to decode.
        Returns the original image if decode fails.
        """
        if img is None or not payload_bytes:
            return img

        base_buffer = BytesIO()
        img.convert("RGB").save(base_buffer, format="JPEG", quality=84, optimize=False)
        base_bytes = base_buffer.getvalue()
        databent_bytes = self._databend_bytes_with_payload(base_bytes, payload_bytes, frame_index=frame_index)
        decoded = self._decode_image_bytes(databent_bytes)

        if decoded is not None:
            arr = np.array(img.convert("RGBA"), copy=True)
            if decoded.size != img.size:
                decoded = decoded.resize(img.size, Image.LANCZOS)
            if arr.ndim == 3 and arr.shape[2] >= 4:
                alpha = Image.fromarray(arr[..., 3], mode="L")
                decoded.putalpha(alpha)
            return decoded.convert(img.mode)
        return img

    def disable_manual_blending(self):
        """
        Disable manual blending and refresh preview.
        """
        self.manual_blend_enabled = False
        self.manual_blend_live_editing = False
        self.manual_blend_bytes = b""
        self.manual_blend_source_bytes = b""
        self.manual_blend_status_var.set("Databend disabled.")
        self.request_preview_update(immediate=True)

    def apply_manual_blending(self):
        """
        Commit the current moshed preview as the new working source image.
        """
        if self.current_pil_image is None:
            messagebox.showerror("Error", "No media loaded.")
            return

        final_image = self.render_current_image(for_preview=False)
        if final_image is None:
            messagebox.showerror("Error", "Unable to apply databend.")
            return

        baked = final_image.convert("RGBA")
        self.current_pil_image = baked
        self.image_source_path = None
        self.image_object = ImageObject(
            name=self.image_object.name if self.image_object is not None else "Manual Blend",
            size=baked.size,
            pixel_array=np.array(baked),
        )

        self.manual_blend_enabled = False
        self.manual_blend_live_editing = False
        self.manual_blend_bytes = b""
        self.manual_blend_source_bytes = b""
        self.manual_blend_status_var.set("Databend applied to source.")
        self.pipeline_image = baked.copy()
        self.display_image(baked)

    def convert_image_format(self):
        """
        Re-encode the current result in the chosen format (keeping that format's
        compression artifacts) and use it as the new working image.
        """
        if self.current_pil_image is None:
            messagebox.showerror("Error", "No image loaded to convert.")
            return

        target_format = self.convert_format_var.get()
        self.convert_status_var.set(f"Converting to {target_format}...")
        self.root.update_idletasks()
        try:
            final_image = self.render_current_image(for_preview=False)
            if final_image is None:
                raise ValueError("Unable to render the current image.")
            converted_image = export_helpers.reencode(final_image, target_format)
        except Exception as exc:
            messagebox.showerror("Error", f"Conversion failed:\n{exc}")
            self.convert_status_var.set("Conversion failed.")
            return

        self.current_pil_image = converted_image
        self.image_source_path = None
        old_name = self.image_object.name if self.image_object else "Converted"
        self.image_object = ImageObject(
            name=os.path.splitext(old_name)[0] + export_helpers.CONVERT_FORMATS[target_format][1],
            size=converted_image.size,
            pixel_array=np.array(converted_image),
        )
        self.pipeline_image = converted_image.copy()
        self.display_image(converted_image)
        self.convert_status_var.set(f"Converted to {target_format} successfully.")

    def _apply_manual_blend_editor_changes(self):
        """
        Parse editor text and apply databend payload.
        """
        self._manual_blend_pending_job = None
        if self.manual_blend_text_widget is None:
            return

        mode = self.manual_blend_encoding_var.get() if hasattr(self, "manual_blend_encoding_var") else "Hex"
        fmt = self.manual_blend_format_var.get() if hasattr(self, "manual_blend_format_var") else "BMP"
        raw_text = self.manual_blend_text_widget.get("1.0", "end-1c")
        try:
            parsed = self._parse_manual_blend_text(raw_text, mode=mode)
        except Exception as exc:
            self.manual_blend_status_var.set(f"Databend parse error ({mode}): {exc}")
            return

        self.manual_blend_bytes = parsed
        self.manual_blend_enabled = True
        self.manual_blend_live_editing = True

        nbytes = len(parsed)
        if nbytes == 0:
            self.manual_blend_status_var.set("Empty — load bytes to start databending")
        else:
            result = self._decode_image_bytes(parsed)
            if result is not None:
                self.manual_blend_status_var.set(
                    f"Active — {fmt} decoded OK • {nbytes} bytes"
                )
            else:
                self.manual_blend_status_var.set(
                    f"Active — raw pixel fallback • {fmt} header broken • {nbytes} bytes"
                )

        self.request_preview_update()

    def _schedule_manual_blend_text_parse(self, _event=None):
        """
        Debounce text parsing for live preview updates.
        """
        if self._manual_blend_pending_job is not None:
            self.root.after_cancel(self._manual_blend_pending_job)
        self._manual_blend_pending_job = self.root.after(120, self._apply_manual_blend_editor_changes)

    def open_manual_blend_editor(self):
        """
        Open the built-in text editor used for manual byte blending.
        """
        seed_bytes = self._get_manual_blend_seed_bytes()
        if not seed_bytes:
            messagebox.showerror("Error", "Load an image or video before opening the databend editor.")
            return

        self.manual_blend_source_bytes = seed_bytes

        if self.manual_blend_editor_window is not None and self.manual_blend_editor_window.winfo_exists():
            self.manual_blend_editor_window.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("Databend Editor")
        win.configure(bg=self.theme["panel"])
        win.geometry("960x740")
        self.manual_blend_editor_window = win

        tk.Label(
            win,
            text="Edit data below. Changes are applied live to the preview.",
            fg=self.theme["muted"],
            bg=self.theme["panel"],
            anchor="w",
        ).pack(fill=tk.X, padx=12, pady=(12, 6))

        mode_row = tk.Frame(win, bg=self.theme["panel"])
        mode_row.pack(fill=tk.X, padx=12, pady=(0, 6))
        tk.Label(
            mode_row,
            text="Encoding",
            fg=self.theme["text"],
            bg=self.theme["panel"],
            anchor="w",
        ).pack(side=tk.LEFT)
        encoding_menu = tk.OptionMenu(
            mode_row,
            self.manual_blend_encoding_var,
            "Hex",
            "Latin-1 Text",
            "UTF-8 Text",
            "Base64",
        )
        self._style_option_menu(encoding_menu)
        encoding_menu.pack(side=tk.LEFT, padx=(8, 0))

        # Display detected native format (read-only)
        tk.Label(
            mode_row,
            text="Format",
            fg=self.theme["text"],
            bg=self.theme["panel"],
            anchor="w",
        ).pack(side=tk.LEFT, padx=(16, 0))
        tk.Label(
            mode_row,
            textvariable=self.manual_blend_format_var,
            fg=self.theme["muted"],
            bg=self.theme["panel"],
            anchor="w",
        ).pack(side=tk.LEFT, padx=(8, 0))

        # Update header skip based on detected format
        self.manual_blend_header_skip = self.manual_blend_header_sizes.get(
            self.manual_blend_format_var.get(), 512
        )

        # Controls row — chunk size and header skip
        controls_row = tk.Frame(win, bg=self.theme["panel"])
        controls_row.pack(fill=tk.X, padx=12, pady=(0, 6))

        tk.Label(
            controls_row, text="Chunk Size",
            fg=self.theme["text"], bg=self.theme["panel"],
        ).pack(side=tk.LEFT)
        self._chunk_size_var = tk.StringVar(value=str(self.manual_blend_chunk_size))
        chunk_entry = tk.Entry(
            controls_row, textvariable=self._chunk_size_var, width=6,
            bg=self.theme["field"], fg=self.theme["text"],
            insertbackground=self.theme["text"], relief=tk.SUNKEN, bd=2,
        )
        chunk_entry.pack(side=tk.LEFT, padx=(4, 0))

        def on_chunk_size_change(*_):
            try:
                val = int(self._chunk_size_var.get())
                self.manual_blend_chunk_size = max(8, min(4096, val))
            except ValueError:
                pass
        self._chunk_size_var.trace_add("write", on_chunk_size_change)

        tk.Label(
            controls_row, text="Header Skip",
            fg=self.theme["text"], bg=self.theme["panel"],
        ).pack(side=tk.LEFT, padx=(16, 0))
        self._header_skip_var = tk.StringVar(value=str(self.manual_blend_header_skip))
        header_entry = tk.Entry(
            controls_row, textvariable=self._header_skip_var, width=6,
            bg=self.theme["field"], fg=self.theme["text"],
            insertbackground=self.theme["text"], relief=tk.SUNKEN, bd=2,
        )
        header_entry.pack(side=tk.LEFT, padx=(4, 0))

        def on_header_skip_change(*_):
            try:
                val = int(self._header_skip_var.get())
                self.manual_blend_header_skip = max(0, val)
            except ValueError:
                pass
        self._header_skip_var.trace_add("write", on_header_skip_change)

        tk.Label(
            controls_row, text="Iterations",
            fg=self.theme["text"], bg=self.theme["panel"],
        ).pack(side=tk.LEFT, padx=(16, 0))
        self._iterations_var = tk.StringVar(value="5")
        iterations_spin = tk.Spinbox(
            controls_row, from_=1, to=50, textvariable=self._iterations_var, width=4,
            bg=self.theme["field"], fg=self.theme["text"],
            insertbackground=self.theme["text"], relief=tk.SUNKEN, bd=2,
            buttonbackground=self.theme["panel"],
        )
        iterations_spin.pack(side=tk.LEFT, padx=(4, 0))
        # Operation buttons row — byte mutation tools
        ops_row = tk.Frame(win, bg=self.theme["panel"])
        ops_row.pack(fill=tk.X, padx=12, pady=(0, 6))

        self._selected_operation = tk.StringVar(value="Randomize")
        operations = [
            "Randomize", "Reverse", "Repeat Fill", "Zero Out",
            "Delete", "Insert Noise", "Replace", "Move",
        ]

        def apply_operation(op=None):
            if self.manual_blend_text_widget is None:
                return
            if op is None:
                op = self._selected_operation.get()
            self._selected_operation.set(op)
            mode = self.manual_blend_encoding_var.get()
            raw_text = self.manual_blend_text_widget.get("1.0", "end-1c")
            try:
                current_bytes = self._parse_manual_blend_text(raw_text, mode=mode)
            except Exception:
                return
            mutated = self._mutate_bytes(
                current_bytes, op, self.manual_blend_chunk_size, self.manual_blend_header_skip
            )
            self.manual_blend_text_widget.delete("1.0", tk.END)
            self.manual_blend_text_widget.insert("1.0", self._format_manual_blend_bytes(mutated, mode=mode))
            self._schedule_manual_blend_text_parse()

        for op_name in operations:
            tk.Button(
                ops_row, text=op_name,
                command=lambda o=op_name: apply_operation(o),
                **self._button_style(self.theme["button"]),
            ).pack(side=tk.LEFT, padx=(0, 4))

        def glitch_n_times():
            if self.manual_blend_text_widget is None:
                return
            try:
                n = max(1, min(50, int(self._iterations_var.get())))
            except ValueError:
                n = 5
            op = self._selected_operation.get()
            mode = self.manual_blend_encoding_var.get()
            raw_text = self.manual_blend_text_widget.get("1.0", "end-1c")
            try:
                current_bytes = self._parse_manual_blend_text(raw_text, mode=mode)
            except Exception:
                return
            for _ in range(n):
                current_bytes = self._mutate_bytes(
                    current_bytes, op, self.manual_blend_chunk_size, self.manual_blend_header_skip
                )
            self.manual_blend_text_widget.delete("1.0", tk.END)
            self.manual_blend_text_widget.insert("1.0", self._format_manual_blend_bytes(current_bytes, mode=mode))
            self._schedule_manual_blend_text_parse()

        tk.Button(
            ops_row, text="Glitch!",
            command=glitch_n_times,
            **self._button_style(self.theme["accent_soft"]),
        ).pack(side=tk.LEFT, padx=(8, 0))

        editor_wrap = tk.Frame(win, bg=self.theme["panel"])
        editor_wrap.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))

        y_scroll = tk.Scrollbar(editor_wrap, orient=tk.VERTICAL)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget = tk.Text(
            editor_wrap,
            wrap=tk.NONE,
            bg=self.theme["field"],
            fg=self.theme["text"],
            insertbackground=self.theme["text"],
            relief=tk.SUNKEN,
            bd=2,
            yscrollcommand=y_scroll.set,
            padx=8,
            pady=8,
        )
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        y_scroll.configure(command=text_widget.yview)

        self.manual_blend_text_widget = text_widget
        self.manual_blend_live_editing = True
        if self.manual_blend_enabled and self.manual_blend_bytes:
            initial_bytes = self.manual_blend_bytes
        else:
            initial_bytes = seed_bytes

        text_widget.insert("1.0", self._format_manual_blend_bytes(initial_bytes))
        text_widget.bind("<KeyRelease>", self._schedule_manual_blend_text_parse)

        if self.manual_blend_encoding_trace_id is not None:
            try:
                self.manual_blend_encoding_var.trace_remove("write", self.manual_blend_encoding_trace_id)
            except Exception:
                pass
            self.manual_blend_encoding_trace_id = None

        last_mode = [self.manual_blend_encoding_var.get()]

        def on_encoding_change(*_args):
            if self.manual_blend_text_widget is None:
                return
            current_text = self.manual_blend_text_widget.get("1.0", "end-1c")
            previous_mode = last_mode[0]
            current_mode = self.manual_blend_encoding_var.get()
            try:
                current_bytes = self._parse_manual_blend_text(current_text, mode=previous_mode)
            except Exception:
                current_bytes = self.manual_blend_bytes if self.manual_blend_bytes else self._get_manual_blend_seed_bytes()
            self.manual_blend_text_widget.delete("1.0", tk.END)
            self.manual_blend_text_widget.insert("1.0", self._format_manual_blend_bytes(current_bytes, mode=current_mode))
            last_mode[0] = current_mode
            self._schedule_manual_blend_text_parse()

        self.manual_blend_encoding_trace_id = self.manual_blend_encoding_var.trace_add("write", on_encoding_change)

        button_row = tk.Frame(win, bg=self.theme["panel"])
        button_row.pack(fill=tk.X, padx=12, pady=(0, 12))

        def reset_to_source():
            source_bytes = self._get_manual_blend_seed_bytes()
            text_widget.delete("1.0", tk.END)
            text_widget.insert("1.0", self._format_manual_blend_bytes(source_bytes))
            self._schedule_manual_blend_text_parse()

        tk.Button(
            button_row,
            text="Reset To Source",
            command=reset_to_source,
            **self._button_style(self.theme["button"])
        ).pack(side=tk.LEFT)

        tk.Button(
            button_row,
            text="Disable",
            command=self.disable_manual_blending,
            **self._button_style(self.theme["button_alt"])
        ).pack(side=tk.LEFT, padx=(8, 0))

        tk.Button(
            button_row,
            text="Apply",
            command=self.apply_manual_blending,
            **self._button_style(self.theme["accent_soft"])
        ).pack(side=tk.LEFT, padx=(8, 0))

        tk.Button(
            button_row,
            text="Close",
            command=lambda: on_close(),
            **self._button_style(self.theme["button"])
        ).pack(side=tk.RIGHT)

        def on_close():
            if self.manual_blend_encoding_trace_id is not None:
                try:
                    self.manual_blend_encoding_var.trace_remove("write", self.manual_blend_encoding_trace_id)
                except Exception:
                    pass
                self.manual_blend_encoding_trace_id = None
            self.manual_blend_live_editing = False
            self.manual_blend_editor_window = None
            self.manual_blend_text_widget = None
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", on_close)
        self._schedule_manual_blend_text_parse()

    def _modulate_video_effect_values(self, frame_index, base_values):
        """
        Return effect values modulated by Intensity controls for a video frame index.
        """
        return render_pipeline_helpers.modulate_video_effect_values(self, frame_index, base_values)

    def _render_frame_with_values(self, source_image, effect_values, for_preview=False, frame_index=0):
        """
        Render a single frame (image or video frame) using supplied effect values.
        """
        return render_pipeline_helpers.render_frame_with_values(
            self,
            source_image,
            effect_values,
            for_preview=for_preview,
            frame_index=frame_index,
        )

    def render_current_image(self, for_preview=False, draft_scale=None):
        """
        Render the current image using the active controls: preview size when
        `for_preview` (smaller still with `draft_scale`), else full size.
        """
        return render_pipeline_helpers.render_current_image(self, for_preview=for_preview, draft_scale=draft_scale)

    def apply_pipeline(self, draft_scale=None):
        """
        Render and show the preview. Full renders are timed, to decide when
        dragging a control should show quicker drafts.
        """
        self.preview_renderer.cancel()  # a direct render replaces any background one
        start = time.perf_counter()
        render_pipeline_helpers.apply_pipeline(self, draft_scale=draft_scale)
        self._last_preview_shown = time.perf_counter()
        if not draft_scale:
            self._last_full_render_ms = (self._last_preview_shown - start) * 1000

    def _trigger_preview_update(self, _=None):
        self.request_preview_update()

    def update_effects(self, _=None):
        self._trigger_preview_update()

    def update_colorize(self, _=None):
        self._trigger_preview_update()

    def update_confuser(self, _=None):
        """
        Updates the confuser effects (blur and color reduction) based on the sliders.
        """
        # Re-run the full pipeline so confuser effects are applied in sequence
        self._trigger_preview_update()

    def update_crt(self, _=None):
        """
        Updates the CRT effects.
        """
        self._trigger_preview_update()

    def update_bending(self, _=None):
        """
        Updates the databending effect.
        """
        self._trigger_preview_update()

    def update_datamosh(self, _=None):
        """
        Updates the datamoshing effect.
        """
        self._trigger_preview_update()

    def upload_blend_image(self):
        """
        Uploads an image to be used as the blend overlay.
        """
        path = filedialog.askopenfilename(title="Select an Image to Blend", filetypes=[("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp")])
        if not path:
            return
        try:
            img = Image.open(path).convert("RGBA")
            self.blend_image_pil = img
            self.blend_filename_var.set(os.path.basename(path))
            self.request_preview_update(immediate=True)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load blend image: {e}")

    def update_blend(self, _=None):
        """
        Re-run pipeline when blend slider changes.
        """
        self._trigger_preview_update()

    def reset_pipeline(self):
        """
        Resets the pipeline to the original image.
        """
        self.pipeline_image = None
        self.request_preview_update(immediate=True)

    def upload_image(self):
        # Use root.after to decouple the dialog from the button event
        self.root.after(50, self._execute_upload)

    def _is_video_path(self, path):
        return media_io_helpers.is_video_path(path)

    def _close_video_preview_window(self):
        media_io_helpers.close_video_preview_window(self)

    def _read_video_source_snapshot(self, file_path):
        return media_io_helpers.read_video_source_snapshot(file_path)

    def _apply_loaded_media(self, file_path, img, is_video_mode, video_fps=12.0, video_frame_count=0, select_intensity_tab=False):
        media_io_helpers.apply_loaded_media(
            self,
            file_path,
            img,
            is_video_mode,
            video_fps=video_fps,
            video_frame_count=video_frame_count,
            select_intensity_tab=select_intensity_tab,
        )

    def _load_image_file(self, file_path):
        self._close_video_preview_window()
        img = Image.open(file_path).convert("RGBA")
        self._apply_loaded_media(file_path, img, is_video_mode=False)

    def _load_video_file(self, file_path):
        self._close_video_preview_window()
        img, fps, frame_count = self._read_video_source_snapshot(file_path)
        self._apply_loaded_media(
            file_path,
            img,
            is_video_mode=True,
            video_fps=fps,
            video_frame_count=frame_count,
            select_intensity_tab=True,
        )

    def _execute_upload(self):
        media_io_helpers.execute_upload(self)

    def _iter_video_frames(self):
        """
        Yield source video frames as RGBA PIL images.
        """
        if not self.video_source_path:
            return

        reader = imageio.get_reader(self.video_source_path)
        try:
            for frame in reader:
                yield Image.fromarray(frame).convert("RGBA")
        finally:
            reader.close()

    def _render_video_preview_frames(self, max_frames=90):
        """
        Render a lightweight processed frame list for in-app video preview playback.
        """
        if not self.is_video_mode or not self.video_source_path:
            return []

        base_values = self._collect_effect_values()
        rendered = []
        for index, frame in enumerate(self._iter_video_frames()):
            if index >= max_frames:
                break
            frame_values = self._modulate_video_effect_values(index, base_values)
            processed = self._render_frame_with_values(frame, frame_values, for_preview=True, frame_index=index)
            if processed is not None:
                rendered.append(processed)

        return rendered

    def _run_video_preview_loop(self):
        """
        Advance preview playback in the video preview window.
        """
        if self.video_preview_window is None or not self.video_preview_window.winfo_exists():
            return
        if not self.video_preview_images:
            return

        self.video_preview_index = (self.video_preview_index + 1) % len(self.video_preview_images)
        self.video_preview_label.configure(image=self.video_preview_images[self.video_preview_index])
        frame_delay = max(16, int(round(1000.0 / max(1.0, min(self.video_fps, 30.0)))))
        self.video_preview_window.after(frame_delay, self._run_video_preview_loop)

    def open_video_preview_window(self):
        """
        Open a window that plays a processed preview of the current video settings.
        """
        if not self.is_video_mode or not self.video_source_path:
            messagebox.showerror("Error", "Load a video before opening video preview.")
            return

        try:
            frames = self._render_video_preview_frames(max_frames=90)
        except Exception as exc:
            messagebox.showerror("Error", f"Unable to render video preview: {exc}")
            return

        if not frames:
            messagebox.showerror("Error", "No preview frames could be rendered.")
            return

        if self.video_preview_window is not None and self.video_preview_window.winfo_exists():
            self.video_preview_window.destroy()

        win = tk.Toplevel(self.root)
        win.title("Video Preview")
        win.configure(bg=self.theme["panel"])
        win.geometry("760x560")
        self.video_preview_window = win

        label = tk.Label(win, bg="#000000")
        label.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 8))
        self.video_preview_label = label

        footer = tk.Label(
            win,
            text=f"Showing first {len(frames)} rendered frame(s) at up to 30 fps.",
            fg=self.theme["muted"],
            bg=self.theme["panel"],
            anchor="w",
        )
        footer.pack(fill=tk.X, padx=12, pady=(0, 12))

        self.video_preview_images = [ImageTk.PhotoImage(frame) for frame in frames]
        self.video_preview_index = 0
        self.video_preview_label.configure(image=self.video_preview_images[0])
        self._run_video_preview_loop()

    def export_video_from_dialog(self):
        """
        Open save dialog and export the processed video.
        """
        if not self.is_video_mode or not self.video_source_path:
            messagebox.showerror("Error", "Load a video before exporting.")
            return

        file_path = self._ask_save_file(
            title="Export Video",
            defaultextension=".mp4",
            filetypes=[("MP4 Video", "*.mp4")],
            initialfile="Pixelation_Video.mp4",
        )
        if not file_path:
            return

        video_export_helpers.start_video_export(self, file_path)

    def open_fullsize_preview(self):
        """
        Render the current image at full resolution and display it in a new window.
        The window fits the image to the screen, with scrollbars for larger images.
        """
        if self.image_object is None or self.current_pil_image is None:
            messagebox.showerror("Error", "No image loaded.")
            return

        full_img = self.render_current_image(for_preview=False)
        if full_img is None:
            messagebox.showerror("Error", "Unable to render full-size preview.")
            return

        win = tk.Toplevel(self.root)
        win.title(f"Full Size Preview — {full_img.size[0]} × {full_img.size[1]} px")
        win.configure(bg=self.theme["bg"])

        screen_w = win.winfo_screenwidth()
        screen_h = win.winfo_screenheight()
        max_w = max(200, int(screen_w * 0.88))
        max_h = max(200, int(screen_h * 0.88))

        img_w, img_h = full_img.size
        scale = min(max_w / img_w, max_h / img_h, 1.0)
        disp_w = max(1, int(img_w * scale))
        disp_h = max(1, int(img_h * scale))

        display_img = full_img.resize((disp_w, disp_h), Image.LANCZOS) if scale < 1.0 else full_img

        tk_img = ImageTk.PhotoImage(display_img)

        frame = tk.Frame(win, bg=self.theme["bg"])
        frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        canvas = tk.Canvas(frame, bg="#000000", bd=0, highlightthickness=0,
                           width=disp_w, height=disp_h)
        scroll_x = tk.Scrollbar(frame, orient=tk.HORIZONTAL, command=canvas.xview)
        scroll_y = tk.Scrollbar(frame, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(xscrollcommand=scroll_x.set, yscrollcommand=scroll_y.set,
                         scrollregion=(0, 0, disp_w, disp_h))

        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        canvas.create_image(0, 0, anchor=tk.NW, image=tk_img)
        canvas._tk_img_ref = tk_img  # keep reference alive

        size_label = tk.Label(
            win,
            text=f"Full resolution: {img_w} × {img_h} px"
            + (f"  (displayed at {disp_w} × {disp_h} px)" if scale < 1.0 else ""),
            fg=self.theme["muted"],
            bg=self.theme["bg"],
            font=self.font(10),
        )
        size_label.pack(pady=(0, 8))

        win.update_idletasks()
        win_w = min(disp_w + 32, max_w)
        win_h = min(disp_h + 80, max_h)
        x = max(0, (screen_w - win_w) // 2)
        y = max(0, (screen_h - win_h) // 2)
        win.geometry(f"{win_w}x{win_h}+{x}+{y}")

    def display_image(self, img):
        if img is None:
            self.tk_img = None
            self._render_empty_preview()
            self._update_preview_metadata()
            return

        self.canvas.update_idletasks() # Ensure canvas dimensions are updated
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        img_width, img_height = img.size
        ratio = min(canvas_width / img_width, canvas_height / img_height, 1.0)
        new_width = max(1, int(img_width * ratio))
        new_height = max(1, int(img_height * ratio))
        resized_img = img.resize((new_width, new_height), Image.LANCZOS)
        self._display_rect = ((canvas_width - new_width) / 2, (canvas_height - new_height) / 2, new_width, new_height)
        if not self._comparing:
            resized_img = mask_helpers.display_overlay(self, resized_img)

        self._split_images = None
        if self.split_view_var.get() and not self._comparing and self.current_pil_image is not None:
            before = self._crop_to_visible_area(self.current_pil_image).convert("RGBA")
            self._split_images = (before.resize(resized_img.size, Image.LANCZOS), resized_img.convert("RGBA"))
            self._draw_split_view()
        else:
            self._draw_preview(resized_img)
        self._update_preview_metadata(rendered_size=img.size)

    def _draw_preview(self, pil_img):
        """Show an image (already at display size) centered on the preview canvas."""
        self.tk_img = ImageTk.PhotoImage(pil_img)
        self.canvas.delete("all")
        self.canvas.create_image(self.canvas.winfo_width() / 2, self.canvas.winfo_height() / 2,
                                 anchor=tk.CENTER, image=self.tk_img)

    def _split_view_origin(self):
        """Top-left canvas position of the split-view image."""
        width, height = self._split_images[1].size
        return (self.canvas.winfo_width() / 2 - width / 2, self.canvas.winfo_height() / 2 - height / 2)

    def _draw_split_view(self):
        """Original on the left of the divider, result on the right."""
        before, after = self._split_images
        width, height = after.size
        divider = int(round(width * self._split_pos))
        shown = after.copy()
        if divider > 0:
            shown.paste(before.crop((0, 0, divider, height)), (0, 0))
        self._draw_preview(shown)

        left, top = self._split_view_origin()
        x = left + divider
        self.canvas.create_line(x, top, x, top + height, fill=self.theme["accent"], width=2)
        for text, anchor, tx in (("BEFORE", tk.NW, left + 6), ("AFTER", tk.NE, left + width - 6)):
            label = self.canvas.create_text(tx, top + 6, text=text, anchor=anchor,
                                            fill="#ffffff", font=self.font(9, heavy=True))
            x0, y0, x1, y1 = self.canvas.bbox(label)
            box = self.canvas.create_rectangle(x0 - 4, y0 - 2, x1 + 4, y1 + 2, fill="#000000", outline="")
            self.canvas.tag_lower(box, label)

    # ---------------------------------------------------------- mask

    MASK_SLIDERS = ("mask_size_slider", "mask_softness_slider", "mask_threshold_slider")

    def mask_state(self):
        return (self.mask_image, bool(self.mask_enabled_var.get()), bool(self.mask_invert_var.get()),
                bool(self.mask_only_var.get()), self.mask_steps)

    def restore_mask_state(self, state):
        self.mask_image, enabled, invert, only, self.mask_steps = state
        self.mask_enabled_var.set(enabled)
        self.mask_invert_var.set(invert)
        self.mask_only_var.set(only)
        self._mask_from_brightness = False
        self._mask_steps_signature = None
        self.refresh_mask_steps_list()

    def toggle_mask_step(self, key, on):
        self.mask_steps = self.mask_steps | {key} if on else self.mask_steps - {key}
        self.request_preview_update(immediate=True)

    def refresh_mask_steps_list(self):
        """List the effects in use, each with a box for "the mask applies to it"."""
        frame = getattr(self, "mask_steps_list", None)
        if frame is None or not frame.winfo_exists():
            return
        if not self.mask_only_var.get():
            if self._mask_steps_signature != "off":
                self._mask_steps_signature = "off"
                for child in frame.winfo_children():
                    child.destroy()
            return
        values = self._collect_effect_values()
        steps = [step for step in (*ordered_steps(CORE_STEPS, values["effect_order"]), *FINISH_STEPS)
                 if step.in_use(values)]
        signature = tuple(step.key for step in steps)
        if self._mask_steps_signature == signature:
            return
        self._mask_steps_signature = signature
        for child in frame.winfo_children():
            child.destroy()
        panel, fg = self.theme["panel"], self.theme["text"]
        if not steps:
            tk.Label(frame, text="Turn on an effect to choose it here.", fg=self.theme["muted"],
                     bg=panel, anchor="w").pack(fill=tk.X)
            return
        columns = (tk.Frame(frame, bg=panel), tk.Frame(frame, bg=panel))
        for column in columns:
            column.pack(side=tk.LEFT, fill=tk.X, expand=True, anchor="n")
        for index, step in enumerate(steps):
            var = tk.BooleanVar(value=step.key in self.mask_steps)
            tk.Checkbutton(
                columns[index % 2], text=step.label, variable=var, anchor="w",
                command=lambda key=step.key, v=var: self.toggle_mask_step(key, v.get()),
                bg=panel, fg=fg, activebackground=panel, activeforeground=fg, selectcolor=self.theme["field"],
            ).pack(fill=tk.X)

    def _painting(self):
        return self.mask_paint_var.get() and self.current_pil_image is not None

    def _on_canvas_press(self, event):
        if self._painting():
            mask_helpers.begin_stroke(self, event)
        else:
            self._drag_split_view(event)

    def _on_canvas_drag(self, event):
        if self._stroke_last is not None:
            mask_helpers.continue_stroke(self, event)
        else:
            self._drag_split_view(event)
        self._draw_brush_cursor(event)

    def _on_canvas_release(self, event):
        mask_helpers.end_stroke(self, event)

    def _draw_brush_cursor(self, event=None):
        self.canvas.delete("brush_cursor")
        if event is None or not self._painting():
            return
        radius = self.mask_size_slider.get() / 2.0
        self.canvas.create_oval(event.x - radius, event.y - radius, event.x + radius, event.y + radius,
                                outline=self.theme["accent"], tags="brush_cursor")

    def _style_paint_button(self):
        button = getattr(self, "paint_button", None)
        if button is None or not button.winfo_exists():
            return
        on = self.mask_paint_var.get()
        button.configure(text="Paint on Preview: On" if on else "Paint on Preview: Off",
                         **self._small_button_style(self.theme["accent_soft"] if on else None))
        self.canvas.configure(cursor="crosshair" if on else "")

    def toggle_mask_painting(self):
        self.mask_paint_var.set(not self.mask_paint_var.get())
        self._style_paint_button()

    def update_mask_view(self, _=None):
        """Show Mask changed: redraw the preview only."""
        if self.pipeline_image is not None and not self._comparing:
            self.display_image(self.pipeline_image)

    def _drag_split_view(self, event):
        if self._split_images is None:
            return
        left, _top = self._split_view_origin()
        width = self._split_images[1].size[0]
        self._split_pos = min(1.0, max(0.0, (event.x - left) / max(1, width)))
        self._draw_split_view()

    def _style_split_button(self):
        on = self.split_view_var.get()
        self.split_button.configure(
            text="Split View: On" if on else "Split View: Off",
            **self._small_button_style(self.theme["accent_soft"] if on else None),
        )

    def toggle_split_view(self):
        """Show before/after side by side with a draggable divider."""
        self.split_view_var.set(not self.split_view_var.get())
        self._style_split_button()
        if self.pipeline_image is not None and not self._comparing:
            self.display_image(self.pipeline_image)

    # ---------------------------------------------------------- effect order

    def refresh_effect_order_list(self):
        """Rebuild the Effect Order list when the effects in use or their order change."""
        frame = getattr(self, "effect_order_list", None)
        if frame is None or not frame.winfo_exists():
            return
        values = self._collect_effect_values()
        steps = [step for step in ordered_steps(CORE_STEPS, values["effect_order"]) if step.in_use(values)]
        signature = (tuple(step.key for step in steps), values["effect_order"])
        if getattr(frame, "_signature", None) == signature:
            return
        frame._signature = signature
        for child in frame.winfo_children():
            child.destroy()
        self.reset_order_button.configure(state=tk.NORMAL if values["effect_order"] else tk.DISABLED)

        panel = self.theme["panel"]
        if not steps:
            tk.Label(frame, text="Turn on an effect to change its order.", fg=self.theme["muted"],
                     bg=panel, anchor="w").pack(fill=tk.X)
            return
        arrow = dict(self._small_button_style(), padx=8, pady=0)
        for index, step in enumerate(steps):
            row = tk.Frame(frame, bg=panel)
            row.pack(fill=tk.X, pady=1)
            last = index == len(steps) - 1
            tk.Button(row, text="\u25bc", state=tk.DISABLED if last else tk.NORMAL,
                      command=lambda key=step.key: self.move_effect(key, 1), **arrow).pack(side=tk.RIGHT)
            tk.Button(row, text="\u25b2", state=tk.DISABLED if index == 0 else tk.NORMAL,
                      command=lambda key=step.key: self.move_effect(key, -1), **arrow).pack(side=tk.RIGHT, padx=(0, 4))
            tk.Label(row, text=f"{index + 1}. {step.label}", fg=self.theme["text"], bg=panel,
                     anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

    def move_effect(self, key, direction):
        """Move an effect one place earlier (-1) or later (+1) among the effects in use."""
        values = self._collect_effect_values()
        order = move_step(CORE_STEPS, values["effect_order"], key, direction, values)
        self.effect_order_var.set("" if order == [step.key for step in CORE_STEPS] else ",".join(order))
        self.request_preview_update(immediate=True)

    def reset_effect_order(self):
        if self.effect_order_var.get():
            self.effect_order_var.set("")
            self.request_preview_update(immediate=True)

    def _on_preview_resize(self, _event=None):
        """
        Re-render the preview at the new size when the window is resized.
        """
        if self.image_object is not None and not self._comparing:
            self.request_preview_update()

    def _bind_shortcuts(self):
        """
        Keyboard shortcuts. They are skipped while typing in a text field,
        so those keep their own undo/paste behavior.
        """
        mod = "Command" if self.is_macos else "Control"
        shortcuts = [
            (f"<{mod}-z>", self.undo),
            (f"<{mod}-Z>", self.redo),
            (f"<{mod}-y>", self.redo),
            (f"<{mod}-v>", self.paste_image),
            ("<KeyPress-c>", self.show_original),
            ("<KeyRelease-c>", self.show_result),
        ]
        for sequence, handler in shortcuts:
            self.root.bind_all(sequence, lambda event, fn=handler: self._run_shortcut(event, fn))

        # Mouse wheel scrolls the control tab under the pointer.
        self.root.bind_all("<MouseWheel>", self._on_mouse_wheel)
        self.root.bind_all("<Button-4>", lambda e: self._scroll_tab_under(e, -1))
        self.root.bind_all("<Button-5>", lambda e: self._scroll_tab_under(e, 1))

    def _on_mouse_wheel(self, event):
        if event.delta:
            steps = -1 if event.delta > 0 else 1
            self._scroll_tab_under(event, steps * max(1, abs(event.delta) // 120))

    def _scroll_tab_under(self, event, steps):
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            if widget in self._scroll_canvases:
                if widget.yview() != (0.0, 1.0):
                    widget.yview_scroll(steps, "units")
                return
            widget = widget.master

    def _run_shortcut(self, event, handler):
        try:
            widget_class = event.widget.winfo_class()
        except (AttributeError, tk.TclError):
            widget_class = ""
        if widget_class in ("Entry", "TEntry", "Text", "Spinbox", "TSpinbox"):
            return None
        if self.root.grab_current() is not None:
            return None  # a dialog (e.g. video export) is open
        handler()
        return "break"

    def save_preset(self):
        """
        Save every effect setting (and the glitch seed) as a preset file.
        """
        name = simpledialog.askstring("Save Preset", "Preset name:", initialvalue="My Look", parent=self.root)
        if not name or not name.strip():
            return
        name = name.strip()
        safe_stem = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in name).strip() or "Preset"
        file_path = self._ask_save_file(
            title="Save Preset",
            defaultextension=".json",
            filetypes=[("Pixelation Preset", "*.json")],
            initialfile=f"{safe_stem}.json",
        )
        if not file_path:
            return
        try:
            settings_helpers.save_preset(self, file_path, name)
        except OSError as exc:
            messagebox.showerror("Error", f"Failed to save preset: {exc}")
            return
        messagebox.showinfo("Preset Saved", f"Saved \"{name}\" to {file_path}")

    def load_preset(self):
        """
        Apply a saved preset. Loading counts as one undo step.
        """
        file_path = filedialog.askopenfilename(
            title="Load Preset",
            initialdir=self._default_output_dir(),
            filetypes=[("Pixelation Preset", "*.json"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        try:
            _name, settings = settings_helpers.load_preset(file_path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Error", f"Couldn't load preset: {exc}")
            return
        settings_helpers.apply_effect_settings(self, settings)
        self.history.commit()

    def apply_look(self, name):
        """Apply a built-in look from the Looks menu (one undo step), keeping the glitch seed."""
        if name in looks.LOOKS:
            # Start from defaults, but keep the user's effect order and save style.
            base = settings_helpers.default_effect_settings(self)
            for key in ("effect_order_var", "export_compression_var"):
                base[key] = getattr(self, key).get()
            settings_helpers.apply_effect_settings(self, looks.look_settings(name, base))
            self.history.commit()
        self.looks_var.set(ui_builders.LOOKS_PROMPT)

    def _enable_drop_target(self, widgets):
        return media_io_helpers.enable_drop_target(self, widgets)

    def paste_image(self, _event=None):
        media_io_helpers.paste_from_clipboard(self)

    def undo(self, _event=None):
        self.history.undo()

    def redo(self, _event=None):
        self.history.redo()

    def show_original(self, _event=None):
        """
        Show the unedited image while the compare button or C key is held.
        """
        if self._comparing or self.current_pil_image is None:
            return
        self._comparing = True
        self.display_image(self._crop_to_visible_area(self.current_pil_image))

    def show_result(self, _event=None):
        if not self._comparing:
            return
        self._comparing = False
        self.display_image(self.pipeline_image)

    @staticmethod
    def _new_effect_seed():
        return int.from_bytes(os.urandom(4), "little")

    def reroll_glitch_seed(self):
        """
        Pick a new random pattern for jitter, block shift, pixel sort,
        random pixels and noise, keeping all slider values.
        """
        self.effect_seed = self._new_effect_seed()
        self.request_preview_update(immediate=True)

    def randomize_effects(self):
        """
        Randomizes all effect sliders to create a unique combination of effects.
        """
        import random
        # Randomize only the parameters enabled in settings
        def get(key):
            enabled = key in self.randomize_settings and self.randomize_settings[key].get()
            return enabled and not self._randomize_group_locked(key)

        self.begin_bulk_update()
        try:
            # Pixelate group
            if get('pixel_scale'):
                self.pixel_slider.set(random.uniform(0.01, 1.0))
            if get('jitter'):
                self.jitter_slider.set(random.randint(0, 100))
            if get('block'):
                self.block_slider.set(random.randint(0, 100))
            if get('sort'):
                self.sort_slider.set(random.randint(0, 100))

            # Colorize group
            if get('hue'):
                self.hue_slider.set(random.randint(-180, 180))
            if get('saturation'):
                self.saturation_slider.set(random.uniform(0.0, 2.0))
            if get('contrast'):
                self.contrast_slider.set(random.uniform(0.5, 2.0))
            if get('invert'):
                self.invert_state.set(random.choice([True, False]))

            # Random pixels
            if get('random_pixels'):
                self.random_pixel_slider.set(random.uniform(0.0, 1.0))

            # Confuser group
            if get('blur'):
                self.blur_slider.set(random.randint(0, 10))
            if get('color_reducer'):
                self.color_reducer_slider.set(random.randint(2, 256))
            if get('legacy_collapse'):
                self.legacy_color_slider.set(random.randint(2, 256))
            if get('bending'):
                self.bend_slider.set(random.randint(0, 75))
                self.bend_mode_var.set(random.choice(["Byte Shift", "Byte Swap", "Repeat Burst"]))
            if get('datamosh'):
                self.datamosh_slider.set(random.randint(0, 80))
                self.datamosh_mode_var.set(random.choice(["AVI Style", "P-Frame Smear", "Block Echo", "Reverse"]))

            # CRT group
            if get('curvature'):
                self.curvature_slider.set(random.randint(0, 65))
            if get('distortion'):
                self.distortion_slider.set(random.randint(0, 55))
            if get('glow'):
                self.glow_slider.set(random.randint(0, 60))
            if get('noise'):
                self.noise_slider.set(random.randint(0, 35))
            if get('scanlines'):
                self.scanline_slider.set(random.randint(0, 85))
            if get('rgb_shift'):
                self.rgb_shift_slider.set(random.randint(0, 6))
            if get('vignette'):
                self.vignette_slider.set(random.randint(0, 65))

            # Retro FX
            if get('dither'):
                self.dither_mode_var.set(random.choice(image_effects.DITHER_MODES))
                self.dither_levels_slider.set(random.randint(2, 4))
                self.dither_size_slider.set(random.randint(1, 4))
            if get('vhs'):
                self.vhs_slider.set(random.randint(0, 70))
            if get('channel_swap'):
                self.channel_swap_var.set(random.choice(list(image_effects.CHANNEL_SWAPS)))

            # Distort
            if get('wave'):
                self.wave_mode_var.set(random.choice(image_effects.WAVE_MODES))
                self.wave_slider.set(random.randint(0, 50))
                self.wave_length_slider.set(random.randint(10, 160))
            if get('mirror'):
                self.mirror_mode_var.set(random.choice(image_effects.MIRROR_MODES))
            if get('drag'):
                self.drag_dir_var.set(random.choice(image_effects.DRAG_DIRECTIONS))
                self.drag_slider.set(random.randint(0, 40))
            if get('tile'):
                self.tile_mode_var.set(random.choice(image_effects.TILE_MODES))
                self.tile_slider.set(random.randint(0, 60))
                self.tile_size_slider.set(random.randint(16, 120))
            if get('jpeg_loss'):
                self.jpeg_loss_slider.set(random.randint(0, 70))
            if get('bit_crush'):
                self.bit_crush_slider.set(random.randint(0, 5))
                self.xor_mode_var.set(random.choice(image_effects.XOR_MODES))
            if get('interlace'):
                self.interlace_slider.set(random.randint(0, 40))
                self.interlace_size_slider.set(random.randint(1, 6))
            if get('psort'):
                self.psort_mode_var.set(random.choice(image_effects.SORT_BY))
                low = random.randint(0, 160)
                self.psort_low_slider.set(low)
                self.psort_high_slider.set(random.randint(low + 40, 255))
                self.psort_angle_slider.set(random.choice([0, 0, 90, 180, 270, random.randint(0, 359)]))
                self.psort_span_slider.set(random.choice([0, random.randint(20, 300)]))

            # Style
            if get('gmap'):
                self.gmap_mode_var.set(random.choice(list(image_effects.GRADIENTS)))
                self.gmap_slider.set(random.randint(40, 100))
            if get('palette_map'):
                self.palette_map_var.set(random.choice(list(image_effects.PALETTES)))
            if get('halftone'):
                self.halftone_slider.set(random.choice([0, random.randint(4, 16)]))
                self.halftone_mode_var.set(random.choice(image_effects.HALFTONE_MODES))
            if get('neon'):
                self.neon_slider.set(random.randint(0, 80))
            if get('grain'):
                self.grain_slider.set(random.randint(0, 50))
            if get('leak'):
                self.leak_slider.set(random.randint(0, 70))
            if get('ascii'):
                self.ascii_slider.set(random.choice([0, random.randint(6, 14)]))
                self.ascii_mode_var.set(random.choice(image_effects.ASCII_MODES))

            # Blend
            if get('blend') and hasattr(self, 'blend_slider'):
                self.blend_slider.set(random.uniform(0.0, 1.0))

            # Export compression
            if get('compression') and hasattr(self, 'export_compression_var'):
                self.export_compression_var.set(random.choice([
                    "No Compression",
                    "Soft CCD",
                    "Compact Camera",
                    "Memory Saver",
                    "Harsh Artifacts",
                ]))

            self.effect_seed = self._new_effect_seed()
        finally:
            self.end_bulk_update(refresh=True)

    def update_random_pixels(self, _=None):
        """
        Gradually randomizes the color of random pixels based on the slider value.
        """
        # Re-run the full pipeline so randomization is persistent and composes with other effects
        self.request_preview_update()

    def open_randomize_settings(self):
        """
        Open a modal window where the user can toggle which parameters are affected by Randomize.
        """
        win = tk.Toplevel(self.root)
        win.title("Randomize Settings")
        win.configure(bg=self.theme["panel"])
        win.transient(self.root)
        win.grab_set()

        # Layout checkboxes in two columns, alphabetically
        labels = {"vhs": "VHS Tracking", "rgb_shift": "RGB Shift", "jpeg_loss": "JPEG Loss",
                  "bit_crush": "Bit Crush / XOR", "drag": "Pixel Drag", "tile": "Tile Shuffle",
                  "psort": "Pixel Sort Pro", "gmap": "Gradient Map", "palette_map": "Palette Map",
                  "neon": "Neon Edges", "grain": "Film Grain", "leak": "Light Leak", "ascii": "ASCII"}
        sorted_keys = sorted(self.randomize_settings.keys(), key=lambda key: key.replace('_', ' '))
        for index, k in enumerate(sorted_keys):
            cb = tk.Checkbutton(
                win,
                text=labels.get(k, k.replace('_', ' ').title()),
                variable=self.randomize_settings[k],
                bg=self.theme["panel"],
                fg=self.theme["text"],
                activebackground=self.theme["panel"],
                activeforeground=self.theme["text"],
                selectcolor=self.theme["field"],
            )
            cb.grid(row=index // 2, column=index % 2, sticky='w', padx=10, pady=2)

        # Buttons
        btn_frame = tk.Frame(win, bg=self.theme["panel"])
        btn_frame.grid(row=(len(sorted_keys) + 1) // 2 + 1, column=0, columnspan=2, pady=10)

        def select_all():
            for v in self.randomize_settings.values():
                v.set(True)

        def deselect_all():
            for v in self.randomize_settings.values():
                v.set(False)

        tk.Button(btn_frame, text="Select All", command=select_all, **self._button_style(self.theme["button"])).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Deselect All", command=deselect_all, **self._button_style(self.theme["button"])).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Close", command=win.destroy, **self._button_style(self.theme["button_alt"])).pack(side=tk.LEFT, padx=5)

    def toggle_invert(self):
        """
        Toggles the invert effect on the image.
        """
        # Variable is already updated by the Checkbutton; just re-run the pipeline
        self.request_preview_update()

    def select_folder(self):
        """
        Opens a dialog to select a folder and updates the folder path.
        """
        folder_selected = filedialog.askdirectory(title="Select Folder")
        if folder_selected:
            self.folder_path.set(folder_selected)

    def _resolve_output_folder(self):
        return export_helpers.resolve_output_folder(self)

    def _next_available_png_path(self, folder, base_name):
        return export_helpers.next_available_png_path(folder, base_name)

    def save_image(self):
        """
        Saves the current image to the selected folder.
        """
        if self.image_object is None:
            messagebox.showerror("Error", "No image to save.")
            return

        folder = self._resolve_output_folder()
        if not folder:
            messagebox.showerror("Error", "No folder selected.")
            return

        # Prompt for filename (without extension)
        default_name = "Pixelation_Output"
        name = simpledialog.askstring("Save As", "Enter file name (without extension):", initialvalue=default_name)
        if not name:
            return
        name = name.strip()
        if name == "":
            messagebox.showerror("Error", "Invalid file name.")
            return

        file_path = self._next_available_png_path(folder, name)
        factor = export_helpers.export_scale_factor(self)
        size_error = export_helpers.check_export_size(self.current_pil_image.size, factor)
        if size_error:
            messagebox.showerror("Error", size_error)
            return

        try:
            final_image = self.render_current_image(for_preview=False)
            if final_image is None:
                messagebox.showerror("Error", "No image to save.")
                return
            self.full_resolution_image = final_image
            export_helpers.upscale_for_export(final_image, factor).save(file_path)
            messagebox.showinfo("Success", f"Image saved to {file_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save image: {e}")

    def save_before_after(self):
        """Save the original and the result in one image, for sharing."""
        if self.image_object is None or self.current_pil_image is None or self.is_video_mode:
            messagebox.showerror("Error", "Load an image first.")
            return
        factor = export_helpers.export_scale_factor(self)
        size = self._crop_to_visible_area(self.current_pil_image).size
        sheet_size = (size[0], size[1] * 2) if size[0] > size[1] else (size[0] * 2, size[1])
        size_error = export_helpers.check_export_size(sheet_size, factor)
        if size_error:
            messagebox.showerror("Error", size_error)
            return
        file_path = export_helpers.ask_save_file(
            self, "Save Before/After", ".png",
            [("PNG Image", "*.png"), ("JPEG Image", "*.jpg *.jpeg")], "Pixelation_Before_After.png")
        if not file_path:
            return

        def export():
            after = self.render_current_image(for_preview=False)
            if after is None:
                raise ValueError("nothing to render")
            before = self._crop_to_visible_area(self.current_pil_image)
            sheet = export_helpers.before_after_image(before, after, divider_color=self.theme["accent"])
            export_helpers.upscale_for_export(sheet, factor).save(file_path)

        export_helpers.run_export_with_feedback(
            export, "Failed to save before/after image", f"Before/after image saved to {file_path}")

    def save_as(self):
        """
        Save the current media: image as PNG or video as MP4.
        """
        if self.is_video_mode:
            self.export_video_from_dialog()
            return

        self.save_image()

    # ------------------------------------------------------------------
    # Batch Processing
    # ------------------------------------------------------------------

    SUPPORTED_BATCH_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".gif", ".webp"}

    def batch_browse_folder(self):
        """
        Open a directory picker and populate the batch folder path.
        """
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            self.batch_folder_var.set(folder)
            self.batch_status_var.set("Folder selected. Press 'Run Batch' to start.")
            self.batch_progress_var.set(0.0)

    def run_batch_processing(self):
        """
        Start batch processing in a background thread.
        """
        import threading

        if self.current_pil_image is None:
            messagebox.showerror("Error", "Load an image first so current glitch settings are applied.")
            return

        folder = self.batch_folder_var.get()
        if not folder or not os.path.isdir(folder):
            messagebox.showerror("Error", "Select a valid source folder first.")
            return

        # Prevent duplicate runs
        if self._batch_worker is not None and self._batch_worker.is_alive():
            messagebox.showinfo("Batch", "A batch job is already running.")
            return

        self.batch_run_button.configure(state=tk.DISABLED)
        self.batch_status_var.set("Scanning folder…")
        self.batch_progress_var.set(0.0)

        # Read everything Tk-related here, on the UI thread.
        effect_values = self._collect_effect_values()
        canvas_size = self._get_canvas_size()

        self._batch_worker = threading.Thread(
            target=self._batch_worker_run,
            args=(folder, effect_values, canvas_size),
            daemon=True,
        )
        self._batch_worker.start()

    def _batch_worker_run(self, folder, effect_values, canvas_size):
        """
        Background worker: scan, process and save. Progress is pushed to the
        UI thread via root.after().
        """
        def ui(fn):
            self.root.after(0, fn)

        try:
            image_files = [
                os.path.join(folder, f)
                for f in os.listdir(folder)
                if os.path.splitext(f)[1].lower() in self.SUPPORTED_BATCH_EXTENSIONS
            ]

            if not image_files:
                ui(lambda: self.batch_status_var.set("No supported images found in folder."))
                ui(lambda: self.batch_run_button.configure(state=tk.NORMAL))
                return

            output_dir = os.path.join(folder, "glitched_outputs")
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)

            total = len(image_files)
            ui(lambda: self.batch_status_var.set(f"Found {total} image(s). Processing…"))

            for index, src_path in enumerate(image_files):
                try:
                    src_img = Image.open(src_path).convert("RGBA")

                    result = render_pipeline_helpers.render_frame_with_values(
                        self, src_img, effect_values, for_preview=False,
                        canvas_size=canvas_size, reference_size=src_img.size,
                    )

                    if result is None:
                        result = src_img

                    # Keep original format
                    ext = os.path.splitext(src_path)[1].lower()
                    out_name = os.path.splitext(os.path.basename(src_path))[0] + "_glitched" + ext
                    out_path = os.path.join(output_dir, out_name)

                    pil_format_map = {
                        ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG",
                        ".bmp": "BMP", ".tiff": "TIFF", ".tif": "TIFF",
                        ".gif": "GIF", ".webp": "WebP",
                    }
                    save_fmt = pil_format_map.get(ext, "PNG")
                    if save_fmt in ("JPEG",):
                        result = result.convert("RGB")
                    elif save_fmt == "GIF":
                        result = result.convert("P", palette=Image.ADAPTIVE)
                    elif save_fmt in ("BMP", "TIFF"):
                        result = result.convert("RGB")

                    result.save(out_path, format=save_fmt)

                except Exception as exc:
                    print(f"Batch: skipping {src_path}: {exc}")

                progress = ((index + 1) / total) * 100
                i_snapshot = index + 1
                ui(lambda p=progress, i=i_snapshot: (
                    self.batch_progress_var.set(p),
                    self.batch_status_var.set(f"Processing {i}/{total}…"),
                ))

            ui(lambda: self.batch_status_var.set(
                f"Done — {total} image(s) saved to glitched_outputs/"
            ))
            ui(lambda: self.batch_progress_var.set(100.0))

        except Exception as exc:
            msg = str(exc)
            ui(lambda: self.batch_status_var.set(f"Batch error: {msg}"))
        finally:
            ui(lambda: getattr(self, "batch_run_button", None) and self.batch_run_button.configure(state=tk.NORMAL))


if __name__ == "__main__":
    error_log.install()
    root = tk.Tk()
    try:
        app = App(root)
    except Exception:
        error_log.write_exception(*sys.exc_info(), "startup")
        messagebox.showerror(
            "Pixelation couldn't start",
            f"Something went wrong while starting. The details are saved in:\n{error_log.log_path()}")
        sys.exit(1)
    root.mainloop()