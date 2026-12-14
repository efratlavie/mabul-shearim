import os
import json
import zlib
import struct
from datetime import datetime
from flask import Blueprint, jsonify, request, Response

analytics_bp = Blueprint("analytics_bp", __name__)

STATS_FILE = os.path.join(os.path.dirname(__file__), "app_stats.json")

def _load_stats():
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "total_visits": 0,
        "app_opens": 0,
        "install_clicks": 0,
        "installed_confirmed": 0,
        "daily_visits": {},
    }

def _save_stats(data):
    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def _format_response(data):
    today = datetime.now().strftime("%d.%m.%Y")
    downloads = max(
        data.get("installed_confirmed", 0),
        data.get("install_clicks", 0),
    )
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
            elif (
                (inner <= x < inner + border and inner <= y < size - inner)
                or (size - inner - border <= x < size - inner and inner <= y < size - inner)
                or (inner <= y < inner + border and inner <= x < size - inner)
                or (size - inner - border <= y < size - inner and inner <= x < size - inner)
            ):
                row.extend((245, 208, 97, 255))
            else:
                row.extend((7, 7, 9, 255))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )

@analytics_bp.route("/api/track", methods=["POST"])
def track_event():
    payload = request.get_json(silent=True) or {}
    event = str(payload.get("event", "")).strip()
    today = datetime.now().strftime("%d.%m.%Y")
    data = _load_stats()

    if event == "visit":
        data["total_visits"] = data.get("total_visits", 0) + 1
        daily = data.setdefault("daily_visits", {})
        daily[today] = daily.get(today, 0) + 1
    elif event == "app_open":
        data["app_opens"] = data.get("app_opens", 0) + 1
    elif event == "install_click":
        data["install_clicks"] = data.get("install_clicks", 0) + 1
    elif event == "installed":
        data["installed_confirmed"] = data.get("installed_confirmed", 0) + 1

    _save_stats(data)
    return jsonify(_format_response(data))

@analytics_bp.route("/api/app-stats", methods=["GET"])
def get_stats():
    return jsonify(_format_response(_load_stats()))

@analytics_bp.route("/app-icon-192.png")
def app_icon_192():
    return Response(_make_png_icon(192), mimetype="image/png")

@analytics_bp.route("/app-icon-512.png")
def app_icon_512():
    return Response(_make_png_icon(512), mimetype="image/png")

@analytics_bp.route("/sw.js")
def root_sw():
    js = (
        'self.addEventListener("install",function(e){self.skipWaiting();});'
        'self.addEventListener("activate",function(e){e.waitUntil(clients.claim());});'
        'self.addEventListener("fetch",function(e){e.respondWith(fetch(e.request));});'
    )
    return Response(js, mimetype="application/javascript")
@analytics_bp.route("/ping", methods=["GET", "HEAD"])
def ping_alive():
    return Response("OK", status=200, mimetype="text/plain")
