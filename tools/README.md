# tools

Local transcription, on-screen text and style analysis for public videos. Processing stays on this machine: no transcription service, no uploads, no API key, and no login.

## One-time setup

Right-click `setup.ps1`, choose "Run with PowerShell". It installs Python and ffmpeg if missing, then yt-dlp and faster-whisper. If it installs Python or ffmpeg, open a new terminal and run it once more. `frames_ocr.py` also needs `pip install rapidocr_onnxruntime`.

## Running it

1. Put public video URLs in `urls.txt`, one per line.
2. In a terminal in this folder:

       python transcribe.py       spoken words, plus caption and source
       python frames_ocr.py       text shown on screen
       python style_capture.py    first frame, contact sheet, cut and pacing numbers

Each note records who posted it, the link and the date. Already-done URLs are skipped, so you can keep adding and re-run.

## Options

    python transcribe.py --model base.en     faster, rougher
    python transcribe.py --model medium.en   slower, more accurate

Only public videos are supported. The tools never use a login or browser cookies.
