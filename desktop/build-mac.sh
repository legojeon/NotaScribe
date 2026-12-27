#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
build=$PWD/work/desktop
engine=$PWD/outputs/Notability/engine
export PYINSTALLER_CONFIG_DIR=$build/pyi
cp "$build"/venv/lib/python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-* "$build/ffmpeg"
"$build/venv/bin/pyinstaller" --noconfirm --onedir --windowed --name NotaScribe --icon "$PWD/desktop/mark.icns" --osx-bundle-identifier io.notascribe.desktop --distpath "$build/dist" --workpath "$build/obj" --specpath "$build" --add-binary "$engine/whisper-cli:." --add-binary "$engine/pdf-ocr:." --add-binary "$build/ffmpeg:." --add-data "$PWD/desktop/mark.png:." --collect-all pypdfium2_raw --collect-data pypdfium2 --exclude-module imageio_ffmpeg --exclude-module tkinter --exclude-module numpy desktop/app.py
"$build/venv/bin/python" desktop/package.py mac
