# _tools

Local transcription for saved reels. Audio and text stay on this machine.
No transcript website, no upload, no API key.

## One-time setup

Right-click `setup.ps1`, choose "Run with PowerShell".

It installs Python and ffmpeg if they're missing, then yt-dlp and
faster-whisper. If it installs Python or ffmpeg, open a fresh terminal and
run it once more so the new programs are on PATH.

## Running it

1. Put Instagram URLs in `urls.txt`, one per line.
2. Close Chrome completely. Windows locks the cookie file while it's open,
   and yt-dlp reads your Instagram session from it.
3. Open a terminal in this folder and run:

       python transcribe.py

Transcripts land in `..\01-transcripts` as markdown, one file per reel, with
the caption and the spoken words side by side. Already-done URLs are skipped,
so you can keep adding to `urls.txt` and re-run.

## Options

    python transcribe.py --model base.en     faster, rougher
    python transcribe.py --model medium.en   slower, more accurate
    python transcribe.py --browser firefox   if your Instagram login is there
    python transcribe.py --browser none      public reels only

Default is `small.en`, which is the right trade for short clips with clear
speech. The first run downloads the model, a few hundred megabytes, once.

## When something fails

**"yt-dlp failed"** usually means cookies. Chrome has to be closed, and you
have to be signed in to Instagram in it.

**"no speech detected"** means the reel is music or on-screen text only. The
caption is still saved, so the file is not wasted.

**ffmpeg errors** mean the install didn't reach PATH. Open a new terminal.

The script skips what it can't get and keeps going. It never stops on one
bad URL.
