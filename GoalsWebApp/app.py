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
}

WINNER_LEAGUES = [
    "isr.1", "isr.2", "isr.state_cup", "isr.toto_cup",
    "uefa.champions", "uefa.europa", "uefa.europa.conf", "uefa.nations",
    "eng.1", "eng.2", "eng.3", "eng.4", "eng.fa", "eng.league_cup",
    "esp.1", "esp.2", "esp.copa_del_rey",
    "ita.1", "ita.2", "ita.coppa_italia",
    "ger.1", "ger.2", "ger.dfb_pokal",
    "fra.1", "fra.2", "fra.coupe_de_france",
    "ned.1", "ned.2", "por.1", "bel.1", "tur.1", "sco.1",
    "gre.1", "aut.1", "sui.1", "den.1", "nor.1", "swe.1",
    "pol.1", "cze.1", "rou.1", "cro.1", "srb.1", "bul.1",
    "bra.1", "arg.1", "usa.1", "mex.1", "jpn.1", "kor.1", "aus.1", "sau.1"
]

TRANSLATE_CACHE = {}

def to_hebrew(text):
    if not text:
        return ""
    if re.search(r"[\u0590-\u05FF]", text):
        return text
    if text in TRANSLATE_CACHE:
        return TRANSLATE_CACHE[text]
    try:
        host = "translate." + "googleapis.com"
        url = f"https://{host}/translate_a/single"
        params = {"client": "gtx", "sl": "en", "tl": "iw", "dt": "t", "q": text}
        resp = requests.get(url, params=params, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            he_text = "".join([part[0] for part in data[0] if part[0]])
            if he_text:
                TRANSLATE_CACHE[text] = he_text
                return he_text
    except Exception:
        pass
    return text

def get_israel_now():
    return datetime.now(timezone.utc) + timedelta(hours=2)

def fetch_league_games(league_slug, date_str):
    host = "site.api." + "espn.com"
    url = f"https://{host}/apis/site/v2/sports/soccer/{league_slug}/scoreboard?dates={date_str}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            leagues_info = data.get("leagues", [])
            league_name = leagues_info[0].get("name", league_slug) if leagues_info else league_slug
            events = data.get("events", [])
            for ev in events:
                ev["_league_title"] = league_name
            return events
    except Exception:
        pass
    return []
    def get_team_18m_history(team_id, team_name_he):
    """בדיקת היסטוריית 18 חודשים אחורה (שנה וחצי) ומשחקים מרובי שערים"""
    if not team_id:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0, "high_matches": []}
    host = "site.api." + "espn.com"
    now_dt = datetime.now(timezone.utc)
    cutoff_dt = now_dt - timedelta(days=545)  # שנה וחצי (18 חודשים)

    # שליפת העונה הנוכחית והעונה הקודמת לכיסוי מלא של שנה וחצי
    years = [now_dt.year, now_dt.year - 1]
    all_events = []
    seen_ev = set()

    for yr in years:
        url = f"https://{host}/apis/site/v2/sports/soccer/all/teams/{team_id}/schedule?season={yr}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    eid = ev.get("id")
                    if eid and eid not in seen_ev:
                        seen_ev.add(eid)
                        all_events.append(ev)
        except Exception:
            continue

    goals_list = []
    high_matches = []

    for ev in reversed(all_events):
        comp = ev.get("competitions", [{}])[0]
        completed = comp.get("status", {}).get("type", {}).get("completed", False)
        if not completed:
            continue
        raw_d = ev.get("date", "")
        try:
            ev_dt = datetime.strptime(raw_d[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
            if ev_dt < cutoff_dt:
                continue
            d_str = ev_dt.strftime("%d.%m.%Y")
        except Exception:
            d_str = ""

        competitors = comp.get("competitors", [])
        if len(competitors) == 2:
            try:
                t1 = to_hebrew(competitors[0].get("team", {}).get("displayName", ""))
                t2 = to_hebrew(competitors[1].get("team", {}).get("displayName", ""))
                s1_raw = competitors[0].get("score", 0)
                s2_raw = competitors[1].get("score", 0)
                s1 = int(float(s1_raw.get("value", 0) if isinstance(s1_raw, dict) else s1_raw))
                s2 = int(float(s2_raw.get("value", 0) if isinstance(s2_raw, dict) else s2_raw))
                tot = s1 + s2
                goals_list.append(tot)
                if tot >= 6:
                    tag = "🔥 7+ שערים" if tot >= 7 else "⚽ 6 שערים"
                    high_matches.append(f"{d_str}: {t1} {s1}-{s2} {t2} ({tot} שערים - {tag})")
            except Exception:
                continue

    if not goals_list:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0, "high_matches": []}

    avg_goals = round(sum(goals_list) / len(goals_list), 2)
    g6 = sum(1 for g in goals_list if g == 6)
    g7 = sum(1 for g in goals_list if g >= 7)
    return {
        "avg": avg_goals,
        "g6": g6,
        "g7": g7,
        "sample": len(goals_list),
        "high_matches": high_matches[:6]
    }

def process_event(ev):
    comp = ev.get("competitions", [{}])[0]
    competitors = comp.get("competitors", [])
    if len(competitors) != 2:
        return None
    home_obj = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
    away_obj = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
    home_team = home_obj.get("team", {})
    away_team = away_obj.get("team", {})

    home_he = to_hebrew(home_team.get("displayName", ""))
    away_he = to_hebrew(away_team.get("displayName", ""))
    league_he = to_hebrew(ev.get("_league_title", "כדורגל"))

    h_stats = get_team_18m_history(home_team.get("id"), home_he)
    a_stats = get_team_18m_history(away_team.get("id"), away_he)
    if h_stats["sample"] == 0 and a_stats["sample"] == 0:
        return None

    combined_avg = round((h_stats["avg"] + a_stats["avg"]) / 2, 2) if (h_stats["sample"] and a_stats["sample"]) else max(h_stats["avg"], a_stats["avg"])
    total_g6 = h_stats["g6"] + a_stats["g6"]
    total_g7 = h_stats["g7"] + a_stats["g7"]
    score = (total_g7 * 3.5) + (total_g6 * 1.5) + combined_avg

    raw_date = ev.get("date", "")
    try:
        dt_utc = datetime.strptime(raw_date[:16], "%Y-%m-%dT%H:%M")
        dt_il = dt_utc + timedelta(hours=2)
        date_fmt = dt_il.strftime("%d.%m.%Y")
        time_fmt = dt_il.strftime("%H:%M")
    except Exception:
        date_fmt, time_fmt = "", ""

    info_lines = [
        f"מסגרת: {league_he}",
        f"נתוני 18 חודשים אחרונים — {home_he}: {h_stats['g7']} משחקי 7+ שערים, {h_stats['g6']} משחקי 6 שערים (מתוך {h_stats['sample']} משחקים, ממוצע {h_stats['avg']})",
        f"נתוני 18 חודשים אחרונים — {away_he}: {a_stats['g7']} משחקי 7+ שערים, {a_stats['g6']} משחקי 6 שערים (מתוך {a_stats['sample']} משחקים, ממוצע {a_stats['avg']})",
    ]
    all_high = h_stats["high_matches"] + a_stats["high_matches"]
    if all_high:
        info_lines.append("משחקים מרובי שערים בולטים בשנה וחצי האחרונות:")
        info_lines.extend(["• " + m for m in all_high[:8]])
    else:
        info_lines.append("לא נמצאו משחקים של 6+ שערים ב-18 החודשים האחרונים.")

    return {
        "home": home_he,
        "away": away_he,
        "date": date_fmt,
        "time": time_fmt,
        "avg": combined_avg,
        "g6": total_g6,
        "g7": total_g7,
        "score": round(score, 2),
        "info": "\n".join(info_lines)
    }

def build_daily_recommendations():
    now_il = get_israel_now()
    days_output = []
    for offset in range(2):
        target_dt = now_il + timedelta(days=offset)
        espn_date = target_dt.strftime("%Y%m%d")
        all_events = []
        with ThreadPoolExecutor(max_workers=12) as executor:
            futures = [executor.submit(fetch_league_games, lg, espn_date) for lg in WINNER_LEAGUES]
            for f in futures:
                all_events.extend(f.result())

        seen_ids = set()
        unique_events = []
        for ev in all_events:
            ev_id = ev.get("id")
            if ev_id and ev_id not in seen_ids:
                seen_ids.add(ev_id)
                unique_events.append(ev)

        valid_games = []
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(process_event, ev) for ev in unique_events]
            for f in futures:
                res = f.result()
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
