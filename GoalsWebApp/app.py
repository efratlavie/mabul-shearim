import os
import re
import time
import threading
import requests
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, jsonify

app = Flask(__name__)

CACHE_LOCK = threading.Lock()
CACHE_DATA = {"days": [], "last_updated": None, "status": "initializing"}
REFRESH_INTERVAL_SECONDS = 600  # 10 דקות

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
}

def scrape_winner_games():
    """שליפת משחקי הכדורגל הפעילים מתוכניית הווינר בלבד"""
    winner_matches = []
    urls = [
        "https://winner.co.il",
        "https://winner.co.il",
    ]
    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                items = data if isinstance(data, list) else data.get("games", data.get("events", []))
                for item in items:
                    home = str(item.get("homeTeam") or item.get("team1") or item.get("participant1") or "").strip()
                    away = str(item.get("awayTeam") or item.get("team2") or item.get("participant2") or "").strip()
                    start_time = str(item.get("startTime") or item.get("eventTime") or item.get("date") or "")
                    if home and away:
                        winner_matches.append({
                            "home": home,
                            "away": away,
                            "raw_time": start_time
                        })
                if winner_matches:
                    return winner_matches
        except Exception:
            continue
    return winner_matches

def fetch_espn_scoreboard(date_str):
    """שליפת נתוני משחקים וסטטיסטיקות מ-ESPN לפי תאריך YYYYMMDD"""
    url = f"https://espn.com{date_str}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        if resp.status_code == 200:
            return resp.json().get("events", [])
    except Exception:
        pass
    return []

def get_team_recent_stats(team_id):
    """חישוב ממוצע שערים, משחקי 6 שערים ומשחקי 7+ שערים מ-10 המשחקים האחרונים"""
    url = f"https://espn.com{team_id}/schedule"
    goals_list = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code == 200:
            events = resp.json().get("events", [])
            for ev in reversed(events):
                comp = ev.get("competitions", [{}])[0]
                status = comp.get("status", {}).get("type", {}).get("completed", False)
                if not status:
                    continue
                competitors = comp.get("competitors", [])
                if len(competitors) == 2:
                    try:
                        s1 = int(float(competitors[0].get("score", {}).get("value", competitors[0].get("score", 0))))
                        s2 = int(float(competitors[1].get("score", {}).get("value", competitors[1].get("score", 0))))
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

def is_in_winner(home_en, away_en, home_he, away_he, winner_list):
    """בדיקה קשיחה שהמשחק אכן קיים בתוכניית הווינר"""
    if not winner_list:
        return False
    h_tokens = set(normalize_name(home_en).split() + normalize_name(home_he).split())
    a_tokens = set(normalize_name(away_en).split() + normalize_name(away_he).split())
    h_tokens = {t for t in h_tokens if len(t) > 2}
    a_tokens = {t for t in a_tokens if len(t) > 2}

    for w in winner_list:
        w_str = normalize_name(f"{w['home']} {w['away']}")
        if any(t in w_str for t in h_tokens) and any(t in w_str for t in a_tokens):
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
    home_he = home_team.get("shortDisplayName", home_en)
    away_he = away_team.get("shortDisplayName", away_en)

    # סינון קשיח: אם המשחק לא מופיע בתוכניית הווינר – דלג עליו!
    if not is_in_winner(home_en, away_en, home_he, away_he, winner_list):
        return None

    home_id = home_team.get("id")
    away_id = away_team.get("id")

    h_stats = get_team_recent_stats(home_id)
    a_stats = get_team_recent_stats(away_id)

    combined_avg = round((h_stats["avg"] + a_stats["avg"]) / 2, 2) if (h_stats["sample"] and a_stats["sample"]) else max(h_stats["avg"], a_stats["avg"])
    total_g6 = h_stats["g6"] + a_stats["g6"]
    total_g7 = h_stats["g7"] + a_stats["g7"]

    # ניקוד משוקלל המעדיף ריבוי משחקי 7+ שערים וממוצע שערים גבוה
    score = (total_g7 * 3.0) + (total_g6 * 1.5) + combined_avg

    raw_date = ev.get("date", "")
    try:
        dt_utc = datetime.strptime(raw_date[:16], "%Y-%m-%dT%H:%M")
        dt_il = dt_utc + timedelta(hours=2)
        date_fmt = dt_il.strftime("%d.%m.%Y")
        time_fmt = dt_il.strftime("%H:%M")
    except Exception:
        date_fmt = ""
        time_fmt = ""

    league_name = ev.get("season", {}).get("slug", "") or "כדורגל"

    return {
        "home": home_en,
        "away": away_en,
        "league": league_name,
        "date": date_fmt,
        "time": time_fmt,
        "avg": combined_avg,
        "g6": total_g6,
        "g7": total_g7,
        "score": round(score, 2),
        "info": f"ממוצע {home_en}: {h_stats['avg']} | ממוצע {away_en}: {a_stats['avg']}"
    }

def build_daily_recommendations():
    winner_list = scrape_winner_games()
    now_il = datetime.utcnow() + timedelta(hours=2)
    days_output = []

    for offset in range(2):  # היום ומחר
        target_dt = now_il + timedelta(days=offset)
        espn_date = target_dt.strftime("%Y%m%d")
        display_date = target_dt.strftime("%d.%m.%Y")

        events = fetch_espn_scoreboard(espn_date)
        valid_games = []

        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(process_event, ev, winner_list) for ev in events]
            for f in futures:
                res = f.result()
                if res:
                    valid_games.append(res)

        # מיון מהחזק ביותר ובחירת עד 5 משחקים מהתוכנייה בלבד
        valid_games.sort(key=lambda x: x["score"], reverse=True)
        top_5 = valid_games[:5]

        days_output.append({
            "date": display_date,
            "games": top_5
        })

    with CACHE_LOCK:
        CACHE_DATA["days"] = days_output
        CACHE_DATA["last_updated"] = (datetime.utcnow() + timedelta(hours=2)).strftime("%H:%M:%S")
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
    return render_template("index.html", data=data_copy)

@app.route("/api/games")
def api_games():
    with CACHE_LOCK:
        return jsonify(CACHE_DATA)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
