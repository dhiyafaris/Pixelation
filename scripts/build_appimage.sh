#!/usr/bin/env bash
# Wrap the PyInstaller build (dist/Pixelation, made by build_linux.sh) in an AppImage:
# one file people can download, mark executable and run.
set -euo pipefail

cd "$(dirname "$0")/.."

python_bin="${PYTHON_BIN:-./.venv/bin/python}"
appdir="dist/Pixelation.AppDir"
tool="build/appimagetool-x86_64.AppImage"

if [[ ! -d dist/Pixelation ]]; then
  echo "dist/Pixelation is missing. Run scripts/build_linux.sh first." >&2
  exit 1
fi

rm -rf "$appdir"
mkdir -p "$appdir/usr/lib"
cp -a dist/Pixelation "$appdir/usr/lib/Pixelation"

cat > "$appdir/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/Pixelation/Pixelation" "$@"
EOF
chmod +x "$appdir/AppRun"

cat > "$appdir/pixelation.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Pixelation
Comment=Glitch-art editor for images and video
Exec=Pixelation
Icon=pixelation
Categories=Graphics;
Terminal=false
EOF

"$python_bin" -c "from PIL import Image; Image.open('icon.png').convert('RGBA').resize((256, 256), Image.LANCZOS).save('$appdir/pixelation.png')"
ln -sf pixelation.png "$appdir/.DirIcon"

if [[ ! -x "$tool" ]]; then
  mkdir -p build
  # Pinned release; the hash is the one GitHub lists for this asset.
  curl -fsSL -o "$tool" \
    "https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage"
  echo "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0  $tool" | sha256sum -c - \
    || { rm -f "$tool"; exit 1; }
  chmod +x "$tool"
fi

# Extract-and-run: CI runners have no FUSE.
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$tool" "$appdir" "dist/Pixelation-x86_64.AppImage"

echo
echo "Build complete: dist/Pixelation-x86_64.AppImage"
