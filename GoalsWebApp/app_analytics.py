import os, json, base64, threading, zlib, struct, requests
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request, Response

analytics_bp = Blueprint("analytics_bp", __name__)
STATS_FILE = os.path.join(os.path.dirname(__file__), "app_stats.json")
STATS_LOCK = threading.Lock()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_STATS_PATH = "GoalsWebApp/app_stats.json"

def _il_today():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")

def _gh_url():
    return "https://api." + "https://github.com" + GITHUB_REPO + "/contents/" + GITHUB_STATS_PATH
    
def _default_stats():
    return {"total_visits": 0, "app_opens": 0, "install_clicks": 0, "installed_confirmed": 0, "daily_visits": {}}

def _gh_load_stats():
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    try:
        r = requests.get(_gh_url(), headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}, timeout=6)
        if r.status_code == 200:
            data = json.loads(base64.b64decode(r.json().get("content", "")).decode("utf-8", errors="ignore"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return None

def _gh_push_stats(snapshot):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return
    try:
        url = _gh_url()
        hdrs = {"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
        sha = None
        r_get = requests.get(url, headers=hdrs, timeout=6)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
        body = {"message": "Update persistent app stats", "content": base64.b64encode(json.dumps(snapshot, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")}
        if sha:
            body["sha"] = sha
        requests.put(url, headers=hdrs, json=body, timeout=8)
    except Exception:
        pass

def _init_stats():
    base = _default_stats()
    gh = _gh_load_stats()
    if isinstance(gh, dict):
        base.update(gh)
        return base
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                base.update(json.load(f))
        except Exception:
            pass
    return base

STATS_CACHE = _init_stats()

def _persist_now():
    snap = json.loads(json.dumps(STATS_CACHE))
    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    threading.Thread(target=_gh_push_stats, args=(snap,), daemon=True).start()

def _format_response(data):
    today = _il_today()
    downloads = max(data.get("installed_confirmed", 0), data.get("install_clicks", 0))
    return {
        "ok": True,
        "today": today,
        "today_visits": data.get("daily_visits", {}).get(today, 0),
        "total_visits": data.get("total_visits", 0),
        "downloads": downloads,
        "app_opens": data.get("app_opens", 0),
    }

def _make_png_icon(size):
    rows = []
    border = max(6, size // 16)
    inner = max(12, size // 8)
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            if x < border or x >= size - border or y < border or y >= size - border:
                row.extend((212, 175, 55, 255))
            elif (inner <= x < inner + border and inner <= y < size - inner) or (size - inner - border <= x < size - inner and inner <= y < size - inner) or (inner <= y < inner + border and inner <= x < size - inner) or (size - inner - border <= y < size - inner and inner <= x < size - inner):
                row.extend((245, 208, 97, 255))
            else:
                row.extend((7, 7, 9, 255))
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack("!IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")

@analytics_bp.route("/api/track", methods=["POST"])
def track_event():
    payload = request.get_json(silent=True) or {}
    event = str(payload.get("event", "")).strip()
    today = _il_today()
    with STATS_LOCK:
        if event == "visit":
            STATS_CACHE["total_visits"] = STATS_CACHE.get("total_visits", 0) + 1
            daily = STATS_CACHE.setdefault("daily_visits", {})
            daily[today] = daily.get(today, 0) + 1
        elif event == "app_open":
            STATS_CACHE["app_opens"] = STATS_CACHE.get("app_opens", 0) + 1
        elif event == "install_click":
            STATS_CACHE["install_clicks"] = STATS_CACHE.get("install_clicks", 0) + 1
        elif event == "installed":
            STATS_CACHE["installed_confirmed"] = STATS_CACHE.get("installed_confirmed", 0) + 1
        _persist_now()
        return jsonify(_format_response(STATS_CACHE))

@analytics_bp.route("/api/app-stats", methods=["GET"])
def get_stats():
    with STATS_LOCK:
        return jsonify(_format_response(STATS_CACHE))

@analytics_bp.route("/app-icon-192.png")
def app_icon_192():
    return Response(_make_png_icon(192), mimetype="image/png")

@analytics_bp.route("/app-icon-512.png")
def app_icon_512():
    return Response(_make_png_icon(512), mimetype="image/png")

@analytics_bp.route("/sw.js")
def root_sw():
    js = 'self.addEventListener("install",function(e){self.skipWaiting();});self.addEventListener("activate",function(e){e.waitUntil(clients.claim());});self.addEventListener("fetch",function(e){e.respondWith(fetch(e.request));});'
    return Response(js, mimetype="application/javascript")

@analytics_bp.route("/ping", methods=["GET", "HEAD"])
def ping_alive():
    return Response("OK", status=200, mimetype="text/plain")
    
