# NotaScribe

Transcribe Notability ZIPs and audio on your computer. This independent desktop app supports Korean, English and lectures that switch between them. The controls and reader are in English. It does not sign in to Notability or ChatGPT, check a subscription or send recordings to a transcription service.

## Start here

1. On an Apple Silicon Mac running macOS 15 or later, open **NotaScribe.app**. On Windows x64, copy the entire **NotaScribe-Windows-x64** folder and open **NotaScribe.exe** inside. Keep the models and runtime folders beside the executable. Python and the speech models are included.
2. Export your Notability note as a PDF with recordings. Keep the resulting ZIP intact. Drop it on the window or click **Choose files**. For multiple lectures, select several ZIPs together. Use one ZIP per lecture.
3. Click a job to see its progress. **Open result** opens the reader, text file or folder when ready. **Open output folder** reveals all your results. The default location is **Documents → NotaScribe Transcripts**. You can change it before importing files.

The Mac build is locally signed and has no Apple notarization. The Windows build is unsigned and has not been run on a Windows machine. Operating systems may display a security warning.

## Choose a language

Select **Language** before dropping files. The initial setting is **Auto**. The app remembers your last choice. Files already in the queue keep the language selected when added. A watched folder uses the current choice for new jobs.

| Language | Best use |
| --- | --- |
| Auto | Recommended for Korean, English and mixed lectures. Detects language by section and uses short speech windows and PDF hints for Korean and English. |
| Korean | Use Korean throughout an entire recording. |
| English | Use English throughout an entire recording. |

Auto rechecks sentences containing Korean and English, even if the first pass appears confident. The app transcribes speech in the original language. It does not request translation. Short phrases, abrupt changes without pauses, accents, names and speech under music can still be misheard. Include the PDF to help check acronyms and spelling. In the Review folder, the Markdown report notes the selected language mode, detected section counts for Auto and long gaps in speech detection. The first-pass subtitles preserve the uncorrected wording.

To compare modes, select another language and add the same file again. Outputs have separate names so you can keep both. Auto may take longer than a single fixed language, especially for recordings with many pauses.

## What you can import

- ZIPs containing a PDF and audio files. NotaScribe locates them in the archive, extracts temporary copies and leaves the original intact. For a side-by-side reader, include a single PDF with readable text or clear page images.
- MP3, M4A, WAV, AAC, AIFF, FLAC, OGG, Opus, CAF and audio tracks in MP4, MOV or WebM files. Audio alone produces a transcript without PDF matching.
- Notes from other apps can work if you export supported audio and package it with a PDF in one ZIP. Proprietary notebook formats such as .goodnotes are unsupported. A PDF alone has no recording to transcribe.

The queue processes one ZIP at a time. Inside a ZIP, files are sorted by name with numeric ordering, so Recording 2 precedes Recording 10. Each archive has its own folder. Distinct ZIPs with the same name get separate folders. Completed recordings can be reused when you retry. Failed ZIPs do not stop the rest of the queue. ZIPs support up to 500 audio tracks totaling 2 GiB. The app reads up to 12 PDFs totaling 512 MiB and up to 500 pages per PDF.

## How the transcript is checked

Whisper runs locally. Standard mode checks suspect passages with a second speech model. It compares the two readings for repeated phrases, unusual timing, numbers and terms extracted from the PDF. Leave **Full second pass** off for everyday use. Whisper Large v3 still checks flagged sections after the first pass by Whisper Large v3 Turbo. Turn it on before adding a quiet or incomplete recording to reprocess all audio, including gaps skipped by speech detection. This takes longer and can also introduce new mistakes. For scanned pages the app tries the operating system's OCR. Windows may need a Korean OCR language pack.

Page breaks are estimates based on shared words, headings and the order of the lecture. The app does not recover pen strokes or the exact time you wrote a note. Weak matches are marked **Page uncertain** or left unassigned. The HTML reader is created if there is one PDF and at least one matched page.

- **TXT** contains editable transcript text without playback timestamps. Open it in a text editor to fix words or move page headings.
- **HTML** shows the matched pages next to your transcript. Click an image to enlarge it. The reader is a snapshot. Editing TXT does not change an existing HTML file. To rebuild the reader, save the edited TXT with its original name and add the same ZIP again with the same language, second-pass setting and output folder.
- **Review** contains subtitles with audio timestamps, an original first pass and a Markdown report for comparing uncertain passages with the audio. Check names, dates and numbers against the recording.

## Automatic import and acceleration

Use **Watch folder → Choose** to process existing and new files directly inside a folder. Subfolders are skipped. Files must remain unchanged for about 10 seconds. The watch runs while the app is open and resumes when it is reopened. Choose **Stop** to disable the watch.

Apple Silicon uses Metal by default. Windows starts on CPU. On supported NVIDIA systems, **Install NVIDIA acceleration** offers an optional 735 MB download from GitHub after confirmation. Basic transcription works offline. If you use a cloud-synced folder for results, your normal sync settings still apply.
