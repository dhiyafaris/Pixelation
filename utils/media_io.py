import os

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageGrab
from tkinter import filedialog, messagebox

from engine.image_object import ImageObject


IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v")


def is_video_path(path):
    return os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS


def is_supported_path(path):
    return os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS + VIDEO_EXTENSIONS


def _patterns(extensions):
    return " ".join(f"*{ext}" for ext in extensions)


def open_media_path(app, file_path):
    """Load an image or video file, showing an error if it fails."""
    try:
        if is_video_path(file_path):
            app._load_video_file(file_path)
        else:
            app._load_image_file(file_path)
    except Exception as exc:
        messagebox.showerror("Error", f"Failed to load media: {exc}")


def enable_drop_target(app, widgets):
    """
    Let image/video files be dropped onto `widgets`. Does nothing if the
    optional tkinterdnd2 library is missing or can't load on this system.
    """
    try:
        from tkinterdnd2 import DND_FILES, TkinterDnD
        TkinterDnD._require(app.root)
    except Exception:
        return False

    def on_drop(event):
        paths = [p for p in app.root.tk.splitlist(event.data) if is_supported_path(p)]
        if paths:
            # Load after the drop finishes, so the file manager isn't kept waiting.
            app.root.after(10, lambda: open_media_path(app, paths[0]))
        else:
            app.root.after(10, lambda: messagebox.showerror(
                "Unsupported File", "Drop an image (PNG, JPG, GIF, BMP, WebP, TIFF) or a video file."))
        return event.action

    for widget in widgets:
        widget.drop_target_register(DND_FILES)
        widget.dnd_bind("<<Drop>>", on_drop)
    return True


def paste_from_clipboard(app):
    """Load an image (or a copied image file) from the clipboard."""
    try:
        content = ImageGrab.grabclipboard()
    except Exception as exc:
        messagebox.showerror("Paste", f"Couldn't read the clipboard: {exc}")
        return

    if isinstance(content, list):
        paths = [p for p in content if isinstance(p, str) and is_supported_path(p)]
        if paths:
            open_media_path(app, paths[0])
            return
        content = None

    if not isinstance(content, Image.Image):
        messagebox.showinfo("Paste", "The clipboard doesn't contain an image.")
        return

    app._close_video_preview_window()
    apply_loaded_media(app, "Pasted image.png", content.convert("RGBA"), is_video_mode=False)
    # No file on disk: format detection falls back to the name above (PNG).
    app.image_source_path = None


def close_video_preview_window(app):
    if app.video_preview_window is not None and app.video_preview_window.winfo_exists():
        app.video_preview_window.destroy()


def read_video_source_snapshot(file_path):
    reader = imageio.get_reader(file_path)
    try:
        first = reader.get_data(0)
        meta = reader.get_meta_data() or {}
        fps = float(meta.get("fps", 12.0) or 12.0)
        frame_count = 0
        try:
            frame_count = int(meta.get("nframes", 0) or 0)
        except Exception:
            frame_count = 0
        if frame_count <= 0:
            try:
                frame_count = int(reader.count_frames())
            except Exception:
                frame_count = 0
    finally:
        reader.close()

    return Image.fromarray(first).convert("RGBA"), fps, frame_count


def apply_loaded_media(app, file_path, img, is_video_mode, video_fps=12.0, video_frame_count=0, select_intensity_tab=False):
    width, height = img.size
    pixel_array = np.array(img)

    app.image_object = ImageObject(name=os.path.basename(file_path), size=(width, height), pixel_array=pixel_array)
    app.image_source_path = file_path
    app.current_pil_image = img
    app.is_video_mode = bool(is_video_mode)
    app.video_source_path = file_path if is_video_mode else None
    app.video_frame_count = max(0, int(video_frame_count)) if is_video_mode else 0
    app.video_fps = max(1.0, float(video_fps)) if is_video_mode else 12.0

    app._sync_media_tabs()
    app._reset_controls_for_new_image()
    app.disable_manual_blending()
    if is_video_mode:
        app._refresh_video_intensity_controls(force=True)
    app._update_video_action_buttons()
    app.pipeline_image = img.copy()
    app.display_image(img)
    app.history.reset()

    if select_intensity_tab and is_video_mode:
        try:
            app.controls_notebook.select(app.intensity_tab)
        except Exception:
            pass


def execute_upload(app):
    try:
        file_path = filedialog.askopenfilename(
            title="Select an Image or Video",
            initialdir=app.last_open_dir or None,
            filetypes=[
                ("Supported Media", _patterns(IMAGE_EXTENSIONS + VIDEO_EXTENSIONS)),
                ("Image Files", _patterns(IMAGE_EXTENSIONS)),
                ("Video Files", _patterns(VIDEO_EXTENSIONS)),
            ]
        )

        if not file_path:
            return

        app.last_open_dir = os.path.dirname(file_path)
        open_media_path(app, file_path)

    except Exception as e:
        print(f"Error loading or processing media: {e}")
        messagebox.showerror("Error", f"Failed to load media: {e}")
