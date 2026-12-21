import io
import os

from PIL import Image, ImageDraw, ImageFont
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


def before_after_image(before, after, divider_color="#ff2a2a"):
    """
    The original and the result in one image, with BEFORE/AFTER tags: side by
    side, or top and bottom for wide images so the result isn't too wide.
    """
    before = before.convert("RGB").resize(after.size, Image.LANCZOS) if before.size != after.size \
        else before.convert("RGB")
    after = after.convert("RGB")
    width, height = after.size
    stacked = width > height
    gap = max(2, round(min(width, height) / 120))
    if stacked:
        sheet = Image.new("RGB", (width, height * 2 + gap), divider_color)
        positions = ((0, 0), (0, height + gap))
    else:
        sheet = Image.new("RGB", (width * 2 + gap, height), divider_color)
        positions = ((0, 0), (width + gap, 0))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=max(12, round(min(width, height) / 28)))
    pad = max(4, round(min(width, height) / 60))
    for image, (x, y), text, fill, ink in ((before, positions[0], "BEFORE", "#0a0a0c", "#f5f5f7"),
                                            (after, positions[1], "AFTER", divider_color, "#0a0a0c")):
        sheet.paste(image, (x, y))
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        box = (x + pad, y + pad, x + pad * 3 + right - left, y + pad * 3 + bottom - top)
        draw.rectangle(box, fill=fill)
        draw.text((box[0] + pad - left, box[1] + pad - top), text, font=font, fill=ink)
    return sheet


# Image Converter: menu name -> (Pillow format, file extension).
CONVERT_FORMATS = {
    "PNG": ("PNG", ".png"), "JPEG": ("JPEG", ".jpg"), "BMP": ("BMP", ".bmp"),
    "TIFF": ("TIFF", ".tiff"), "WebP": ("WEBP", ".webp"), "HEIF": ("HEIF", ".heif"),
}


def reencode(image, menu_name, quality=95):
    """Save the image in another format and read it back, keeping that format's artifacts."""
    pil_format, _ext = CONVERT_FORMATS[menu_name]
    if pil_format == "HEIF":
        import pillow_heif
        pillow_heif.register_heif_opener()
    image = image.convert("RGB" if pil_format in ("JPEG", "BMP", "HEIF") else "RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format=pil_format, quality=quality)
    buffer.seek(0)
    with Image.open(buffer) as converted:
        return converted.convert("RGBA")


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
