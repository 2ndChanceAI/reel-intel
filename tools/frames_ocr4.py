"""
Read what's ON SCREEN in saved videos and image carousels. Runs locally.

transcribe_v3.py hears a video. This one sees it. Use both: narration plus
on-screen text is the whole picture, and for screen recordings, slide decks
and carousels the screen IS the content.

How it works:
  video      -> ffmpeg pulls a frame on each scene change -> OCR
  carousel   -> pulls the slide images from yt-dlp metadata -> OCR
  output     -> appends an "On-screen text" section to that reel's existing
                transcript file, or writes a new file if there isn't one

Reads the same urls.txt. Items already carrying on-screen text are skipped.

    py -V:3.12 frames_ocr.py
    py -V:3.12 frames_ocr.py --every 2     sample every 2s instead of scenes
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
URLS = HERE / "urls.txt"
OUT = HERE.parent / "01-transcripts"
MARKER = "## On-screen text"


def slug(text, limit=48):
    text = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").lower()).strip("-")
    return (text[:limit].rstrip("-")) or "untitled"


def shortcode(url):
    m = re.search(r"/(?:p|reel|reels|shorts|watch)/([A-Za-z0-9_-]+)", url)
    if m:
        return m.group(1)
    m = re.search(r"[?&]v=([A-Za-z0-9_-]{6,})", url)
    return m.group(1) if m else slug(url, 20)


def read_urls():
    if not URLS.exists():
        sys.exit(f"No urls.txt at {URLS}")
    return [l.strip() for l in URLS.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.strip().startswith("#")]


def existing_file(code):
    for p in OUT.glob("*.md"):
        if code in p.stem:
            return p
    return None


def fetch(url, workdir, browser):
    """Return (video_path_or_None, image_paths, info)."""
    base = [sys.executable, "-m", "yt_dlp", "--quiet", "--no-warnings",
            "--write-info-json", "-o", str(workdir / "%(id)s.%(ext)s")]
    if browser:
        base += ["--cookies-from-browser", browser]

    try:
        subprocess.run(base + ["--no-playlist", "-f",
                               "bestvideo[height<=1080]/best", url], check=True)
    except subprocess.CalledProcessError:
        # Image carousel: let yt-dlp walk every slide and keep going past the
        # "no video formats" error on each, so the metadata still lands.
        subprocess.run(base + ["--skip-download", "--ignore-errors",
                               "--write-all-thumbnails", url], check=False)

    infos = sorted(workdir.glob("*.info.json"))
    if not infos:
        raise RuntimeError("no metadata returned")
    info = json.loads(infos[0].read_text(encoding="utf-8"))

    vids = [p for p in workdir.iterdir()
            if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"}]
    if vids:
        return vids[0], [], info

    # No video: an image carousel. Pull the slide images from the metadata.
    urls = []
    entries = info.get("entries") or [info]
    for e in entries:
        u = e.get("display_url") or e.get("url")
        if not u:
            thumbs = e.get("thumbnails") or []
            if thumbs:
                u = thumbs[-1].get("url")
        if u and u.startswith("http"):
            urls.append(u)

    paths = [p for p in sorted(workdir.iterdir())
             if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    if paths:
        return None, paths, info

    req = urllib.request.Request(
        "", headers={"User-Agent": "Mozilla/5.0"})
    for i, u in enumerate(dict.fromkeys(urls)):
        dest = workdir / f"slide_{i:02d}.jpg"
        try:
            req.full_url = u
            with urllib.request.urlopen(req, timeout=30) as r:
                dest.write_bytes(r.read())
            paths.append(dest)
        except Exception:
            continue
    return None, paths, info


def scene_frames(video, workdir, every):
    """Pull frames: on scene change by default, or every N seconds."""
    outdir = workdir / "frames"
    outdir.mkdir(exist_ok=True)

    def run(vf, pattern, cap):
        subprocess.run(
            ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(video),
             "-vf", vf, "-frames:v", str(cap),
             str(outdir / pattern)], check=False)

    if every:
        run(f"fps=1/{every}", "f_%03d.jpg", 60)
    else:
        # Two passes. Scene detection catches cuts; the timed pass catches
        # slides that fade or change too gently to trip it. Duplicate text
        # is dropped later, so overlap costs nothing but a little OCR time.
        run("select='gt(scene,0.12)'", "a_%03d.jpg", 40)
        run("fps=1/2", "b_%03d.jpg", 40)
    return sorted(outdir.glob("*.jpg"))


def scene_times(video):
    """Timestamps of every scene change. This is the pacing data, and it
    costs nothing: ffmpeg reports it without writing a single image."""
    out = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", str(video),
         "-vf", "select='gt(scene,0.12)',showinfo", "-f", "null", "-"],
        stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True,
        errors="ignore").stderr
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", out)]


def ocr_frames(frames, engine):
    """OCR each frame, keeping line order and dropping repeats."""
    seen, out = set(), []
    for fr in frames:
        try:
            res, _ = engine(str(fr))
        except Exception:
            continue
        for row in res or []:
            if len(row) < 3:
                continue
            text, score = str(row[1]).strip(), float(row[2])
            if score < 0.5 or len(text) < 3:
                continue
            key = re.sub(r"\W+", "", text.lower())
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(text)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=int, default=0,
                    help="sample every N seconds instead of on scene change")
    ap.add_argument("--browser", default="chrome")
    ap.add_argument("--keep-n", type=int, default=10,
                    help="how many frames to save per item when --keep is on")
    ap.add_argument("--keep", action="store_true",
                    help="also save the frames to ../_frames/<id>/ so they can "
                         "be looked at, for studying how something is shot")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH. winget install Gyan.FFmpeg")

    from rapidocr_onnxruntime import RapidOCR

    OUT.mkdir(parents=True, exist_ok=True)
    browser = None if args.browser.lower() == "none" else args.browser

    todo = []
    for url in read_urls():
        code = shortcode(url)
        f = existing_file(code)
        if f and MARKER in f.read_text(encoding="utf-8") and not args.keep:
            continue
        todo.append((url, code, f))

    print(f"{len(todo)} to read on screen")
    if not todo:
        return

    print("loading OCR (first run downloads the models)")
    engine = RapidOCR()

    ok = 0
    for i, (url, code, target) in enumerate(todo, 1):
        print(f"\n[{i}/{len(todo)}] {url}", flush=True)
        try:
            with tempfile.TemporaryDirectory() as td:
                wd = Path(td)
                video, images, info = fetch(url, wd, browser)
                if video:
                    frames = scene_frames(video, wd, args.every)
                    kind = f"video, {len(frames)} frames"
                else:
                    frames = images
                    kind = f"carousel, {len(frames)} slides"
                if not frames:
                    print("  nothing to read")
                    continue
                if args.keep:
                    keep_dir = HERE.parent / "_frames" / code
                    keep_dir.mkdir(parents=True, exist_ok=True)
                    # The first frame is the thumbnail and decides whether
                    # anyone watches, so it is never sampled away. The rest
                    # spread across the clip so pacing is visible.
                    picks = [frames[0]]
                    rest = frames[1:]
                    if rest:
                        step = max(1, len(rest) // (args.keep_n - 1))
                        picks += rest[::step][:args.keep_n - 1]
                    for n, fr in enumerate(picks):
                        shutil.copy(fr, keep_dir / f"{n:02d}_{fr.name}")
                    if video:
                        cuts = scene_times(video)
                        (keep_dir / "cuts.txt").write_text(
                            f"{len(cuts)} cuts detected\n" +
                            "\n".join(f"{t:.2f}s" for t in cuts),
                            encoding="utf-8")
                        print(f"  kept {len(picks)} frames + {len(cuts)} cut "
                              f"times in {keep_dir}")
                    else:
                        print(f"  kept {len(picks)} frames in {keep_dir}")
                print(f"  {kind}, reading...", flush=True)
                lines = ocr_frames(frames, engine)
        except subprocess.CalledProcessError:
            print("  yt-dlp failed. Close Chrome and check Instagram login.")
            continue
        except Exception as e:
            print(f"  skipped: {type(e).__name__}: {e}")
            continue

        if not lines:
            print("  no readable text on screen")
            continue

        block = (f"\n\n{MARKER}\n\nRead from {kind} on "
                 f"{date.today().isoformat()}.\n\n"
                 + "\n".join(f"- {l}" for l in lines) + "\n")

        if target:
            if MARKER in target.read_text(encoding="utf-8"):
                name = target.name + " (text already there, frames only)"
            else:
                with target.open("a", encoding="utf-8") as fh:
                    fh.write(block)
                name = target.name
        else:
            uploader = info.get("uploader") or "unknown"
            stamp = info.get("upload_date") or date.today().strftime("%Y%m%d")
            stamp = (f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}"
                     if len(stamp) == 8 else stamp)
            name = f"{stamp}_{slug(uploader, 24)}_{code}.md"
            head = (f"---\nurl: {url}\nuploader: {uploader}\nposted: {stamp}\n"
                    f"---\n\n# {uploader}\n\n## Caption\n\n"
                    f"{(info.get('description') or '(none)').strip()}\n")
            (OUT / name).write_text(head + block, encoding="utf-8")
        ok += 1
        print(f"  {len(lines)} lines -> {name}")

    print(f"\n{ok} of {len(todo)} read. Files in {OUT}")


if __name__ == "__main__":
    main()
