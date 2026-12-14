"""Custom widgets for flat themes."""
import tkinter as tk


class FlatSlider(tk.Canvas):
    """
    A slider with a filled track and a square thumb, drawn on a canvas.
    It works like tk.Scale for what the app uses: get(), set(),
    configure(from_=, to=), `variable` and `command`.
    """

    TRACK_H = 10
    THUMB_W = 14
    HEIGHT = 20

    def __init__(self, parent, from_=0, to=100, resolution=1, variable=None, command=None,
                 fill="#ffd400", track="#1c1c1c", line="#3a3a3a", bg="#0e0e0e"):
        super().__init__(parent, height=self.HEIGHT, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._from, self._to = float(from_), float(to)
        self._resolution = float(resolution)
        self._command = command
        self._colors = {"fill": fill, "track": track, "line": line}
        self._var = variable if variable is not None else tk.DoubleVar(value=self._from)
        self._var.trace_add("write", lambda *_: self._redraw())
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Button-1>", self._on_mouse)
        self.bind("<B1-Motion>", self._on_mouse)

    # -- tk.Scale-like API ------------------------------------------------
    def get(self):
        value = float(self._var.get())
        return int(round(value)) if self._resolution >= 1 else value

    def set(self, value):
        new = self._snap(value)
        changed = new != float(self._var.get())
        self._var.set(new)
        if changed and self._command is not None:
            self._command(str(self.get()))

    def configure(self, cnf=None, **kw):
        if "from_" in kw:
            self._from = float(kw.pop("from_"))
        if "to" in kw:
            self._to = float(kw.pop("to"))
        if "command" in kw:
            self._command = kw.pop("command")
        if cnf or kw:
            super().configure(cnf, **kw)
        # Keep the value inside the new range, as tk.Scale does.
        clamped = self._snap(self._var.get())
        if clamped != float(self._var.get()):
            self.set(clamped)
        self._redraw()

    config = configure

    # -- internals --------------------------------------------------------
    def _snap(self, value):
        low, high = min(self._from, self._to), max(self._from, self._to)
        value = max(low, min(high, float(value)))
        if self._resolution > 0:
            value = self._from + round((value - self._from) / self._resolution) * self._resolution
            value = round(value, 6)
        return max(low, min(high, value))

    def _fraction(self):
        span = self._to - self._from
        if span == 0:
            return 0.0
        return max(0.0, min(1.0, (float(self._var.get()) - self._from) / span))

    def _on_mouse(self, event):
        usable = max(1, self.winfo_width() - self.THUMB_W)
        fraction = max(0.0, min(1.0, (event.x - self.THUMB_W / 2) / usable))
        self.set(self._from + fraction * (self._to - self._from))

    def _redraw(self):
        self.delete("all")
        width = self.winfo_width()
        if width <= 1:
            return
        mid = self.HEIGHT // 2
        top, bottom = mid - self.TRACK_H // 2, mid + self.TRACK_H // 2
        self.create_rectangle(0, top, width - 1, bottom, fill=self._colors["track"], outline=self._colors["line"])
        x = self.THUMB_W / 2 + self._fraction() * (width - self.THUMB_W)
        if x > 1:
            self.create_rectangle(0, top, x, bottom, fill=self._colors["fill"], outline="")
        self.create_rectangle(x - self.THUMB_W / 2, 1, x + self.THUMB_W / 2, self.HEIGHT - 1,
                              fill=self._colors["fill"], outline="")
