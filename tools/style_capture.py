"""
Capture HOW a video is shot, for studying posting style. Runs locally.

For each URL in urls.txt, writes to ../_frames/<id>/:

  first_frame.jpg   the literal first frame, full size. This is what shows in
                    the feed at thumbnail size while someone is scrolling.
  sheet.jpg         12 frames, evenly spaced in time, tiled 4x3 in order.
                    Read left to right, top to bottom. One glance shows
                    framing, caption placement, color, and how much changes.
  style.txt         the numbers: duration, cut count, average shot length,
                    cuts in the first 3 seconds.

No OCR, no transcription. Fast.

    py -V:3.12 style_capture.py
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
URLS = HERE / "urls.txt"
OUT = HERE.parent / "_frames"
CUT_THRESHOLD = 0.30   # higher than the OCR pass: count real cuts, not caption changes


def shortcode(url):
    m = re.search(r"/(?:p|reel|reels|shorts)/([A-Za-z0-9_-]+)", url)
    if m:
        return m.group(1)
    m = re.search(r"[?&]v=([A-Za-z0-9_-]{6,})", url)
    return m.group(1) if m else re.sub(r"\W+", "-", url)[-20:]


def read_urls():
    if not URLS.exists():
        sys.exit(f"No urls.txt at {URLS}")
    return [l.strip() for l in URLS.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.strip().startswith("#")]


def download(url, wd, browser):
    cmd = [sys.executable, "-m", "yt_dlp", "--quiet", "--no-warnings",
           "--no-playlist", "-f", "bestvideo[height<=1080]/best",
           "-o", str(wd / "v.%(ext)s")]
    _ck = HERE / "cookies.txt"
    if _ck.exists():
        cmd += ["--cookies", str(_ck)]
    elif browser:
        cmd += ["--cookies-from-browser", browser]
    subprocess.run(cmd + [url], check=True)
    vids = [p for p in wd.iterdir() if p.suffix.lower() in
            {".mp4", ".mkv", ".webm", ".mov"}]
    if not vids:
        raise RuntimeError("no video (image carousel?)")
    return vids[0]


def duration(video):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(video)], capture_output=True, text=True).stdout
    try:
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return 0.0


def cut_times(video):
    """Timestamps where the picture changes enough to count as a cut."""
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", str(video), "-vf",
         f"select='gt(scene,{CUT_THRESHOLD})',showinfo", "-f", "null", "-"],
        capture_output=True, text=True)
    return [float(t) for t in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def main():
    browser = "chrome"
    if "--browser" in sys.argv:
        browser = sys.argv[sys.argv.index("--browser") + 1]
        browser = None if browser.lower() == "none" else browser

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg/ffprobe not on PATH. winget install Gyan.FFmpeg")

    OUT.mkdir(parents=True, exist_ok=True)
    urls = read_urls()
    ok = 0
    for i, url in enumerate(urls, 1):
        code = shortcode(url)
        dest = OUT / code
        if (dest / "sheet.jpg").exists():
            continue
        print(f"\n[{i}/{len(urls)}] {url}", flush=True)
        try:
            with tempfile.TemporaryDirectory() as td:
                video = download(url, Path(td), browser)
                dur = duration(video)
                if dur <= 0:
                    print("  couldn't read duration")
                    continue
                dest.mkdir(parents=True, exist_ok=True)

                subprocess.run(
                    ["ffmpeg", "-nostdin", "-loglevel", "error", "-y",
                     "-i", str(video), "-frames:v", "1",
                     str(dest / "first_frame.jpg")], check=False)

                subprocess.run(
                    ["ffmpeg", "-nostdin", "-loglevel", "error", "-y",
                     "-i", str(video), "-vf",
                     f"fps=12/{dur:.3f},scale=360:-2,tile=4x3:padding=6:color=white",
                     "-frames:v", "1", str(dest / "sheet.jpg")], check=False)

                cuts = cut_times(video)
        except subprocess.CalledProcessError:
            print("  yt-dlp failed (image carousel, or close Chrome)")
            continue
        except Exception as e:
            print(f"  skipped: {type(e).__name__}: {e}")
            continue

        shots = len(cuts) + 1
        avg = dur / shots
        early = sum(1 for t in cuts if t <= 3.0)
        stats = (
            f"url: {url}\n"
            f"duration: {dur:.1f}s\n"
            f"cuts: {len(cuts)}\n"
            f"shots: {shots}\n"
            f"average shot length: {avg:.1f}s\n"
            f"cuts in first 3 seconds: {early}\n"
            f"cut times: {', '.join(f'{t:.1f}' for t in cuts) or 'none'}\n"
        )
        (dest / "style.txt").write_text(stats, encoding="utf-8")
        ok += 1
        print(f"  {dur:.0f}s, {len(cuts)} cuts, avg shot {avg:.1f}s -> {dest}")

    print(f"\n{ok} captured. Folders in {OUT}")


if __name__ == "__main__":
    main()
