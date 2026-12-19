from flask import Flask, request, redirect
import yt_dlp

app = Flask(__name__)

@app.route("/")
def stream():
    vid = request.args.get("v")
    if not vid:
        return "Missing ?v=", 400

    yt_host = ".".join(["www", "youtube", "com"])
    yt_url = f"https://{yt_host}/watch?v={vid}"

    ydl_opts = {
        "format": "best[ext=mp4][acodec!=none][vcodec!=none]/best",
        "quiet": True,
        "no_warnings": True,
        "cachedir": False,
        "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(yt_url, download=False)
            return redirect(info["url"], code=302)
    except Exception as e:
        return str(e), 502
