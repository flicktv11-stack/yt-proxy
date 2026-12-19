import json
import re
import urllib.request
import urllib.error
from flask import Flask, request, redirect

app = Flask(__name__)

@app.route("/")
def stream():
    vid = request.args.get("v", "").strip()
    if not vid:
        return "Missing ?v=", 400

    host = ".".join(["www", "youtube", "com"])
    embed_url = f"https://{host}/embed/{vid}"

    try:
        # 1. Embed page se API key aur visitorData nikalna
        page_req = urllib.request.Request(
            embed_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": f"https://{host}/"
            }
        )
        with urllib.request.urlopen(page_req, timeout=15) as p_resp:
            html = p_resp.read().decode("utf-8", errors="ignore")

        key_match = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
        if not key_match:
            return "Could not find API key", 502
        api_key = key_match.group(1)

        vis_match = re.search(r'"VISITOR_DATA":"([^"]+)"', html)
        visitor_data = vis_match.group(1) if vis_match else ""

        # 2. WEB_EMBEDDED_PLAYER client ke saath Player API call karna
        api_url = f"https://{host}/youtubei/v1/player?key={api_key}&prettyPrint=false"
        payload = json.dumps({
            "videoId": vid,
            "context": {
                "client": {
                    "clientName": "WEB_EMBEDDED_PLAYER",
                    "clientVersion": "1.20240723.01.00",
                    "visitorData": visitor_data,
                    "hl": "en",
                    "gl": "PK"
                },
                "thirdParty": {
                    "embedUrl": f"https://{host}/"
                }
            },
            "playbackContext": {
                "contentPlaybackContext": {
                    "html5Preference": "HTML5_PREF_WANTS"
                }
            },
            "contentCheckOk": True,
            "racyCheckOk": True
        }).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "X-YouTube-Client-Name": "56",
            "X-YouTube-Client-Version": "1.20240723.01.00",
            "Origin": f"https://{host}",
            "Referer": embed_url
        }
        if visitor_data:
            headers["X-Goog-Visitor-Id"] = visitor_data

        req = urllib.request.Request(api_url, data=payload, headers=headers)

        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            s_data = data.get("streamingData", {})
            if s_data.get("hlsManifestUrl"):
                return redirect(s_data["hlsManifestUrl"], code=302)
            for f in s_data.get("formats", []):
                if f.get("url"):
                    return redirect(f["url"], code=302)
            status = data.get("playabilityStatus", {}).get("status", "UNKNOWN")
            reason = data.get("playabilityStatus", {}).get("reason", "")
            return f"No stream | Status: {status} | Reason: {reason}", 502

    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:200]
        return f"HTTP {e.code}: {err_body}", 502
    except Exception as e:
        return f"Error: {str(e)}", 502
