"""Render the interactive preview on a background thread.

The window stays responsive while effects run: the UI thread hands over a
job (the image, the effect values and the canvas size, all read on the UI
thread), a worker renders it, and the UI thread shows the result. Only the
newest job matters: a job waiting to start is replaced by a newer one. A
finished render is shown if it is newer than the one on screen (so the
preview keeps moving while a slider is dragged), and dropped if the image
changed or a direct render happened since it was requested.
"""

import queue
import threading
import time
import traceback

from engine import effects, pipeline
from utils import crop as crop_helpers
from utils import error_log

POLL_MS = 15


class _Fixed:
    """Stands in for a slider whose value was read on the UI thread."""
    def __init__(self, value):
        self._value = value

    def get(self):
        return self._value


class RenderSnapshot:
    """
    The app as the renderer sees it, with every Tk value it needs read on the
    UI thread up front: Tk widgets may only be touched from the UI thread.
    Everything else (images, effect seed) is looked up on the app itself.
    """
    def __init__(self, app):
        self._app = app
        self._crop_margins = app._crop_margin_values()
        self._compression = app.export_compression_var.get()
        self.blend_slider = _Fixed(float(app.blend_slider.get()))

    def __getattr__(self, name):
        return getattr(self._app, name)

    def _read_crop_margins(self, width_limit, height_limit):
        return crop_helpers.clamp_margins(self._crop_margins, width_limit, height_limit)

    def _get_active_crop_box(self, image_size):
        return crop_helpers.get_active_crop_box(self, image_size)

    def _crop_to_visible_area(self, pil_img, reference_size=None):
        return crop_helpers.crop_to_visible_area(self, pil_img, reference_size=reference_size)

    def apply_export_compression(self, img):
        return effects.apply_export_compression(img, self._compression)

    def _apply_manual_blending(self, img, frame_index=0):
        return img  # databending renders on the UI thread instead (see App._run_scheduled_preview)


class PreviewRenderer:
    def __init__(self, app):
        self.app = app
        self._generation = 0
        self._shown = 0        # generation of the render on screen
        self._last_error = None
        self._valid_after = 0  # renders requested before this are dropped
        self._job = None
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._results = queue.Queue()
        self._thread = None
        self._running = False
        self._polling = False

    def request(self, draft_scale=None):
        """Queue a render of the current controls (UI thread only)."""
        app = self.app
        if app.image_object is None or app.current_pil_image is None:
            return
        self._generation += 1
        job = {
            "generation": self._generation,
            "app": RenderSnapshot(app),
            "image": app.current_pil_image,
            "values": pipeline.preview_values(app),
            "canvas_size": app._get_canvas_size(),
            "draft_scale": draft_scale,
        }
        with self._lock:
            self._job = job
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="preview-render", daemon=True)
            self._thread.start()
        self._wake.set()
        if not self._polling:
            self._polling = True
            app.root.after(POLL_MS, self._poll)

    def cancel(self):
        """Forget queued and running renders, e.g. before a direct render (UI thread only)."""
        self._generation += 1
        self._valid_after = self._generation
        with self._lock:
            self._job = None

    @property
    def busy(self):
        return self._polling

    def _run(self):
        while True:
            self._wake.wait()
            with self._lock:
                job, self._job = self._job, None
                self._wake.clear()
                self._running = job is not None
            if job is None:
                continue
            start = time.perf_counter()
            layers = {}
            try:
                image = pipeline.render_frame_with_values(
                    job["app"], job["image"], job["values"], for_preview=True,
                    canvas_size=job["canvas_size"], draft_scale=job["draft_scale"], layers_out=layers)
                error = None
            except Exception:  # shown on the UI thread; the worker keeps running
                image, error = None, traceback.format_exc()
            elapsed_ms = (time.perf_counter() - start) * 1000
            self._results.put((job, image, layers.get("layers"), elapsed_ms, error))
            with self._lock:
                self._running = False

    def _poll(self):
        latest = None
        try:
            while True:
                latest = self._results.get_nowait()
        except queue.Empty:
            pass
        if latest is not None:
            job, image, layers, elapsed_ms, error = latest
            if error:
                if error != self._last_error:  # the same error repeats on every render while dragging
                    error_log.write(error, "preview")
                self._last_error = error
            elif (job["generation"] > max(self._shown, self._valid_after)
                  and job["image"] is self.app.current_pil_image):
                self._shown = job["generation"]
                self.app._show_background_preview(image, layers, job["draft_scale"], elapsed_ms)
        with self._lock:
            active = self._job is not None or self._running
        if active or not self._results.empty():
            try:
                self.app.root.after(POLL_MS, self._poll)
                return
            except Exception:  # the window was closed
                pass
        self._polling = False
