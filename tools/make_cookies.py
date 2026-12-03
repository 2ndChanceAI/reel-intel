"""
One-time: copy your Instagram login out of Chrome into cookies.txt, so the
other scripts never need Chrome closed again.

Close Chrome completely first (check Task Manager for chrome.exe). Then:

    py -V:3.12 make_cookies.py

Only Instagram cookies are saved. Nothing for Google, your bank, or any other
site goes in the file.

cookies.txt IS your Instagram login. Anyone who gets it can use your account.
Keep it on this machine. Don't email it, upload it, or put it in a synced
folder. If you ever think it leaked, log out of Instagram everywhere from
Instagram's settings, which kills it.

It expires eventually. When downloads start failing with login errors, close
Chrome and run this again.
"""

import sys
from http.cookiejar import MozillaCookieJar
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "cookies.txt"


def main():
    browser = sys.argv[1] if len(sys.argv) > 1 else "chrome"
    try:
        from yt_dlp.cookies import extract_cookies_from_browser
    except ImportError:
        sys.exit("yt-dlp not installed. py -V:3.12 -m pip install yt-dlp")

    try:
        jar = extract_cookies_from_browser(browser)
    except Exception as e:
        msg = str(e)
        if "copy" in msg.lower() or "lock" in msg.lower() or "permission" in msg.lower():
            sys.exit("Chrome still has the cookie file locked.\n"
                     "Close every Chrome window, then in Task Manager end any "
                     "leftover chrome.exe, and run this again.")
        sys.exit(f"Couldn't read {browser} cookies: {msg}")

    keep = MozillaCookieJar(str(OUT))
    n = 0
    for c in jar:
        d = c.domain.lstrip(".").lower()
        if d == "instagram.com" or d.endswith(".instagram.com"):
            keep.set_cookie(c)
            n += 1

    if n == 0:
        sys.exit(f"No Instagram cookies found in {browser}. "
                 f"Sign in to instagram.com in {browser} first.")

    keep.save(ignore_discard=True, ignore_expires=True)
    names = {c.name for c in keep}
    signed_in = "sessionid" in names
    print(f"Saved {n} Instagram cookies to {OUT}")
    print("Signed in: yes" if signed_in else
          "Warning: no sessionid cookie. You may not be logged in to Instagram "
          f"in {browser}. Private posts will fail.")
    print("\nYou can reopen Chrome now. The other scripts will use this file.")


if __name__ == "__main__":
    main()
