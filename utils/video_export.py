"""Video export that runs in the background, with progress, Cancel and audio.

The UI thread reads every setting first; the worker thread then renders
the frames and reports back through a queue, so the window stays responsive.
"""

import os
import queue
import subprocess
import tempfile
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image

from engine import pipeline


class ExportCancelled(Exception):
    pass


def _run_ffmpeg(args):
    return subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", *args],
        capture_output=True,
        text=True,
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def source_has_audio(source_path):
    # ffmpeg with no output file exits with an error but still lists the streams.
    probe = _run_ffmpeg(["-i", source_path])
    return "Audio:" in probe.stderr


def add_source_audio(silent_video_path, source_path, output_path):
    """
    Copy the audio track of `source_path` into the rendered video.
    Returns "kept", "none" (the source has no audio) or "failed".
    """
    if not source_has_audio(source_path):
        return "none"

    result = _run_ffmpeg([
        "-y", "-v", "error",
        "-i", silent_video_path,
        "-i", source_path,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        output_path,
    ])
    return "kept" if result.returncode == 0 and os.path.exists(output_path) else "failed"


def render_video_file(app, job, on_progress, cancel_event):
    """
    Worker thread: render every frame with the snapshotted settings, then
    add the source audio. Returns the audio status (see add_source_audio).
    """
    output_path = job["file_path"]
    out_dir = os.path.dirname(os.path.abspath(output_path)) or "."
    fd, silent_path = tempfile.mkstemp(prefix="pixelation_", suffix=".mp4", dir=out_dir)
    os.close(fd)

    writer = None
    reader = imageio.get_reader(job["source_path"])
    try:
        for index, frame in enumerate(reader):
            if cancel_event.is_set():
                raise ExportCancelled()

            frame_values = pipeline.modulate_video_effect_values(
                app, index, job["base_values"], intensity=job["intensity"]
            )
            processed = pipeline.render_frame_with_values(
                app,
                Image.fromarray(frame).convert("RGBA"),
                frame_values,
                for_preview=False,
                frame_index=index,
                canvas_size=job["canvas_size"],
            )
            if processed is None:
                continue

            rgb = processed.convert("RGB")
            width, height = rgb.size
            even_size = (width + (width % 2), height + (height % 2))
            if rgb.size != even_size:
                rgb = rgb.resize(even_size, Image.LANCZOS)

            if writer is None:
                writer = imageio.get_writer(
                    silent_path,
                    fps=job["fps"],
                    codec="libx264",
                    quality=8,
                    pixelformat="yuv420p",
                    macro_block_size=1,
                )
            writer.append_data(np.array(rgb))
            on_progress(index + 1)

        if writer is None:
            raise ValueError("The video has no frames to export.")
        writer.close()
        writer = None

        if cancel_event.is_set():
            raise ExportCancelled()

        audio = add_source_audio(silent_path, job["source_path"], output_path)
        if audio != "kept":
            os.replace(silent_path, output_path)
        return audio
    finally:
        reader.close()
        if writer is not None:
            writer.close()
        if os.path.exists(silent_path):
            os.remove(silent_path)


def start_video_export(app, file_path):
    """
    UI thread: snapshot the settings, show a progress window and start the worker.
    """
    worker = getattr(app, "_video_export_thread", None)
    if worker is not None and worker.is_alive():
        messagebox.showinfo("Export", "A video export is already running.")
        return

    job = {
        "file_path": file_path,
        "source_path": app.video_source_path,
        "base_values": app._collect_effect_values(),
        "intensity": pipeline.snapshot_video_intensity(app),
        "canvas_size": app._get_canvas_size(),
        "fps": max(1.0, float(app.video_fps)),
    }
    total_frames = max(0, int(app.video_frame_count or 0))

    events = queue.Queue()
    cancel_event = threading.Event()

    dialog = tk.Toplevel(app.root)
    dialog.title("Exporting Video")
    dialog.configure(bg=app.theme["panel"])
    dialog.resizable(False, False)
    dialog.transient(app.root)

    status_var = tk.StringVar(value="Starting…")
    tk.Label(
        dialog, textvariable=status_var, fg=app.theme["text"], bg=app.theme["panel"],
        anchor="w", width=44,
    ).pack(fill=tk.X, padx=16, pady=(16, 8))

    progress = ttk.Progressbar(
        dialog, length=320,
        mode="determinate" if total_frames else "indeterminate",
        maximum=max(1, total_frames),
    )
    progress.pack(fill=tk.X, padx=16)
    if not total_frames:
        progress.start(12)

    def cancel():
        cancel_event.set()
        status_var.set("Cancelling…")
        cancel_button.configure(state=tk.DISABLED)

    cancel_button = tk.Button(dialog, text="Cancel", command=cancel, **app._button_style(app.theme["button_alt"]))
    cancel_button.pack(padx=16, pady=16)
    dialog.protocol("WM_DELETE_WINDOW", cancel)
    # Block the editor while exporting, so settings can't change mid-export.
    dialog.grab_set()

    def on_progress(done):
        events.put(("progress", done))

    def run():
        try:
            events.put(("done", render_video_file(app, job, on_progress, cancel_event)))
        except ExportCancelled:
            events.put(("cancelled", None))
        except Exception as exc:
            events.put(("error", str(exc)))

    def finish():
        dialog.grab_release()
        dialog.destroy()

    def poll():
        try:
            while True:
                kind, data = events.get_nowait()
                if kind == "progress":
                    if not cancel_event.is_set():
                        if total_frames:
                            progress["value"] = min(data, total_frames)
                            status_var.set(f"Rendering frame {data} of {total_frames}…")
                        else:
                            status_var.set(f"Rendering frame {data}…")
                    continue

                finish()
                if kind == "done":
                    notes = {
                        "kept": "Audio from the original video was kept.",
                        "none": "The original video has no audio.",
                        "failed": "The audio couldn't be copied, so the video is silent.",
                    }
                    messagebox.showinfo("Success", f"Video exported to {file_path}\n\n{notes[data]}")
                elif kind == "cancelled":
                    messagebox.showinfo("Export", "Video export cancelled.")
                else:
                    messagebox.showerror("Error", f"Failed to export video: {data}")
                return
        except queue.Empty:
            pass
        dialog.after(100, poll)

    app._video_export_thread = threading.Thread(target=run, daemon=True)
    app._video_export_thread.start()
    poll()
