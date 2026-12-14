"""
Run a long job on a background thread behind a modal progress window.

The job runs as work(on_progress, cancel_event) on a worker thread and must
not touch Tk widgets. Progress and the result come back to the UI thread
through a queue that is polled with after().
"""
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk


class Cancelled(Exception):
    """Raise from a job when cancel_event is set."""


def run_with_progress(app, title, total, work, on_done, progress_text="Working {done} of {total}…",
                      cancelled_text="Cancelled.", error_text="Failed"):
    """
    UI thread. Shows the window, starts the worker and returns at once.
    `total` 0 shows an indeterminate bar. `on_done(result)` runs on the UI thread.
    Returns the worker thread.
    """
    events = queue.Queue()
    cancel_event = threading.Event()

    dialog = tk.Toplevel(app.root)
    dialog.title(title)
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
        mode="determinate" if total else "indeterminate",
        maximum=max(1, total),
    )
    progress.pack(fill=tk.X, padx=16)
    if not total:
        progress.start(12)

    def cancel():
        cancel_event.set()
        status_var.set("Cancelling…")
        cancel_button.configure(state=tk.DISABLED)

    cancel_button = tk.Button(dialog, text="Cancel", command=cancel, **app._button_style(app.theme["button_alt"]))
    cancel_button.pack(padx=16, pady=16)
    dialog.protocol("WM_DELETE_WINDOW", cancel)
    # Block the editor while the job runs, so settings can't change mid-job.
    dialog.grab_set()

    def on_progress(done):
        events.put(("progress", done))

    def run():
        try:
            events.put(("done", work(on_progress, cancel_event)))
        except Cancelled:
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
                        if total:
                            progress["value"] = min(data, total)
                        text = progress_text if total else progress_text.replace(" of {total}", "")
                        status_var.set(text.format(done=data, total=total))
                    continue

                finish()
                if kind == "done":
                    on_done(data)
                elif kind == "cancelled":
                    messagebox.showinfo(title, cancelled_text)
                else:
                    messagebox.showerror("Error", f"{error_text}: {data}")
                return
        except queue.Empty:
            pass
        dialog.after(100, poll)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    dialog.after(100, poll)
    return worker
