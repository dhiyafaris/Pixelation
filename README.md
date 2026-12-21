# Pixelation

![Pixelation: break your pixels. Free glitch-art editor for Windows and Linux.](docs/banner.jpg)

Loud, punk glitch-art editor. Pixelation is a desktop app built with Tkinter,
with live preview controls for pixel effects, color work, blend overlays,
crop tools, and animation export workflows.

> **Based on [Weird Pixelator](https://github.com/naked-on-the-bus/Weird-Pixelator) by naked-on-the-bus.**
> Pixelation is a modified, non-commercial fork distributed under the original
> *Weird Pixelator Custom Non-Commercial License v1.0* (see `LICENSE`).
> All changes from the original are listed in `CHANGELOG.md`.

![Pixel Sort sweeping across a crow photo, from clean to melted and back](docs/demo.gif)

## Download

Get the latest version from the
[Releases page](https://github.com/dhiyafaris/Pixelation/releases/latest)
or from [pixelation.space.fast](https://pixelation.space.fast/).

- Windows: download `Pixelation.Windows.zip`, unzip it and run `Pixelation.exe`.
  Or, if you use [Scoop](https://scoop.sh):
  `scoop bucket add pixelation https://github.com/dhiyafaris/Pixelation` then
  `scoop install pixelation/pixelation`.
- Linux: download `Pixelation-x86_64.AppImage`, make it executable
  (`chmod +x Pixelation-x86_64.AppImage`) and run it. Or get
  `Pixelation.Linux.tar.gz`, extract it and run `./Pixelation`.
- macOS (Apple Silicon, so M1 or newer): download `Pixelation.macOS.zip`, unzip
  it and open `Pixelation.app`. On an Intel Mac, run it from source instead (see
  [Run Locally](#run-locally)).

The first time you open it on Windows, you might see a blue box saying
"Windows protected your PC". That's SmartScreen. It shows up for any app that
isn't code-signed, and signing costs money that small free projects usually
don't spend. Click **More info**, then **Run anyway**. You only have to do
this once.

The Mac build isn't signed either, so macOS won't open it with a plain
double-click the first time. Right-click `Pixelation.app` and choose **Open**,
then **Open** again. If there's no Open button, go to System Settings →
Privacy & Security and click **Open Anyway**. After that it opens normally.

![The Pixelation window: a glitched crow in the preview, with the Style tab open](docs/screenshot.jpg)

## Features

- Pixelate and glitch controls (row jitter, block shift, pixel sort, etc.)
- Color controls (hue shift, saturation, contrast, invert)
- Confuser controls (blur and color reducers)
- Blend image overlay workflow
- Crop tab with presets and live dimensions
- Animation workflow with frame capture and GIF / MP4 / animated WebP export
- Looks: 16 ready-made styles (VHS Tape, Game Boy, Old CRT, Signal Lost and
  more) to start from, in the Adjust tab
- Randomize for quick ideas. Click a control's name to lock it, and Randomize
  leaves it alone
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
  brightness mask (Mask tab). The mask can cover every effect or only the
  ones you pick
- Save Before/After: the original and the result in one image, ready to share
- Shows its version and checks GitHub for a newer release (once a day at
  startup, or from Settings > Check for Updates; can be turned off)
- Undo / redo (Ctrl+Z, Ctrl+Y) and hold-to-compare with the original (C key)
- Save and load presets (`.json`), including the glitch seed
- Open files by drag and drop, or paste an image with Ctrl+V
- Three themes in Settings: Pixelation Punk (default), Light, Black & Yellow
- Glitch Loop: render the current look as 2-60 frames, with a new glitch
  pattern in each and/or some motion (Pulse, Hue Cycle, Sort Spin), and export
  it as a seamless looping GIF / MP4 / WebP
- If something goes wrong, the error goes to `pixelation.log` and Settings has
  Report a Bug and Open Log Folder buttons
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

To check that every effect still renders, run `python tests/smoke_test.py`.
It tries each slider at both ends and every dropdown option on a small image.
The same check, plus a lint, runs on every pull request.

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

Then `./scripts/build_appimage.sh` wraps that build in
`dist/Pixelation-x86_64.AppImage` (it downloads `appimagetool` the first time).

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
- `Pixelation-x86_64.AppImage` (left out if that step fails)

## License

This project is source-available under the custom non-commercial license in `LICENSE`.
Commercial use and resale are not allowed without prior written permission.
