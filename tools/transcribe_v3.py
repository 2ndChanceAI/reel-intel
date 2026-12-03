"""
Transcribe saved Instagram reels locally. Nothing leaves this machine.

Reads urls.txt, downloads each reel's audio with yt-dlp, decodes it with
ffmpeg, transcribes it with faster-whisper, and writes one markdown file per
reel into ../01-transcripts.

Audio is decoded by ffmpeg straight into memory, so the `av` library is never
used. That avoids the version mismatch between faster-whisper and av 19+.

Already-transcribed URLs are skipped, so keep adding to urls.txt and re-run.

    py -V:3.12 transcribe.py
    py -V:3.12 transcribe.py --model base.en
"""

import argparse
import json
import re
import shutil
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


def download(url, workdir, browser):
    """Fetch audio + metadata with yt-dlp. Returns (media_path, info_dict)."""
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-f", "bestaudio/best",
        "-o", str(workdir / "%(id)s.%(ext)s"),
        "--write-info-json",
        "--no-playlist",
        "--quiet", "--no-warnings",
    ]
    _ck = HERE / "cookies.txt"
    if _ck.exists():
        cmd += ["--cookies", str(_ck)]
    elif browser:
        cmd += ["--cookies-from-browser", browser]
    cmd.append(url)
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError:
        # Image carousels have no audio stream. Grab the caption anyway.
        meta = [c for c in cmd if c != "-f" and c != "bestaudio/best"]
        meta.insert(meta.index(url), "--skip-download")
        subprocess.run(meta, check=False)
        info_files = list(workdir.glob("*.info.json"))
        if not info_files:
            raise
        info = json.loads(info_files[0].read_text(encoding="utf-8"))
        return None, info

    info_files = list(workdir.glob("*.info.json"))
    info = json.loads(info_files[0].read_text(encoding="utf-8")) if info_files else {}
    media = [p for p in workdir.iterdir() if not p.name.endswith(".info.json")]
    if not media:
        return None, info
    return media[0], info


def decode(path):
    """ffmpeg -> 16kHz mono float32 numpy array. Keeps `av` out of the way."""
    import numpy as np
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-threads", "0", "-i", str(path),
         "-f", "s16le", "-ac", "1", "-acodec", "pcm_s16le", "-ar", "16000", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
    ).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="small.en",
                    help="tiny.en, base.en, small.en, medium.en")
    ap.add_argument("--browser", default="chrome",
                    help="browser to read Instagram cookies from, or 'none'")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit(
            "ffmpeg not found on PATH.\n"
            "Install it with:  winget install Gyan.FFmpeg\n"
            "then open a NEW terminal and run this again."
        )

    from faster_whisper import WhisperModel

    OUT.mkdir(parents=True, exist_ok=True)
    urls = read_urls()
    browser = None if args.browser.lower() == "none" else args.browser

    done = {p.stem.split("_")[-1] for p in OUT.glob("*.md")}
    todo = [u for u in urls if shortcode(u) not in done]
    print(f"{len(urls)} urls, {len(urls) - len(todo)} already done, {len(todo)} to do")
    if not todo:
        return

    print(f"loading model {args.model}")
    model = WhisperModel(args.model, device="cpu", compute_type="int8")

    ok = 0
    for i, url in enumerate(todo, 1):
        code = shortcode(url)
        print(f"\n[{i}/{len(todo)}] {url}", flush=True)
        try:
            with tempfile.TemporaryDirectory() as td:
                media, info = download(url, Path(td), browser)
                if media is None:
                    text = ""
                    carousel = True
                else:
                    carousel = False
                    audio = decode(media)
                    segments, _ = model.transcribe(audio, vad_filter=True)
                    text = " ".join(s.text.strip() for s in segments).strip()
        except subprocess.CalledProcessError as e:
            which = "yt-dlp" if "yt_dlp" in " ".join(map(str, e.cmd)) else "ffmpeg"
            print(f"  {which} failed. If yt-dlp: close Chrome, check you're "
                  f"signed in to Instagram there.")
            continue
        except Exception as e:
            print(f"  skipped: {type(e).__name__}: {e}")
            continue

        if not text:
            text = ("(image carousel, no audio. The content is in the slides "
                    "and the caption below.)" if carousel else
                    "(no speech detected, probably music or on-screen text only)")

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
        ok += 1
        print(f"  wrote {name}  ({len(text.split())} words)")

    print(f"\n{ok} of {len(todo)} transcribed. Files in {OUT}")


if __name__ == "__main__":
    main()
