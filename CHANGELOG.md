# Changelog

Pixelation is a modified version of
[Weird Pixelator](https://github.com/naked-on-the-bus/Weird-Pixelator)
by naked-on-the-bus (Copyright (c) 2026), shared under the original
Weird Pixelator Custom Non-Commercial License v1.0. As that license requires,
this file lists every change made to the original.

## Unreleased

### Fixed
- Saved images now match the preview. Row jitter, block shift, pixel sort,
  random pixels and CRT noise use a fixed seed and make their random choices
  at preview scale, so the preview no longer reshuffles on every slider move
  and the full-size export shows the same glitch.
- Video export no longer freezes the app. It runs in the background with a
  progress bar and a Cancel button; cancelling leaves no partial file.
- Exported videos keep the audio track of the original video.
- Batch processing reads its settings on the UI thread and no longer swaps
  the image loaded in the editor while it runs.

### Added
- Undo / redo for every effect setting: Undo and Redo buttons, Ctrl+Z,
  Ctrl+Y / Ctrl+Shift+Z. One slider drag is one undo step.
- Hold-to-compare: hold the "Hold to Compare" button or the C key to see
  the original image.
- Presets: Save Preset / Load Preset (Randomize card) store every effect
  setting and the glitch seed in a `.json` file.
- Drag and drop images or videos onto the preview (new dependency:
  `tkinterdnd2`), and paste an image or a copied image file with Ctrl+V.
- WebP and TIFF images can be opened.
- Retro FX card (Glitch tab): dithering (Bayer 4x4, Bayer 8x8,
  Floyd-Steinberg) with levels and dot size, VHS tracking, and RGB channel
  swap. All of them can be randomized, and VHS Tracking can be varied per
  video frame.
- "Pixelation Punk" theme (black, hot pink, acid green), now the default;
  new header title and tagline.
- "Light" and "Black & Yellow" themes.
- Bold, easy-to-read font across the whole app (Segoe UI Semibold, with
  Segoe UI Black for titles and headings; bold Helvetica Neue or DejaVu Sans
  on macOS / Linux).
- The preview grows with the window and re-renders when it is resized.
- Control tabs scroll, so cards are no longer cut off on small windows.
- "New Glitch Seed" button (Randomize card) to roll a new random pattern
  without changing any slider. Randomize Effects also rolls a new seed.
- Capturing an animation frame rolls a new seed, so frames don't repeat.

### Changed
- Removed the original themes (Classic Gray, XP Blue, Olive Retro,
  Windows 98 Beige, Dark Retro, Terminal Green).
- Disabled buttons now look disabled on Windows (e.g. Undo with nothing to undo).
- Card subtitles wrap at the card's width instead of a fixed width.
- All effect controls are listed once (`utils/effect_settings.py`) and
  shared by reset, undo/redo, presets and theme switching, replacing three
  separate hand-written lists in `main.py`.

### Removed
- Unused code: the old blocking video exporter, two unused render wrappers,
  unused imports in `main.py`, and a duplicated checkbox loop in the
  Randomize Settings window.

### Changed
- Renamed the app to **Pixelation**: window title, header, default file names
  (images, videos, animations, palettes), palette file comments, PyInstaller
  spec files, build scripts, the release workflow and the docs.
- macOS bundle identifier changed to `io.github.dhiyafaris.pixelation`.
- README now credits the original project and author.
