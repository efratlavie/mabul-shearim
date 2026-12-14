import os
import json
from datetime import datetime
from flask import Blueprint, jsonify, request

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
