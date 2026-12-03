# reel-intel

A research and analysis tool I built for three jobs:

- **Studying working models:** breaking down what makes short-form content work (how it opens, how it is paced and cut, where captions sit, how the message is delivered), so I can apply those patterns to my own programs and content.
- **Gathering insight from experts:** pulling what public leaders and domain experts I follow are saying about credit, financial literacy, entrepreneurship, AI and other topics, so their thinking is searchable and organized by topic.
- **Researching topics:** checking those insights against real sources before anything reaches a curriculum.

The scripts fetch the public video, then do all the processing on my own computer: no transcription service, no uploads, no API keys. Each note records who said it, the link and the date, so every insight traces back to its source. The scripts:

1. **Transcribe** a video so its message can be analyzed and searched (`tools/transcribe_v3.py`).
2. **Read on-screen text** by pulling frames and running OCR (`tools/frames_ocr3.py`).
3. **Measure style**: first frame, a 12-frame contact sheet, cut count, average shot length and cuts in the first 3 seconds (`tools/style_capture.py`).

I then file findings by topic and check claims by hand; nothing goes into course material without a verified source next to it. See [SYSTEM.md](SYSTEM.md) for the rules.

## Why

I build curriculum and content for reentry and economic empowerment programs (financial literacy, credit, entrepreneurship). This tool turns scattered examples into analysis I can act on: what formats work and why, and which claims hold up once checked.

## Privacy

- Everything runs locally; nothing is sent to a transcription service.
- `make_cookies.py` copies only Instagram cookies (no other sites) into `cookies.txt`, which is git-ignored and never leaves the machine.
- The repo holds only the analysis tools. No collected media, links or transcripts are included.

## Setup

See [tools/README.md](tools/README.md). Windows, Python 3.12, ffmpeg. Earlier script versions (`transcribe.py`, `frames_ocr.py`, `frames_ocr2.py`, `frames_ocr4.py`) are kept to show how the tool evolved.

Built by Richard (RJ) Jones, [Scrybe Solutions](https://www.scrybesolutions.com), with Claude Code.
