"""Smoke test: start the app, then render once per control setting.

Every effect slider is pushed to each end of its range, one at a time, and every
dropdown option is tried, one at a time. A render must not crash and must
keep the image size. Run it with:  python tests/smoke_test.py

It needs a display (CI runs it under xvfb). Settings are written to a temp
folder, never to your real Pixelation settings.
"""
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PIXELATION_CONFIG_DIR"] = tempfile.mkdtemp(prefix="pixelation-test-")

import tkinter as tk  # noqa: E402
from tkinter import ttk  # noqa: E402

from PIL import Image  # noqa: E402

from utils import app_config  # noqa: E402

app_config.save_config({"update_check": False})

import main  # noqa: E402
from utils import effect_settings as es  # noqa: E402
from utils import looks  # noqa: E402
from utils import mask as mask_helpers  # noqa: E402

TEST_SIZE = 192


def make_test_image(folder):
    """A small copy of example.jpg, so each render is quick."""
    path = os.path.join(folder, "small.png")
    img = Image.open(ROOT / "example.jpg").convert("RGB")
    img.thumbnail((TEST_SIZE, TEST_SIZE))
    img.save(path)
    return path, img.size


def dropdowns_by_var(app, root):
    """Map each effect dropdown's app attribute name to its list of options."""
    names = {str(getattr(app, attr)): attr for attr in es.EFFECT_VARS if hasattr(app, attr)}
    found = {}
    stack = [root]
    while stack:
        widget = stack.pop()
        stack.extend(widget.winfo_children())
        if isinstance(widget, tk.OptionMenu):
            attr = names.get(str(widget.cget("textvariable")))
            menu = widget.nametowidget(widget.cget("menu"))
            last = menu.index("end")
            options = [menu.entrycget(i, "label") for i in range(last + 1)] if last is not None else []
        elif isinstance(widget, ttk.Combobox):
            attr = names.get(str(widget.cget("textvariable")))
            options = list(widget.cget("values"))
        else:
            continue
        if attr:
            found[attr] = options
    return found


def check_mask_only(app, root, defaults):
    """An empty mask over one effect hides that effect and nothing else."""
    es.apply_effect_settings(app, {**defaults, "gmap_mode_var": "Thermal", "rgb_shift_slider": 8})
    app.mask_image = mask_helpers.new_mask(app.current_pil_image.size, 0)
    app.mask_enabled_var.set(True)
    app.mask_only_var.set(True)
    app.mask_steps = frozenset({"gmap"})
    root.update()
    masked = app.render_current_image(for_preview=False).convert("RGB").tobytes()
    app.mask_enabled_var.set(False)
    es.apply_effect_settings(app, {**defaults, "rgb_shift_slider": 8})
    root.update()
    expected = app.render_current_image(for_preview=False).convert("RGB").tobytes()
    if masked != expected:
        raise AssertionError("the masked effect still showed, or the unmasked one didn't")


def main_test():
    root = tk.Tk()
    root.withdraw()
    app = main.App(root)
    root.update()
    image_path, size = make_test_image(os.environ["PIXELATION_CONFIG_DIR"])
    app._load_image_file(image_path)
    root.update()
    defaults = es.default_effect_settings(app)

    cases = [("defaults", {})]
    for name in es.EFFECT_SLIDERS:
        slider = getattr(app, name, None)
        if slider is not None:
            for end in sorted({slider._from, slider._to}):
                cases.append((f"{name} = {end:g}", {name: end}))
    for attr, options in sorted(dropdowns_by_var(app, root).items()):
        cases.extend((f"{attr} = {option}", {attr: option}) for option in options)
    cases.append(("invert on", {"invert_state": True}))
    cases.extend((f"look {name}", look) for name, look in looks.LOOKS.items())
    if not any("_var = " in label for label, _ in cases):
        print("FAIL  no effect dropdowns found; the test can't see the app's controls")
        return 1

    failures = []
    baseline = None
    changed = 0
    start = time.perf_counter()
    for label, change in cases:
        try:
            es.apply_effect_settings(app, {**defaults, **change})
            root.update()
            result = app.render_current_image(for_preview=False)
            if result is None:
                raise AssertionError("render returned None")
            if result.size != size:
                raise AssertionError(f"size changed from {size} to {result.size}")
            pixels = result.convert("RGB").tobytes()
            if baseline is None:
                baseline = pixels
            elif pixels != baseline:
                changed += 1
        except Exception:
            failures.append(label)
            print(f"FAIL  {label}")
            traceback.print_exc()

    try:
        check_mask_only(app, root, defaults)
    except Exception:
        failures.append("mask")
        print("FAIL  mask that covers only some effects")
        traceback.print_exc()
    root.destroy()

    seconds = time.perf_counter() - start
    print(f"{len(cases) - len(failures)}/{len(cases)} renders passed in {seconds:.1f}s, "
          f"{changed} changed the image")
    if not changed:
        print("FAIL  no setting changed the image; settings aren't being applied")
        return 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main_test())
