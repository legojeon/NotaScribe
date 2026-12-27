# Building NotaScribe

Use an Apple Silicon Mac with macOS 15 or later, Xcode Command Line Tools, Python 3.13, CMake and several GB of free space. Run commands from the checkout root. The scripts fetch dependencies over HTTPS. No lecture files are required.

## Set up

```sh
python3.13 -m venv work/desktop/venv
work/desktop/venv/bin/python -m pip install -r desktop/mac.txt
work/desktop/venv/bin/python desktop/brand.py
bash scripts/prepare.sh
```

The preparation script checks the SHA-256 digests of the three model files and the whisper.cpp source archive, builds the CLI with Metal and compiles the Vision OCR helper. Downloads and build outputs stay in ignored directories. If an existing file fails verification, check its origin and move it aside before retrying.

## Run or package for Mac

```sh
work/desktop/venv/bin/python desktop/app.py
```

Quit the app before building a new bundle.

```sh
bash desktop/build-mac.sh
codesign --verify --deep --strict outputs/desktop/NotaScribe.app
```

Run `bash scripts/archive-mac.sh` to create and verify the release ZIP and print its SHA-256 digest.

The bundle includes the models and the Python runtime. Keep the entire app together. Local builds use hard links to the model files, so build on the same filesystem and keep the model weights read-only in use.

## Cross-build for Windows x64

The launcher uses Clang and rust-lld from a Rust toolchain installed through rustup. For a Windows-only build, use `bash scripts/prepare.sh --models-only` in the setup step. The package script fetches CPython 3.13.9, wheels for Windows and whisper.cpp b5907. Run the following after setting up the virtual environment and icons.

```sh
bash desktop/build-win.sh
```

Copy the entire `outputs/desktop/NotaScribe-Windows-x64` folder to a Windows machine. Start `NotaScribe.exe` there. The build script checks binary imports and architecture. A real Windows smoke test is still needed.

## Verify

The first two commands run without speech model downloads or recordings.

```sh
work/desktop/venv/bin/python -B desktop/test_speech.py -v
work/desktop/venv/bin/python -B desktop/test_import.py
```

After building the Mac app, use macOS voices Yuna and Samantha to test the queue and language routing with generated speech.

```sh
work/desktop/venv/bin/python -B desktop/test_queue.py
bash desktop/test_languages.sh
```

The checks use temporary output folders and leave language test results inside `work/desktop`. For a manual integration check, import a ZIP containing one PDF and one audio file, inspect the page matches, edit its TXT and reimport with the same settings. The reader should reflect the edit while the earlier reader remains available.
