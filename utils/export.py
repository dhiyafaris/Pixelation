import os

from PIL import Image
from tkinter import filedialog, messagebox

# Pixel-perfect upscale on export: every pixel becomes a crisp NxN block.
EXPORT_SCALES = ("1x (original)", "2x", "4x", "8x")
MAX_EXPORT_SIDE = 16384
MAX_EXPORT_PIXELS = 500_000_000  # all frames together (about 2 GB of RGBA)


def export_scale_factor(app):
    try:
        return int(app.export_scale_var.get().split("x")[0])
    except (AttributeError, ValueError):
        return 1


def check_export_size(size, factor, frame_count=1):
    """Return an error message if the upscaled export would be too big, else None."""
    width, height = size[0] * factor, size[1] * factor
    if max(width, height) > MAX_EXPORT_SIDE or width * height * frame_count > MAX_EXPORT_PIXELS:
        return (
            f"{factor}x would make the export {width} x {height}"
            + (f" ({frame_count} frames)" if frame_count > 1 else "")
            + ", which is too big. Choose a smaller Export Size."
        )
    return None


def upscale_for_export(img, factor):
    if factor <= 1:
        return img
    return img.resize((img.width * factor, img.height * factor), Image.NEAREST)


def default_output_dir(app):
    return app.folder_path.get().strip() or os.getcwd()


def ask_save_file(app, title, defaultextension, filetypes, initialfile):
    return filedialog.asksaveasfilename(
        title=title,
        defaultextension=defaultextension,
        filetypes=filetypes,
        initialdir=default_output_dir(app),
        initialfile=initialfile,
    )


def run_export_with_feedback(export_callable, failure_message, success_message, on_success=None):
    try:
        export_callable()
    except Exception as exc:
        messagebox.showerror("Error", f"{failure_message}: {exc}")
        return False

    if on_success is not None:
        on_success()
    messagebox.showinfo("Success", success_message)
    return True


def resolve_output_folder(app):
    folder = app.folder_path.get()
    if folder:
        return folder

    folder = filedialog.askdirectory(title="Select Folder")
    if not folder:
        return None
    return folder


def next_available_png_path(folder, base_name):
    file_path = os.path.join(folder, f"{base_name}.png")
    if not os.path.exists(file_path):
        return file_path

    suffix = 1
    while True:
        candidate = os.path.join(folder, f"{base_name}_{suffix}.png")
        if not os.path.exists(candidate):
            return candidate
        suffix += 1
