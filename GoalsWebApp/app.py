import os
import re
import time
import threading
import requests
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, jsonify

app = Flask(__name__)

CACHE_LOCK = threading.Lock()
CACHE_DATA = {"days": [], "last_updated": None, "status": "initializing"}
REFRESH_INTERVAL_SECONDS = 600

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
}

def get_israel_now():
    return datetime.now(timezone.utc) + timedelta(hours=2)

def scrape_winner_games():
    winner_matches = []
    w_base = "https://" + "www.winner.co.il"
    w_api = "https://" + "api.winner.co.il"
    endpoints = [
        w_api + "/v2/publicapi/GetCMSTable",
        w_base + "/api/v2/publicapi/GetCMSTable",
        w_base + "/main/games",
    ]
    for url in endpoints:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=12)
            if resp.status_code == 200:
                text = resp.text.strip()
                if text.startswith("{") or text.startswith("["):
                    data = resp.json()
                    items = data if isinstance(data, list) else (
                        data.get("games") or data.get("events") or data.get("markets") or data.get("rows") or []
                    )
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        sport = str(item.get("sportId") or item.get("sport") or "").lower()
                        if sport and sport not in ["1", "soccer", "football", "כדורגל", ""]:
                            continue
                        home = str(item.get("homeTeam") or item.get("team1") or item.get("participant1") or item.get("home") or "").strip()
                        away = str(item.get("awayTeam") or item.get("team2") or item.get("participant2") or item.get("away") or "").strip()
                        desc = str(item.get("description") or item.get("eventName") or "").strip()
                        if not home and " - " in desc:
                            parts = desc.split(" - ", 1)
                            home, away = parts[0].strip(), parts[1].strip()
                        if home and away:
                            winner_matches.append({"home": home, "away": away})
                if winner_matches:
                    return winner_matches
        except Exception:
            continue
    return winner_matches
    def fetch_espn_scoreboard(date_str):
    host = "site.api." + "espn.com"
    path = "/apis/site/v2/sports/soccer/all/scoreboard"
    url = "https://" + host + path + "?dates=" + date_str
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            return resp.json().get("events", [])
    except Exception:
        pass
    return []

def get_team_recent_stats(team_id):
    if not team_id:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0}
    host = "site.api." + "espn.com"
    path = "/apis/site/v2/sports/soccer/all/teams/" + str(team_id) + "/schedule"
    url = "https://" + host + path
    goals_list = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        if resp.status_code == 200:
            events = resp.json().get("events", [])
            for ev in reversed(events):
                comp = ev.get("competitions", [{}])[0]
                completed = comp.get("status", {}).get("type", {}).get("completed", False)
                if not completed:
                    continue
                competitors = comp.get("competitors", [])
                if len(competitors) == 2:
                    try:
                        s1_raw = competitors[0].get("score", 0)
                        s2_raw = competitors[1].get("score", 0)
                        s1 = int(float(s1_raw.get("value", 0) if isinstance(s1_raw, dict) else s1_raw))
                        s2 = int(float(s2_raw.get("value", 0) if isinstance(s2_raw, dict) else s2_raw))
                        goals_list.append(s1 + s2)
                    except Exception:
                        continue
                if len(goals_list) >= 10:
                    break
    except Exception:
        pass
    if not goals_list:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0}
    avg_goals = round(sum(goals_list) / len(goals_list), 2)
    g6 = sum(1 for g in goals_list if g == 6)
    g7 = sum(1 for g in goals_list if g >= 7)
    return {"avg": avg_goals, "g6": g6, "g7": g7, "sample": len(goals_list)}

def normalize_name(name):
    return re.sub(r"[^a-zA-Z0-9\u0590-\u05FF ]", "", name.lower()).strip()

HE_TO_EN_HINTS = {
    "ריאל מדריד": "real madrid", "ברצלונה": "barcelona", "אתלטיקו מדריד": "atletico madrid",
    "מנצסטר סיטי": "manchester city", "מנצסטר יונייטד": "manchester united", "ליברפול": "liverpool",
    "ארסנל": "arsenal", "צלסי": "chelsea", "טוטנהאם": "tottenham", "באיירן מינכן": "bayern munich",
    "דורטמונד": "dortmund", "יובנטוס": "juventus", "אינטר": "inter", "מילאן": "milan",
    "נאפולי": "napoli", "פריז סן זרמן": "paris saint germain", "אייאקס": "ajax",
    "פיינורד": "feyenoord", "בנפיקה": "benfica", "פורטו": "porto", "ספורטינג ליסבון": "sporting",
    "גלאטסראיי": "galatasaray", "פנרבחצה": "fenerbahce", "בשיקטאש": "besiktas",
    "סלטיק": "celtic", "ריינגרס": "rangers", "מכבי תל אביב": "maccabi tel aviv",
    "מכבי חיפה": "maccabi haifa", "הפועל באר שבע": "hapoel beer sheva", "ביתר ירושלים": "beitar jerusalem",
}

def expand_winner_tokens(w_team_name):
    norm = normalize_name(w_team_name)
    tokens = {t for t in norm.split() if len(t) > 2}
    for he_key, en_val in HE_TO_EN_HINTS.items():
        if he_key in norm:
            tokens.update(en_val.split())
    return tokens

def is_in_winner(home_en, away_en, home_short, away_short, winner_list):
    if not winner_list:
        return False
    h_espn = {t for t in normalize_name(f"{home_en} {home_short}").split() if len(t) > 2}
    a_espn = {t for t in normalize_name(f"{away_en} {away_short}").split() if len(t) > 2}
    for w in winner_list:
        w_h = expand_winner_tokens(w["home"])
        w_a = expand_winner_tokens(w["away"])
        if (h_espn & w_h) and (a_espn & w_a):
            return True
    return False
    def process_event(ev, winner_list):
    comp = ev.get("competitions", [{}])[0]
    competitors = comp.get("competitors", [])
    if len(competitors) != 2:
        return None
    home_obj = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
    away_obj = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
    home_team = home_obj.get("team", {})
    away_team = away_obj.get("team", {})
    home_en = home_team.get("displayName", "")
    away_en = away_team.get("displayName", "")
    home_short = home_team.get("shortDisplayName", home_en)
    away_short = away_team.get("shortDisplayName", away_en)
    if not is_in_winner(home_en, away_en, home_short, away_short, winner_list):
        return None
    h_stats = get_team_recent_stats(home_team.get("id"))
    a_stats = get_team_recent_stats(away_team.get("id"))
    combined_avg = round((h_stats["avg"] + a_stats["avg"]) / 2, 2) if (h_stats["sample"] and a_stats["sample"]) else max(h_stats["avg"], a_stats["avg"])
    total_g6 = h_stats["g6"] + a_stats["g6"]
    total_g7 = h_stats["g7"] + a_stats["g7"]
    score = (total_g7 * 3.0) + (total_g6 * 1.5) + combined_avg
    raw_date = ev.get("date", "")
    try:
        dt_utc = datetime.strptime(raw_date[:16], "%Y-%m-%dT%H:%M")
        dt_il = dt_utc + timedelta(hours=2)
        date_fmt = dt_il.strftime("%d.%m.%Y")
        time_fmt = dt_il.strftime("%H:%M")
    except Exception:
        date_fmt, time_fmt = "", ""
    return {
        "home": home_en, "away": away_en, "date": date_fmt, "time": time_fmt,
        "avg": combined_avg, "g6": total_g6, "g7": total_g7, "score": round(score, 2),
        "info": f"ממוצע שערים ({home_en}): {h_stats['avg']} | ממוצע שערים ({away_en}): {a_stats['avg']}"
    }

def build_daily_recommendations():
    winner_list = scrape_winner_games()
    now_il = get_israel_now()
    days_output = []
    for offset in range(2):
        target_dt = now_il + timedelta(days=offset)
        events = fetch_espn_scoreboard(target_dt.strftime("%Y%m%d"))
        valid_games = []
        with ThreadPoolExecutor(max_workers=8) as executor:
            for res in [f.result() for f in [executor.submit(process_event, ev, winner_list) for ev in events]]:
                if res:
                    valid_games.append(res)
        valid_games.sort(key=lambda x: x["score"], reverse=True)
        days_output.append({"date": target_dt.strftime("%d.%m.%Y"), "games": valid_games[:5]})
    with CACHE_LOCK:
        CACHE_DATA["days"] = days_output
        CACHE_DATA["last_updated"] = get_israel_now().strftime("%H:%M:%S")
        CACHE_DATA["status"] = "ready"

def background_worker():
    while True:
        try:
            build_daily_recommendations()
        except Exception:
            pass
        time.sleep(REFRESH_INTERVAL_SECONDS)

threading.Thread(target=background_worker, daemon=True).start()

@app.route("/")
def index():
    with CACHE_LOCK:
        data_copy = dict(CACHE_DATA)
    if not data_copy.get("days"):
        now_il = get_israel_now()
        data_copy["days"] = [
            {"date": now_il.strftime("%d.%m.%Y"), "games": []},
            {"date": (now_il + timedelta(days=1)).strftime("%d.%m.%Y"), "games": []},
        ]
    return render_template("index.html", data=data_copy)

@app.route("/api/games")
def api_games():
    with CACHE_LOCK:
        return jsonify(CACHE_DATA)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
