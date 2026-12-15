# Pixelation

![Pixelation: break your pixels. Free glitch-art editor for Windows and Linux.](docs/banner.jpg)

Loud, punk glitch-art editor. Pixelation is a desktop app built with Tkinter,
with live preview controls for pixel effects, color work, blend overlays,
crop tools, and animation export workflows.

> **Based on [Weird Pixelator](https://github.com/naked-on-the-bus/Weird-Pixelator) by naked-on-the-bus.**
> Pixelation is a modified, non-commercial fork distributed under the original
> *Weird Pixelator Custom Non-Commercial License v1.0* (see `LICENSE`).
> All changes from the original are listed in `CHANGELOG.md`.

## Features

- Pixelate and glitch controls (row jitter, block shift, pixel sort, etc.)
- Color controls (hue shift, saturation, contrast, invert)
- Confuser controls (blur and color reducers)
- Blend image overlay workflow
- Crop tab with presets and live dimensions
- Animation workflow with frame capture and GIF / MP4 / animated WebP export
- Randomized control generation for rapid exploration
- Retro FX: dithering (Bayer 4x4 / 8x8, Floyd-Steinberg), VHS tracking, RGB channel swap
- Distort tab: wave / slit-scan, mirror and kaleidoscope, pixel drag, tile
  shuffle / rotate, JPEG generation loss, bit crush / XOR, interlace
- Pixel Sort Pro: threshold-based sorting by brightness, hue, saturation or
  a color channel, at any angle, with an optional maximum span
- Style tab: gradient maps (Thermal, Night Vision, duotones and more),
  retro palettes (Game Boy, CGA, PICO-8, C64, 1-bit), halftone, ASCII art,
  neon edges, film grain and light leaks
- Split View: before/after side by side with a draggable divider
- Effect Order: change the order effects run in (Finish tab)
- Masks: paint where the effects show, or use a gradient, circle or
  brightness mask (Mask tab)
- Shows its version and checks GitHub for a newer release (once a day at
  startup, or from Settings > Check for Updates; can be turned off)
- Undo / redo (Ctrl+Z, Ctrl+Y) and hold-to-compare with the original (C key)
- Save and load presets (`.json`), including the glitch seed
- Open files by drag and drop, or paste an image with Ctrl+V
- Three themes in Settings: Pixelation Punk (default), Light, Black & Yellow
- Glitch Loop: render the current look as 2-60 frames, each with a new
  glitch pattern, and export it as a looping GIF / MP4 / WebP
- Pixel-perfect export at 2x, 4x or 8x size (crisp blocks, no blur)
- Remembers your theme, folders and window size between runs

## Requirements

- Python 3.10+
- Tkinter available in the Python installation
- Runtime dependencies in `requirements.txt`
- Build dependencies in `requirements-build.txt`

## Run Locally

1. Create or activate a virtual environment.
2. Install runtime dependencies:
	- `pip install -r requirements.txt`
3. Start the app:
	- `python main.py`

## Build Artifacts

Build each platform on that platform.

- Build Windows on Windows
- Build macOS on macOS
- Build Linux on Linux

### Windows

Run:

- `./scripts/build_windows.ps1`

This script:

- installs build dependencies
- validates required imports
- generates `assets/icon.ico` from `icon.png`
- builds using `Pixelation Windows.spec`
- creates `dist/Pixelation Windows.zip`

### macOS

Run:

- `./scripts/build_macos.sh`

This script:

- installs build dependencies
- validates required imports
- generates `assets/icon.icns` from `icon.png`
- builds using `Pixelation macOS.spec`
- outputs `dist/Pixelation.app`

### Linux

Run:

- `./scripts/build_linux.sh`

This script:

- installs build dependencies
- validates required imports
- builds using `Pixelation Linux.spec`
- creates `dist/Pixelation Linux.tar.gz`

## PyInstaller Spec Files

PyInstaller `.spec` files are build recipes that make packaging deterministic.
They define the entry script, artifact settings, hidden imports, and extra metadata.

This repository includes:

- `Pixelation Windows.spec`
- `Pixelation macOS.spec` (macOS)
- `Pixelation Linux.spec`

## GitHub Release Workflow

Workflow file:

- `.github/workflows/build-release.yml`

Current trigger:

- manual run (`workflow_dispatch`) with a required `version` input (for example `v1.2`)

Published release assets:

- `Pixelation Windows.zip`
- `Pixelation macOS.zip`
- `Pixelation Linux.tar.gz`

## License

This project is source-available under the custom non-commercial license in `LICENSE`.
Commercial use and resale are not allowed without prior written permission.
