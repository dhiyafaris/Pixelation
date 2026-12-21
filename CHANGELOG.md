# Changelog

Pixelation is a modified version of
[Weird Pixelator](https://github.com/naked-on-the-bus/Weird-Pixelator)
by naked-on-the-bus (Copyright (c) 2026), shared under the original
Weird Pixelator Custom Non-Commercial License v1.0. As that license requires,
this file lists every change made to the original.

## 2.2.0 - 2026-12-21

### Added
- Looks: a "Pick a Look..." menu on the Adjust tab with 16
  ready-made styles: VHS Tape, Corrupted JPEG, Thermal Cam, Night Vision,
  Game Boy, PICO-8 Dream, 1-Bit Print, Pixel Melt, Acid Melt, Old CRT, Neon
  Ghost, Kaleido Trip, Comic Dots, ASCII Terminal, Slit-Scan and Signal Lost.
  Picking one resets the other effects, keeps the glitch seed and is one
  undo step. (`utils/looks.py`; the Randomize card is now "Looks &
  Randomize".)
- Locks for Randomize: click a slider's or dropdown's name to lock it (it
  changes color and says "locked"). Randomize Effects leaves locked controls
  alone, along with the rest of that effect (locking Sort Angle keeps all of
  Pixel Sort Pro). Click the name again to unlock. Locks last until the app
  closes.
- Save Before/After (Finish tab, next to Save As): the original and the
  result in one image with BEFORE and AFTER tags. Side by side, or stacked
  for wide images. It follows the crop and the Export Size.
- Glitch Loop motion: Pulse (effects ease down and back up), Hue Cycle (a
  full turn of the color wheel) and Sort Spin (Pixel Sort Pro's angle goes
  all the way round), plus a "New glitch each frame" switch. Every motion
  ends where it started, so the loop has no visible jump. If every frame
  comes out the same, the status line says so and suggests what to add.
- Mask Applies To (Mask tab): turn on "Only these effects" and tick the
  effects the mask should cover; the rest show everywhere. For example,
  keep a gradient map on the subject only while RGB Shift covers the whole
  picture. Undoable, like the rest of the mask.
- Error log: errors now go to `pixelation.log` in the settings folder (kept
  under 512 KB). When something breaks, a message offers to open the log
  folder and a bug report. Settings has new Report a Bug and Open Log Folder
  buttons. The bug report form fills in the version and system; the log is
  never sent anywhere.
- Quick tips on first launch (five short tips); open them again from
  Settings > Show Tips.
- GitHub issue forms for bug reports and feature ideas.
- Linux AppImage: the release workflow also builds
  `Pixelation-x86_64.AppImage` (`scripts/build_appimage.sh`). If that step
  fails, the release still goes out with the other files.
- Scoop manifest (`bucket/pixelation.json`) for installing on Windows with
  Scoop.
- README banner (`docs/banner.jpg`) and a social preview image for the
  repository (`docs/social-preview.jpg`).
- README: a Download section near the top, a note on the Windows
  SmartScreen warning, a demo GIF (`docs/demo.gif`) and an app screenshot
  (`docs/screenshot.jpg`).
- `tests/smoke_test.py`: starts the app and renders once per setting (every
  effect slider at both ends, every dropdown option, every Look, and a mask
  that covers only one effect) to catch crashes.
- Checks workflow (`.github/workflows/checks.yml`): runs pyflakes and the
  smoke test on every pull request and on pushes to main.

### Changed
- Downloads are about half the size (the Windows zip goes from about
  138 MB to about 70 MB). The Image Converter now uses Pillow, plus
  pillow-heif for HEIF, instead of the `imageconvert` package, which pulled
  in PyMuPDF, reportlab and rawpy that the app never used. Converted images
  look the same as before.
- Horizontal Distortion, Screen Curvature, RGB Shift, Phosphor Glow and
  Vignette are skipped when they're at 0 (they used to run anyway). Same
  output, slightly faster.
- `engine/effects/__init__.py` lists its exports in `__all__`, so the lint
  runs clean.

### Fixed
- The preview hint said "Ctrl+V" on macOS. It now says "Cmd+V" there.
- The Image Converter showed a confusing error if the render failed. It now
  works in memory (no temporary files) and reports the real problem.

## 2.1.0 - 2026-12-15

### Added
- Mask tab: choose where the effects show. Paint on the preview with a
  Brush or Eraser (size and softness), or start from a quick shape:
  Gradient (top, bottom, left or right), Circle, or Bright Areas with a
  live threshold. Use Mask, Invert Mask, Show Mask on Preview (tints the
  masked area), Fill and Clear. Brush strokes and shapes are undoable.
  The mask follows the image at any size, so the export matches the
  preview, and it is used by video, Glitch Loop and Batch too. Masks are
  kept per image and are not saved in presets.

### Fixed
- The app window showed Tk's default feather icon instead of an app icon.
  It now uses the Pixelation icon in the title bar and taskbar, when
  running from source and in the Windows, macOS and Linux builds.

### Changed
- New Pixelation app icon (a pixel-art "P" with a glitch ghost), used for
  the window and the Windows and macOS builds.
- Faster preview with many effects on (about 30% with a heavy stack).
  Palette Map is about 8x faster (exports too). Static Noise, Film Grain,
  Light Leak, Vignette, Screen Curvature, Kaleidoscope and angled Pixel
  Sort reuse their noise and masks while other sliders move, and
  Saturation, Contrast and Invert are skipped when they are off. The
  output is pixel-identical to before.
- The preview now keeps updating while you drag a slider, instead of
  waiting until you stop. When the effects are slow, it shows a quick
  half-size draft while dragging and the full preview a moment after you
  let go. Drafts are skipped when an effect with fine detail is on (Dither,
  Neon Edges, Halftone, Scanlines, Film Grain, Static Noise), so the draft
  never looks different from the result.
- The preview renders in the background, so the window no longer freezes
  while slow effects run: sliders, tabs and buttons keep responding, and
  only the newest render is shown. (With databending on, the preview still
  renders the old way.)
- The smallest window size is now 1010 x 660 (was 920 x 660), so all
  eleven sidebar tabs fit.

### Removed
- The leftover text placeholder `icon.ico`.

### Build
- The release workflow has an "Include macOS" option (on by default), so a
  release can go out with the Windows and Linux builds when no macOS runner
  is available. The macOS build can be added to the release later.
- Release notes name the downloads the way GitHub shows them
  (`Pixelation.Windows.zip`, with dots instead of spaces).

## 2.0.0 - 2026-12-15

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
- "Pixelation Punk" theme (black, punk red, acid green), now the default;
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
- Glitch Loop card (Animate tab): renders the current settings as 2-60
  full-size frames, each with its own glitch seed, ready to export as a
  looping GIF, MP4 or animated WebP. Runs in the background with progress
  and Cancel.
- Export Size option (Finish tab): save images and animations at 2x, 4x or
  8x with nearest-neighbour scaling, so pixels stay sharp. Exports that
  would be too large are refused with a message.
- Distort tab with three cards:
  - Warp: Wave (Horizontal, Vertical or Slit-Scan, with wave length) and
    Mirror (left/right, top/bottom, Quad, Kaleidoscope 6 / 8 / 12).
  - Smear & Shuffle: Pixel Drag (right, left, down or up) and Tile Shuffle
    (Shuffle, Rotate or both, with tile size).
  - Digital Damage: JPEG Generation Loss, Bit Crush, XOR (R^G, G^B, B^R,
    Pattern) and Interlace (with line size).
  All of them are seeded like the other glitch effects, so the export
  matches the preview. They are included in Randomize (off by default in
  Randomize Settings), presets, undo/redo, and the video Intensity tab.
- Pixel Sort Pro card (Distort tab): sorts runs of pixels whose value is
  between a low and high threshold. Sort by Brightness, Hue, Saturation,
  Red, Green or Blue; any angle (0-359); optional Max Span to cut long
  streaks. Sorting follows exact pixel lines, so no pixels are lost at any
  angle. Included in Randomize (off by default), presets, undo and the
  video Intensity tab (thresholds and angle). The original Pixel Sort
  slider is unchanged, so existing presets look the same.
- Style tab with three cards:
  - Color Looks: Gradient Map (Thermal, Night Vision, Duotone Red /
    Yellow, Cyberpunk, Toxic, Sunset, Ice, Gold) with an amount slider,
    and Palette Map (1-Bit, Game Boy, CGA, PICO-8, Commodore 64).
  - Print & Text: Halftone (mono ink or color dots) and ASCII art (mono or
    color), each with a cell size.
  - Glow & Film: Neon Edges, Film Grain and Light Leak.
  The export matches the preview; included in Randomize (off by default),
  presets, undo and the video Intensity tab.
- Split View button under the preview: the original on the left and the
  result on the right, with a divider you drag. Hold to Compare still works.
- Effect Order card (Finish tab): lists the effects that are switched on,
  in the order they run, with up/down buttons and Reset Order. The order
  is saved in presets and undo, and used by exports and video. CRT Finish
  effects always run last. The default order is unchanged.
- Version 2.0.0. The version, author (dhiyafaris) and a GitHub link show
  under the logo, in the window title and in a new About section in
  Settings. The About section also credits the original project
  (Weird Pixelator by naked-on-the-bus), in small text with a link.
- Update check: once a day at startup the app asks GitHub for the newest
  Pixelation release in the background and shows "Update available" under
  the logo when there is one (click it to open the release page).
  Settings has a Check for Updates button and a switch to turn the
  automatic check off. Nothing personal is sent.
- The app remembers the theme, save folder, last opened folder and window
  size/position (or maximized state) between runs, in a `settings.json`
  file in the user's config folder.

### Changed
- The effect engine is now a list of self-contained effect steps
  (`engine/steps.py`) instead of one long function. Output is unchanged.
- New flat look for the Pixelation Punk and Black & Yellow themes: thin
  grey outlines instead of raised 3D edges, sliders with a filled accent
  track and square thumb (`ui/widgets.py`), solid accent main buttons
  (Save As, Randomize Effects, Run Batch...), an accent-filled active tab,
  "PIXEL" in the accent color in the title, and themed progress bars.
  The Light theme keeps the classic look.
- Sidebar tabs are slightly narrower so all ten fit at the smallest
  window size.
- The Retro FX card uses the same two-column and menu helpers as the
  Distort tab instead of its own copy.
- The background-job progress window is shared (`utils/progress.py`) by
  video export and Glitch Loop.
- Removed the original themes (Classic Gray, XP Blue, Olive Retro,
  Windows 98 Beige, Dark Retro, Terminal Green).
- Disabled buttons now look disabled on Windows (e.g. Undo with nothing to undo).
- Card subtitles wrap at the card's width instead of a fixed width.
- All effect controls are listed once (`utils/effect_settings.py`) and
  shared by reset, undo/redo, presets and theme switching, replacing three
  separate hand-written lists in `main.py`.
- The release workflow first checks that the tag matches the app version
  and that CHANGELOG.md has a section for it, and uses that section as the
  release notes.
- `example.jpg` is now a new sample photo (a crow) instead of the
  original example image.
- Renamed the app to **Pixelation**: window title, header, default file names
  (images, videos, animations, palettes), palette file comments, PyInstaller
  spec files, build scripts, the release workflow and the docs.
- macOS bundle identifier changed to `io.github.dhiyafaris.pixelation`.
- README now credits the original project and author.

### Removed
- Unused code: the old blocking video exporter, two unused render wrappers,
  unused imports in `main.py` and `engine/image_object.py`, and a duplicated
  checkbox loop in the Randomize Settings window.
