#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p work/desktop
cp desktop/{kernel32.def,user32.def,link.sh} work/desktop/
cd work/desktop
test -f python.zip || curl -fLsS -o python.zip https://www.python.org/ftp/python/3.13.9/python-3.13.9-embed-amd64.zip
echo '91d828c2da3a029b41699e918674a0cb379c02cf20dab9c501306885f837402a  python.zip' | shasum -a 256 -c -
test -f win.zip || curl -fLsS -o win.zip https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip
venv/bin/python -m pip download --no-cache-dir --only-binary=:all: --platform win_amd64 --python-version 3.13 --implementation cp --dest winwheels -r ../../desktop/windows.txt
venv/bin/python ../../desktop/winicon.py
bash link.sh
cd ../..
work/desktop/venv/bin/python desktop/package.py windows
work/desktop/venv/bin/python desktop/check_win.py
