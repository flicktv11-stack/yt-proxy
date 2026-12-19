import os
os.environ["HOME"] = "/tmp"

from flask import Flask, request, redirect
import yt_dlp

app = Flask(__name__)

@app.route("/")
def stream():
    vid = request.args.get("v", "").strip()
    if not vid:
        return "Missing ?v=", 400

    # Clean 11-char video ID pass karne par yt-dlp khud YouTube extractor use karta hai
    target = vid if len(vid) == 11 else f"https://youtu.be{vid}"

    ydl_opts = {
        "format": "best[ext=mp4][acodec!=none][vcodec!=none]/best",
        "quiet": True,
        "no_warnings": True,
        "cachedir": False,
        "noplaylist": True,
        "default_search": "ytsearch",
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target, download=False)
            if "entries" in info:
                info = info["entries"][0]
            return redirect(info["url"], code=302)
    except Exception as e:
        return f"Target: {target} | Error: {str(e)}", 502
