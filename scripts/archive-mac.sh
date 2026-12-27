#!/bin/bash
# Only archive the signed .app. Keep relative bundle symlinks and executable bits.
set -euo pipefail
cd "$(dirname "$0")/../outputs/desktop"
app=NotaScribe.app
archive=NotaScribe-macOS-arm64.zip
test ! -e "$archive" || { echo "Move the previous archive before packaging"; exit 1; }
codesign --verify --deep --strict "$app"
test -f "$app/Contents/Resources/licenses/LICENSE"
zip -q -1 -Xry "$archive" "$app" -x '*.DS_Store' '*/._*'
unzip -tq "$archive"
shasum -a 256 "$archive"
