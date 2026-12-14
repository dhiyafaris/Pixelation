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
- "New Glitch Seed" button (Randomize card) to roll a new random pattern
  without changing any slider. Randomize Effects also rolls a new seed.
- Capturing an animation frame rolls a new seed, so frames don't repeat.

### Removed
- Unused code: the old blocking video exporter, two unused render wrappers
  and unused imports in `main.py`.

### Changed
- Renamed the app to **Pixelation**: window title, header, default file names
  (images, videos, animations, palettes), palette file comments, PyInstaller
  spec files, build scripts, the release workflow and the docs.
- macOS bundle identifier changed to `io.github.dhiyafaris.pixelation`.
- README now credits the original project and author.
