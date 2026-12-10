import time, threading, schedule
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request
from scraper import run_full_scan_by_day

app = Flask(__name__)
CACHE = {"last_update": "מתעדכן...", "winner_count": 0, "days_data": {}, "is_scanning": False, "last_ts": 0}

def update_board():
    if CACHE["is_scanning"]: return
    CACHE["is_scanning"] = True
    try:
        days_map, total = run_full_scan_by_day()
        CACHE["days_data"] = days_map
        CACHE["winner_count"] = total
        CACHE["last_update"] = datetime.now().strftime("%d.%m.%Y | %H:%M")
        CACHE["last_ts"] = time.time()
    finally:
        CACHE["is_scanning"] = False

@app.route("/")
def index():
    if (time.time() - CACHE["last_ts"] > 600) and not CACHE["is_scanning"]:
        threading.Thread(target=update_board, daemon=True).start()
    days_list = list(CACHE["days_data"].keys())
    selected_day = request.args.get("day") or (days_list[0] if days_list else datetime.now().strftime("%d.%m.%Y"))
    matches = CACHE["days_data"].get(selected_day, [])
    return render_template("index.html", matches=matches, days_list=days_list, selected_day=selected_day, last_update=CACHE["last_update"], winner_count=CACHE["winner_count"])

@app.route("/refresh")
def refresh_now():
    if not CACHE["is_scanning"]:
        threading.Thread(target=update_board, daemon=True).start()
    return redirect(url_for("index"))

def loop():
    schedule.every(15).minutes.do(update_board)
    while True:
        schedule.run_pending()
        time.sleep(15)

if __name__ == "__main__":
    threading.Thread(target=update_board, daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()
    app.run(host="0.0.0.0", port=5050)