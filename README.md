# reel-intel

A local research pipeline I built to turn saved Instagram reels into notes I can use. Audio, video and text stay on my own computer: no transcript website, no uploads, no API keys.

I save reels as I scroll (my thumb is the filter). These scripts then:

1. **Transcribe** each reel with yt-dlp, ffmpeg and faster-whisper, writing one markdown file per reel with the caption and spoken words side by side (`tools/transcribe_v3.py`).
2. **Read on-screen text** by pulling frames and running OCR, for reels that are captions with no speech (`tools/frames_ocr3.py`).
3. **Study how a video is shot**: first frame, a 12-frame contact sheet, and the numbers (cut count, average shot length, cuts in the first 3 seconds) (`tools/style_capture.py`).

Transcripts are then filed into topic folders, and anything headed for a curriculum is fact-checked first. See [SYSTEM.md](SYSTEM.md) for the folder rules.

## Why

I build curriculum and content for reentry and economic empowerment programs (financial literacy, credit, entrepreneurship). Short videos are where a lot of practical advice lives, but it disappears in a saved folder. This turns it into searchable, sourced notes, and the hard gate in SYSTEM.md keeps unverified money advice out of course material.

## Privacy

- Everything runs locally; nothing is sent to a transcription service.
- `make_cookies.py` copies only Instagram cookies (no other sites) into `cookies.txt`, which is git-ignored and never leaves the machine.
- My saved URLs, transcripts and frames are not in this repo, since they are other creators' content.

## Setup

See [tools/README.md](tools/README.md). Windows, Python 3.12, ffmpeg. Earlier script versions (`transcribe.py`, `frames_ocr.py`, `frames_ocr2.py`, `frames_ocr4.py`) are kept to show how the tool evolved.

Built by Richard (RJ) Jones, [Scrybe Solutions](https://www.scrybesolutions.com), with Claude Code.
