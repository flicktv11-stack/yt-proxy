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
    watch_url = f"https://{host}/watch?v={vid}"

    try:
        # 1. Watch page se live INNERTUBE_API_KEY nikalna
        page_req = urllib.request.Request(
            watch_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9"
            }
        )
        with urllib.request.urlopen(page_req, timeout=15) as p_resp:
            html = p_resp.read().decode("utf-8", errors="ignore")

        key_match = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
        if not key_match:
            return "Could not find API key", 502
        api_key = key_match.group(1)

        # 2. Key ke saath iOS Player API call karna
        api_url = f"https://{host}/youtubei/v1/player?key={api_key}&prettyPrint=false"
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
