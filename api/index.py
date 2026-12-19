import json
import urllib.request
from flask import Flask, request, redirect

app = Flask(__name__)

@app.route("/")
def stream():
    vid = request.args.get("v", "").strip()
    if not vid:
        return "Missing ?v=", 400

    api_url = "https://" + ".".join(["www", "youtube", "com"]) + "/youtubei/v1/player?prettyPrint=false"
    payload = json.dumps({
        "videoId": vid,
        "context": {
            "client": {
                "clientName": "IOS",
                "clientVersion": "19.29.1",
                "deviceMake": "Apple",
                "deviceModel": "iPhone16,2",
                "osName": "iOS",
                "osVersion": "17.5.1.21F90",
                "hl": "en",
                "gl": "PK"
            }
        }
    }).encode("utf-8")

    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "com.google.ios.youtube/19.29.1 (iPhone16,2; U; CPU iOS 17_5_1 like Mac OS X;)",
            "X-YouTube-Client-Name": "5",
            "X-YouTube-Client-Version": "19.29.1"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            s_data = data.get("streamingData", {})
            if s_data.get("hlsManifestUrl"):
                return redirect(s_data["hlsManifestUrl"], code=302)
            for f in s_data.get("formats", []):
                if f.get("url"):
                    return redirect(f["url"], code=302)
            status = data.get("playabilityStatus", {}).get("status", "UNKNOWN")
            return f"No stream | Status: {status}", 502
    except Exception as e:
        return f"Error: {str(e)}", 502
