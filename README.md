<p align="center"><img src="desktop/mark.png" width="100" alt="NotaScribe icon"></p>
<h1 align="center">NotaScribe</h1>
<p align="center">Turn a Notability recording and its slides into a searchable, page-by-page transcript on your computer.</p>
<p align="center"><a href="https://legojeon.github.io/NotaScribe/">Website and sample transcript</a> · <a href="docs/guide.md">User guide</a> · <a href="docs/build.md">Build from source</a> · <a href="THIRD_PARTY.md">Third-party software</a></p>

## Download for Mac

**[Download NotaScribe 0.1.0 for Apple Silicon](https://github.com/legojeon/NotaScribe/releases/download/v0.1.0/NotaScribe-macOS-arm64.zip)** · [Release notes and SHA-256](https://github.com/legojeon/NotaScribe/releases/tag/v0.1.0)

Requires macOS 15 or later. Unzip the download, move **NotaScribe.app** to Applications and open it. Both Whisper models are included. The app is locally signed and has no Apple notarization, so macOS may block the first launch. The Windows download is pending on-device testing.

![NotaScribe desktop window with the file drop area, language selector and queue](docs/app.png)

## Transcribe a lecture

1. Export a Notability note as a PDF with recordings. Keep the ZIP intact. You can also start with audio such as M4A, MP3 or WAV.
2. Open NotaScribe and drop one or more files on the window. Leave **Language** on **Auto** for lectures that switch between Korean and English.
3. Click **Open result**. When slides match, the local HTML reader places them next to the transcript. Edit the TXT in any text editor. The Review folder contains timestamped subtitles and passages worth checking.

The app processes each ZIP separately, reads printed or scanned slides, and uses slide terminology to check recognition. Page breaks are estimates based on the content and slide order. The export does not provide a pen-stroke timeline to this app.

## How it works

- Whisper Large v3 Turbo transcribes speech locally through whisper.cpp. Large v3 rechecks flagged passages, including language switches, dates and uncertain terms.
- **Full second pass** also revisits gaps in detected speech. It takes longer and may change correct wording. Leave it off for everyday use.
- **Watch folder** automatically queues new files while the app is open.
- Each machine runs its own models. No account, subscription or speech API key is required. Basic transcription works offline once the models are installed. The optional Windows NVIDIA component requires a separate download.

## Platform support

| Platform | Status |
| --- | --- |
| Apple Silicon · macOS 15+ | Tested locally with Metal. The app is ad hoc signed and has no Apple notarization. |
| Windows x64 | Experimental. The portable build was checked for packaging and binary dependencies. Execution on Windows remains unverified. |

## Privacy

ZIPs can contain private audio, slides and handwriting. Transcripts, review files and the HTML reader may also contain sensitive information. Choose a local output folder if you want to avoid cloud sync. When reporting a problem, use a synthetic example and remove personal file paths.

NotaScribe is an independent project and is not affiliated with Notability.

## License

NotaScribe code is available under the [MIT License](LICENSE). The [third-party software and models](THIRD_PARTY.md) retain their own licenses.
