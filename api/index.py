import hashlib
import http.cookiejar
import json
import os
import re
import time
import urllib.request
import urllib.error
from flask import Flask, request, redirect

app = Flask(__name__)

def get_sapisidhash(cj, origin):
    sapisid = None
    for c in cj:
        if c.name in ("SAPISID", "__Secure-3PAPISID"):
            sapisid = c.value
            break
    if not sapisid:
        return None
    ts = str(int(time.time()))
    digest = hashlib.sha1(f"{ts} {sapisid} {origin}".encode("utf-8")).hexdigest()
    return f"SAPISIDHASH {ts}_{digest}"

@app.route("/")
def stream():
    vid = request.args.get("v", "").strip()
    if not vid:
        return "Missing ?v=", 400

    host = ".".join(["www", "youtube", "com"])
    origin = f"https://{host}"
    watch_url = f"{origin}/watch?v={vid}"

    cj = http.cookiejar.MozillaCookieJar()
    base_dir = os.path.dirname(__file__)
    for p in [os.path.join(base_dir, "cookies.txt"), os.path.join(base_dir, "..", "cookies.txt")]:
        if os.path.exists(p):
            try:
                cj.load(p, ignore_discard=True, ignore_expires=True)
                break
            except Exception:
                pass

    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    try:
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
            return f"No API key (Cookies: {len(cj)})", 502
        api_key = key_match.group(1)

        vis_match = re.search(r'"VISITOR_DATA":"([^"]+)"', html)
        visitor_data = vis_match.group(1) if vis_match else ""

        api_url = f"{origin}/youtubei/v1/player?key={api_key}&prettyPrint=false"
        payload = json.dumps({
            "videoId": vid,
            "context": {
                "client": {
                    "clientName": "WEB",
                    "clientVersion": "2.20240724.00.00",
                    "visitorData": visitor_data,
                    "hl": "en",
                    "gl": "PK"
                }
            },
            "contentCheckOk": True,
            "racyCheckOk": True
        }).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "X-YouTube-Client-Name": "1",
            "X-YouTube-Client-Version": "2.20240724.00.00",
            "Origin": origin,
            "Referer": watch_url
        }
        if visitor_data:
            headers["X-Goog-Visitor-Id"] = visitor_data
        auth = get_sapisidhash(cj, origin)
        if auth:
            headers["Authorization"] = auth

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
            return f"No stream (Cookies: {len(cj)}, Auth: {bool(auth)}) | Status: {status} | Reason: {reason}", 502

    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:200]
        return f"HTTP {e.code} (Cookies: {len(cj)}): {err_body}", 502
    except Exception as e:
        return f"Error (Cookies: {len(cj)}): {str(e)}", 502
