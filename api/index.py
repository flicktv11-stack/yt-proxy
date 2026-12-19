import hashlib
import http.cookiejar
import json
import os
import re
import time
import urllib.request
import urllib.error
from flask import Flask, request, Response, stream_with_context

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
    m_host = ".".join(["m", "youtube", "com"])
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
            return "No API key", 502
        api_key = key_match.group(1)

        vis_match = re.search(r'"VISITOR_DATA":"([^"]+)"', html)
        visitor_data = vis_match.group(1) if vis_match else ""

        # MWEB (Mobile Web) client + Cookies — googlevideo 403 bypass ke liye
        api_url = f"https://{m_host}/youtubei/v1/player?key={api_key}&prettyPrint=false"
        payload = json.dumps({
            "videoId": vid,
            "context": {
                "client": {
                    "clientName": "MWEB",
                    "clientVersion": "2.20240724.00.00",
                    "visitorData": visitor_data,
                    "hl": "en",
                    "gl": "PK"
                }
            },
            "contentCheckOk": True,
            "racyCheckOk": True
        }).encode("utf-8")

        m_ua = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
        headers = {
            "Content-Type": "application/json",
            "User-Agent": m_ua,
            "X-YouTube-Client-Name": "2",
            "X-YouTube-Client-Version": "2.20240724.00.00",
            "Origin": f"https://{m_host}",
            "Referer": f"https://{m_host}/watch?v={vid}"
        }
        if visitor_data:
            headers["X-Goog-Visitor-Id"] = visitor_data
        auth = get_sapisidhash(cj, f"https://{m_host}") or get_sapisidhash(cj, origin)
        if auth:
            headers["Authorization"] = auth

        req = urllib.request.Request(api_url, data=payload, headers=headers)

        with opener.open(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            s_data = data.get("streamingData", {})
            stream_url = None
            for f in s_data.get("formats", []):
                if f.get("url"):
                    stream_url = f["url"]
                    break

            if not stream_url:
                status = data.get("playabilityStatus", {}).get("status", "UNKNOWN")
                return f"No stream | Status: {status}", 502

        v_headers = {
            "User-Agent": m_ua,
            "Origin": f"https://{m_host}",
            "Referer": f"https://{m_host}/"
        }
        if request.headers.get("Range"):
            v_headers["Range"] = request.headers.get("Range")

        v_req = urllib.request.Request(stream_url, headers=v_headers)
        v_resp = opener.open(v_req, timeout=20)

        resp_headers = {
            "Content-Type": v_resp.headers.get("Content-Type", "video/mp4"),
            "Accept-Ranges": "bytes",
            "Access-Control-Allow-Origin": "*"
        }
        if v_resp.headers.get("Content-Length"):
            resp_headers["Content-Length"] = v_resp.headers.get("Content-Length")
        if v_resp.headers.get("Content-Range"):
            resp_headers["Content-Range"] = v_resp.headers.get("Content-Range")

        def generate():
            try:
                while True:
                    chunk = v_resp.read(65536)
                    if not chunk:
                        break
                    yield chunk
            finally:
                v_resp.close()

        return Response(
            stream_with_context(generate()),
            status=v_resp.status,
            headers=resp_headers
        )

    except urllib.error.HTTPError as e:
        return f"HTTP {e.code} on {e.url[:60]}", 502
    except Exception as e:
        return f"Error: {str(e)}", 502
