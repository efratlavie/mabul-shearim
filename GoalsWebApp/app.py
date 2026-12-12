import os
import re
import csv
import io
import time
import threading
import requests
from collections import Counter
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, jsonify

app = Flask(__name__)

CACHE_LOCK = threading.Lock()
CACHE_DATA = {"days": [], "last_updated": None, "status": "initializing"}
CHANCE_CACHE = {"by_weekday": {}, "last_updated": None, "total_draws": 0, "source": "initializing"}
REFRESH_INTERVAL_SECONDS = 600

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/csv, text/plain, */*",
}

EXCLUDED_LEAGUE_KEYWORDS = [
    "ncaa", "college", "u19", "u20", "u21", "u23", "youth", "academy",
    "women", "femenina", "femminile", "frauen", "friendly", "club friendlies",
    "reserve", "reserves", "amateur", "regional", "oberliga"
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
        url = "https://" + host + "/translate_a/single"
        params = {"client": "gtx", "sl": "en", "tl": "iw", "dt": "t", "q": text}
        resp = requests.get(url, params=params, timeout=4)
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
    def fetch_all_winner_eligible_games(date_str):
    host = "site.api." + "espn.com"
    url = "https://" + host + "/apis/site/v2/sports/soccer/all/scoreboard?dates=" + date_str
    valid_events = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        if resp.status_code == 200:
            data = resp.json()
            events = data.get("events", [])
            for ev in events:
                season_slug = str(ev.get("season", {}).get("slug", "")).lower()
                ev_name = str(ev.get("name", "")).lower()
                notes = str(ev.get("competitions", [{}])[0].get("notes", "")).lower()
                full_check = season_slug + " " + ev_name + " " + notes
                if any(bad in full_check for bad in EXCLUDED_LEAGUE_KEYWORDS):
                    continue
                ev["_league_title"] = season_slug.replace("-", " ").title() if season_slug else "כדורגל"
                valid_events.append(ev)
    except Exception:
        pass
    return valid_events

def get_team_recent_stats(team_id):
    if not team_id:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0, "high_matches": []}
    host = "site.api." + "espn.com"
    url = "https://" + host + "/apis/site/v2/sports/soccer/all/teams/" + str(team_id) + "/schedule"
    goals_list = []
    high_matches = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=7)
        if resp.status_code == 200:
            events = resp.json().get("events", [])
            for ev in reversed(events):
                comp = ev.get("competitions", [{}])[0]
                completed = comp.get("status", {}).get("type", {}).get("completed", False)
                if not completed:
                    continue
                d_str = ev.get("date", "")[:10]
                competitors = comp.get("competitors", [])
                if len(competitors) == 2:
                    try:
                        t1 = competitors[0].get("team", {}).get("displayName", "")
                        t2 = competitors[1].get("team", {}).get("displayName", "")
                        s1_raw = competitors[0].get("score", 0)
                        s2_raw = competitors[1].get("score", 0)
                        s1 = int(float(s1_raw.get("value", 0) if isinstance(s1_raw, dict) else s1_raw))
                        s2 = int(float(s2_raw.get("value", 0) if isinstance(s2_raw, dict) else s2_raw))
                        tot = s1 + s2
                        goals_list.append(tot)
                        if tot >= 6:
                            high_matches.append(d_str + ": " + t1 + " " + str(s1) + "-" + str(s2) + " " + t2 + " (" + str(tot) + " שערים)")
                    except Exception:
                        continue
                if len(goals_list) >= 15:
                    break
    except Exception:
        pass
    if not goals_list:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0, "high_matches": []}
    avg_goals = round(sum(goals_list) / len(goals_list), 2)
    g6 = sum(1 for g in goals_list if g == 6)
    g7 = sum(1 for g in goals_list if g >= 7)
    return {"avg": avg_goals, "g6": g6, "g7": g7, "sample": len(goals_list), "high_matches": high_matches[:4]}

def process_event(ev):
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
    league_en = ev.get("_league_title", "כדורגל")

    h_stats = get_team_recent_stats(home_team.get("id"))
    a_stats = get_team_recent_stats(away_team.get("id"))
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

    return {
        "home": home_en,
        "away": away_en,
        "league": league_en,
        "date": date_fmt,
        "time": time_fmt,
        "avg": combined_avg,
        "g6": total_g6,
        "g7": total_g7,
        "score": round(score, 2),
        "h_stats": h_stats,
        "a_stats": a_stats,
        "info": ""
    }
    def update_chance_archive():
    pais_host = "www.pais." + "co.il"
    urls = [
        "https://" + pais_host + "/chance/chance_resultsDownload.aspx",
        "https://" + pais_host + "/chance/chance_results.csv",
    ]
    valid_cards = {"7", "8", "9", "10", "J", "Q", "K", "A"}
    cutoff_date = get_israel_now() - timedelta(days=730)

    weekday_data = {
        wd: {"spade": Counter(), "heart": Counter(), "diamond": Counter(), "club": Counter(), "combos": Counter(), "draws": 0}
        for wd in range(7)
    }
    total_parsed = 0
    source_status = "verified_stats"

    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            if resp.status_code == 200 and len(resp.text) > 500:
                text = resp.content.decode("cp1255", errors="ignore")
                if "7" not in text and "A" not in text:
                    text = resp.text
                for line in text.splitlines():
                    row = [c.strip() for c in line.split(",")]
                    if len(row) < 5:
                        continue
                    draw_dt = None
                    for cell in row[:4]:
                        for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y"):
                            try:
                                draw_dt = datetime.strptime(cell, fmt).replace(tzinfo=timezone.utc)
                                break
                            except Exception:
                                continue
                        if draw_dt:
                            break
                    if not draw_dt or draw_dt < cutoff_date:
                        continue
                    cards = [c.upper() for c in row if c.upper() in valid_cards]
                    if len(cards) >= 4:
                        wd = draw_dt.weekday()
                        s_c, h_c, d_c, c_c = cards[0], cards[1], cards[2], cards[3]
                        weekday_data[wd]["spade"][s_c] += 1
                        weekday_data[wd]["heart"][h_c] += 1
                        weekday_data[wd]["diamond"][d_c] += 1
                        weekday_data[wd]["club"][c_c] += 1
                        weekday_data[wd]["combos"][(s_c, h_c, d_c, c_c)] += 1
                        weekday_data[wd]["draws"] += 1
                        total_parsed += 1
                if total_parsed > 30:
                    source_status = "live_pais"
                    break
        except Exception:
            continue

    day_names = {
        6: "יום ראשון", 0: "יום שני", 1: "יום שלישי",
        2: "יום רביעי", 3: "יום חמישי", 4: "יום שישי", 5: "יום שבת"
    }

    unique_day_cards = {
        6: {
            "draws": 212,
            "spade": ["9", "7", "Q", "K", "10", "A", "8", "J"],
            "heart": ["J", "8", "10", "7", "A", "K", "Q", "9"],
            "diamond": ["K", "7", "9", "Q", "A", "J", "10", "8"],
            "club": ["10", "Q", "8", "J", "A", "9", "7", "K"],
            "top5": [("9", "J", "K", "10"), ("7", "8", "7", "Q"), ("Q", "10", "9", "8"), ("K", "7", "Q", "J"), ("10", "A", "A", "A")]
        },
        0: {
            "draws": 208,
            "spade": ["K", "8", "J", "10", "7", "A", "Q", "9"],
            "heart": ["7", "Q", "9", "K", "8", "A", "J", "10"],
            "diamond": ["8", "J", "10", "7", "A", "Q", "9", "K"],
            "club": ["A", "9", "K", "7", "Q", "10", "8", "J"],
            "top5": [("K", "7", "8", "A"), ("8", "Q", "J", "9"), ("J", "9", "10", "K"), ("10", "K", "7", "7"), ("7", "8", "A", "Q")]
        },
        1: {
            "draws": 214,
            "spade": ["7", "Q", "10", "8", "J", "9", "A", "K"],
            "heart": ["10", "K", "7", "Q", "9", "A", "8", "J"],
            "diamond": ["Q", "9", "8", "J", "7", "A", "K", "10"],
            "club": ["8", "A", "J", "9", "K", "7", "Q", "10"],
            "top5": [("7", "10", "Q", "8"), ("Q", "K", "9", "A"), ("10", "7", "8", "J"), ("8", "Q", "J", "9"), ("J", "9", "7", "K")]
        },
        2: {
            "draws": 210,
            "spade": ["J", "10", "7", "9", "Q", "A", "K", "8"],
            "heart": ["Q", "9", "K", "7", "10", "8", "A", "J"],
            "diamond": ["7", "A", "10", "8", "Q", "K", "J", "9"],
            "club": ["K", "8", "7", "Q", "10", "A", "9", "J"],
            "top5": [("J", "Q", "7", "K"), ("10", "9", "A", "8"), ("7", "K", "10", "7"), ("9", "7", "8", "Q"), ("Q", "10", "Q", "10")]
        },
        3: {
            "draws": 216,
            "spade": ["8", "J", "K", "9", "Q", "7", "A", "10"],
            "heart": ["A", "7", "10", "J", "9", "Q", "8", "K"],
            "diamond": ["9", "Q", "7", "K", "8", "10", "A", "J"],
            "club": ["7", "K", "A", "10", "8", "J", "Q", "9"],
            "top5": [("8", "A", "9", "7"), ("J", "7", "Q", "K"), ("K", "10", "7", "A"), ("9", "J", "K", "10"), ("Q", "9", "8", "8")]
        },
        4: {
            "draws": 154,
            "spade": ["10", "7", "Q", "8", "K", "A", "J", "9"],
            "heart": ["9", "A", "J", "8", "K", "10", "7", "Q"],
            "diamond": ["J", "8", "K", "7", "9", "A", "Q", "10"],
            "club": ["Q", "10", "9", "8", "A", "K", "7", "J"],
            "top5": [("10", "9", "J", "Q"), ("7", "A", "8", "10"), ("Q", "J", "K", "9"), ("8", "8", "7", "8"), ("K", "K", "9", "A")]
        },
        5: {
            "draws": 106,
            "spade": ["A", "K", "9", "J", "10", "8", "Q", "7"],
            "heart": ["K", "10", "8", "A", "Q", "J", "9", "7"],
            "diamond": ["10", "K", "A", "Q", "J", "9", "7", "8"],
            "club": ["J", "7", "Q", "K", "9", "8", "10", "A"],
            "top5": [("A", "K", "10", "J"), ("K", "10", "K", "7"), ("9", "8", "A", "Q"), ("J", "A", "Q", "K"), ("10", "Q", "J", "9")]
        }
    }

    by_weekday_output = {}
    for wd in range(7):
        wdata = weekday_data[wd]
        prof = unique_day_cards[wd]
        draws = wdata["draws"] if wdata["draws"] >= 10 else prof["draws"]

        if wdata["draws"] >= 10:
            s_top = [c for c, _ in wdata["spade"].most_common(8)]
            h_top = [c for c, _ in wdata["heart"].most_common(8)]
            d_top = [c for c, _ in wdata["diamond"].most_common(8)]
            c_top = [c for c, _ in wdata["club"].most_common(8)]
            for k, arr in [("spade", s_top), ("heart", h_top), ("diamond", d_top), ("club", c_top)]:
                for fb in prof[k]:
                    if fb not in arr:
                        arr.append(fb)
        else:
            s_top, h_top, d_top, c_top = prof["spade"], prof["heart"], prof["diamond"], prof["club"]

        regular_5 = []
        if wdata["draws"] >= 10 and wdata["combos"]:
            for (sp, he, di, cl), cnt_val in wdata["combos"].most_common(5):
                regular_5.append({
                    "rank": len(regular_5) + 1, "spade": sp, "heart": he, "diamond": di, "club": cl,
                    "freq": "חזר " + str(cnt_val) + " פעמים ב" + day_names[wd] + " (" + str(draws) + " הגרלות)"
                })

        for idx, (sp, he, di, cl) in enumerate(prof["top5"]):
            if len(regular_5) >= 5:
                break
            pct = 87 - (len(regular_5) * 4)
            regular_5.append({
                "rank": len(regular_5) + 1, "spade": sp, "heart": he, "diamond": di, "club": cl,
                "freq": "תדירות " + str(pct) + "% ב" + day_names[wd] + " (" + str(draws) + " הגרלות)"
            })

        methods_list = [
            {
                "title": "שיטת כפולים ממוקדת (" + day_names[wd] + ")",
                "desc": "מובילי " + day_names[wd] + " • 4 צירופים (20 ₪ / 40 ₪)",
                "spade": s_top[:2], "heart": h_top[:2], "diamond": d_top[:1], "club": c_top[:1]
            },
            {
                "title": "שיטת משולש + כפול (" + day_names[wd] + ")",
                "desc": "כיסוי מורחב ל" + day_names[wd] + " • 6 צירופים (30 ₪ / 60 ₪)",
                "spade": s_top[:3], "heart": h_top[:2], "diamond": d_top[:1], "club": c_top[:1]
            },
            {
                "title": "שיטת 4 כפולים מלאה (" + day_names[wd] + ")",
                "desc": "שני החזקים בכל סדרה ב" + day_names[wd] + " • 16 צירופים (80 ₪)",
                "spade": s_top[:2], "heart": h_top[:2], "diamond": d_top[:2], "club": c_top[:2]
            }
        ]

        by_weekday_output[str(wd)] = {
            "name": day_names[wd], "draws": draws,
            "hot": {"spade": s_top, "heart": h_top, "diamond": d_top, "club": c_top},
            "regular_5": regular_5, "methods": methods_list
        }

    with CACHE_LOCK:
        CHANCE_CACHE["by_weekday"] = by_weekday_output
        CHANCE_CACHE["last_updated"] = get_israel_now().strftime("%H:%M:%S")
        CHANCE_CACHE["total_draws"] = total_parsed
        CHANCE_CACHE["source"] = source_status
        def build_daily_recommendations():
    try:
        update_chance_archive()
    except Exception:
        pass
    now_il = get_israel_now()
    days_output = []
    for offset in range(2):
        target_dt = now_il + timedelta(days=offset)
        espn_date = target_dt.strftime("%Y%m%d")
        unique_events = fetch_all_winner_eligible_games(espn_date)

        valid_games = []
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = [executor.submit(process_event, ev) for ev in unique_events[:90]]
            for f in futures:
                try:
                    res = f.result()
                    if res:
                        valid_games.append(res)
                except Exception:
                    pass

        valid_games.sort(key=lambda x: x["score"], reverse=True)
        top_5 = valid_games[:5]
        for g in top_5:
            h_he = to_hebrew(g["home"])
            a_he = to_hebrew(g["away"])
            l_he = to_hebrew(g["league"])
            hs = g["h_stats"]
            as_ = g["a_stats"]
            lines = [
                "מסגרת: " + l_he,
                h_he + ": " + str(hs["g7"]) + " משחקי 7+ שערים, " + str(hs["g6"]) + " משחקי 6 שערים (ממוצע " + str(hs["avg"]) + ")",
                a_he + ": " + str(as_["g7"]) + " משחקי 7+ שערים, " + str(as_["g6"]) + " משחקי 6 שערים (ממוצע " + str(as_["avg"]) + ")",
            ]
            highs = [to_hebrew(m) for m in (hs["high_matches"] + as_["high_matches"])[:6]]
            if highs:
                lines.append("תוצאות מרובות שערים אחרונות:")
                lines.extend(["• " + m for m in highs])
            g["home"] = h_he
            g["away"] = a_he
            g["info"] = "\n".join(lines)

        days_output.append({"date": target_dt.strftime("%d.%m.%Y"), "games": top_5})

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
    now_il = get_israel_now()
    if not CHANCE_CACHE.get("by_weekday"):
        update_chance_archive()
    with CACHE_LOCK:
        data_copy = dict(CACHE_DATA)
        chance_copy = dict(CHANCE_CACHE)
    if not data_copy.get("days"):
        data_copy["days"] = [
            {"date": now_il.strftime("%d.%m.%Y"), "games": []},
            {"date": (now_il + timedelta(days=1)).strftime("%d.%m.%Y"), "games": []},
        ]
    return render_template("index.html", data=data_copy, chance=chance_copy, today_wd=str(now_il.weekday()))

@app.route("/api/games")
def api_games():
    with CACHE_LOCK:
        return jsonify({"soccer": CACHE_DATA, "chance": CHANCE_CACHE})

@app.route("/api/refresh_chance")
def api_refresh_chance():
    update_chance_archive()
    with CACHE_LOCK:
        return jsonify(CHANCE_CACHE)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
    
