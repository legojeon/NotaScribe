# Third-party software and models

NotaScribe is an independent desktop client. Notability is a trademark of its owner. The application has no affiliation with Notability or OpenAI.

## Speech and audio

- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) runs as a separate command-line program. The Mac build uses [v1.9.6](https://github.com/ggml-org/whisper.cpp/tree/v1.9.6). Windows uses the [b5907 builds](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907), with an optional NVIDIA download. See the bundled whisper.cpp MIT notice.
- [Whisper](https://github.com/openai/whisper) Large v3 and Large v3 Turbo use Q5_0 weights from [ggerganov/whisper.cpp](https://huggingface.co/ggerganov/whisper.cpp). See the Whisper MIT notice.
- [Silero VAD](https://github.com/snakers4/silero-vad) 6.2 uses weights from [ggml-org/whisper-vad](https://huggingface.co/ggml-org/whisper-vad). See the Silero MIT notice.
- [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) 0.8.2 provides a separate FFmpeg executable. Its wrapper uses BSD-2-Clause. The executable has its own license. See [FFmpeg](https://ffmpeg.org/legal.html), the included GPL texts and the upstream source archives for [9.0](https://ffmpeg.org/releases/ffmpeg-9.0.tar.xz) and [9.0.2](https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz). Use the executable's `-version` and `-L` options to inspect the build and license.

## Desktop runtime

- [Python](https://www.python.org/downloads/) 3.13, [Pillow](https://github.com/python-pillow/Pillow), [pypdfium2 and PDFium](https://github.com/pypdfium2-team/pypdfium2), [PyInstaller](https://github.com/pyinstaller/pyinstaller) and [PyWinRT](https://github.com/pywinrt/pywinrt) retain their respective notices.
- The application uses dynamically loaded [Qt](https://download.qt.io/archive/qt/6.9/6.9.3/) and [PySide6 and Shiboken](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.9.3) 6.9.3. The LGPLv3 and GPLv3 texts are in `desktop/notices`. You may replace the shared libraries with compatible builds and reverse engineer the application for debugging your modifications to those libraries. After changing a Mac bundle, sign your local copy again or rebuild from this checkout.

Version pins and packaging commands are in `desktop`. Each dependency remains subject to its own license.
