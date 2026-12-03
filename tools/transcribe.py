"""
Transcribe saved Instagram reels locally. Nothing leaves this machine.

Reads urls.txt, downloads each reel's audio with yt-dlp, transcribes it with
faster-whisper, and writes one markdown file per reel into ../01-transcripts.

Already-transcribed URLs are skipped, so you can keep adding to urls.txt and
re-run this.

    python transcribe.py
    python transcribe.py --model small.en
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
URLS = HERE / "urls.txt"
OUT = HERE.parent / "01-transcripts"


def slug(text, limit=48):
    text = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").lower()).strip("-")
    return (text[:limit].rstrip("-")) or "untitled"


def shortcode(url):
    m = re.search(r"/(?:p|reel|reels)/([A-Za-z0-9_-]+)", url)
    return m.group(1) if m else slug(url, 20)


def read_urls():
    if not URLS.exists():
        sys.exit(f"No urls.txt at {URLS}. Add one URL per line and re-run.")
    out = []
    for line in URLS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def fetch(url, workdir, browser):
    """Download audio and metadata. Returns (audio_path, info_dict)."""
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-f", "bestaudio/best",
        "-o", str(workdir / "%(id)s.%(ext)s"),
        "--write-info-json",
        "--no-playlist",
        "--quiet", "--no-warnings",
    ]
    if browser:
        cmd += ["--cookies-from-browser", browser]
    cmd.append(url)
    subprocess.run(cmd, check=True)

    info_files = list(workdir.glob("*.info.json"))
    info = json.loads(info_files[0].read_text(encoding="utf-8")) if info_files else {}
    media = [p for p in workdir.iterdir() if not p.name.endswith(".info.json")]
    if not media:
        raise RuntimeError("yt-dlp downloaded no audio")
    return media[0], info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="small.en",
                    help="faster-whisper model: tiny.en, base.en, small.en, medium.en")
    ap.add_argument("--browser", default="chrome",
                    help="browser to read Instagram cookies from, or 'none'")
    args = ap.parse_args()

    from faster_whisper import WhisperModel

    OUT.mkdir(parents=True, exist_ok=True)
    urls = read_urls()
    browser = None if args.browser.lower() == "none" else args.browser

    done = {p.stem.split("_")[-1] for p in OUT.glob("*.md")}
    todo = [u for u in urls if shortcode(u) not in done]
    print(f"{len(urls)} urls, {len(urls) - len(todo)} already done, {len(todo)} to do")
    if not todo:
        return

    print(f"loading model {args.model} (first run downloads it)")
    model = WhisperModel(args.model, device="cpu", compute_type="int8")

    for i, url in enumerate(todo, 1):
        code = shortcode(url)
        print(f"\n[{i}/{len(todo)}] {url}")
        try:
            with tempfile.TemporaryDirectory() as td:
                audio, info = fetch(url, Path(td), browser)
                segments, _ = model.transcribe(str(audio), vad_filter=True)
                text = " ".join(s.text.strip() for s in segments).strip()
        except subprocess.CalledProcessError:
            print("  yt-dlp failed. Private, deleted, or cookies not working.")
            continue
        except Exception as e:
            print(f"  skipped: {e}")
            continue

        if not text:
            text = "(no speech detected)"

        uploader = info.get("uploader") or info.get("channel") or "unknown"
        caption = (info.get("description") or "").strip()
        stamp = info.get("upload_date") or date.today().strftime("%Y%m%d")
        stamp = f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}" if len(stamp) == 8 else stamp

        name = f"{stamp}_{slug(uploader, 24)}_{code}.md"
        body = (
            f"---\nurl: {url}\nuploader: {uploader}\nposted: {stamp}\n"
            f"transcribed: {date.today().isoformat()}\n---\n\n"
            f"# {uploader}\n\n## Caption\n\n{caption or '(none)'}\n\n"
            f"## Transcript\n\n{text}\n"
        )
        (OUT / name).write_text(body, encoding="utf-8")
        print(f"  wrote {name}  ({len(text.split())} words)")

    print(f"\nTranscripts are in {OUT}")


if __name__ == "__main__":
    main()
