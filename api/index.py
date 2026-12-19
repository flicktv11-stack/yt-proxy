import http.cookiejar
import json
import os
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

    # Load cookies.txt if available
    cj = http.cookiejar.MozillaCookieJar()
    cookie_path = os.path.join(os.path.dirname(__file__), "..", "cookies.txt")
    if os.path.exists(cookie_path):
        cj.load(cookie_path, ignore_discard=True, ignore_expires=True)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    try:
        # 1. Watch page se live API key nikalna
        page_req = urllib.request.Request(
            watch_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9"
            }
        )
        with opener.open(page_req, timeout=15) as p_resp:
            html = p_resp.read().decode("utf-8", errors="ignore")

        key_match = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
        if not key_match:
            return "Could not find API key", 502
        api_key = key_match.group(1)

        # 2. ANDROID_VR client + Cookies ke saath direct stream nikalna
        api_url = f"https://{host}/youtubei/v1/player?key={api_key}&prettyPrint=false"
        payload = json.dumps({
            "videoId": vid,
            "context": {
                "client": {
                    "clientName": "ANDROID_VR",
                    "clientVersion": "1.60.19",
                    "deviceMake": "Oculus",
                    "deviceModel": "Quest 3",
                    "osName": "Android",
                    "osVersion": "12L",
                    "androidSdkVersion": 32,
                    "hl": "en",
                    "gl": "PK"
                }
            },
            "contentCheckOk": True,
            "racyCheckOk": True
        }).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "com.google.android.apps.youtube.vr.oculus/1.60.19 (Linux; U; Android 12L; eureka-user Build/SQ3A.220605.009.A1) gzip",
            "X-YouTube-Client-Name": "28",
            "X-YouTube-Client-Version": "1.60.19"
        }

        req = urllib.request.Request(api_url, data=payload, headers=headers)

        with opener.open(req, timeout=15) as resp:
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
