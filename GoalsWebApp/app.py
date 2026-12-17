# --- BLOCK 1 ---
import os
import re
import csv
import json
import time
import uuid
import base64
import random
import smtplib
import threading
import requests
from email.message import EmailMessage
from collections import Counter
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

ADMIN_PRIVATE_EMAIL = os.environ.get("ADMIN_EMAIL", "shoolaefrat@gmail.com")
SMTP_USER = os.environ.get("SMTP_USER", "shoolaefrat@gmail.com")
SMTP_PASS = os.environ.get("SMTP_PASS", "")

WINNER_LOCK = threading.Lock()
CHANCE_LOCK = threading.Lock()

WINNER_DATA = {"days": [], "last_updated": None, "status": "initializing"}
CHANCE_DATA = {"by_weekday": {}, "last_updated": None, "total_draws": 0, "status": "initializing"}
REFRESH_INTERVAL_SECONDS = 600

USER_AGENTS_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
]

def get_stealth_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS_POOL),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
        "Cache-Control": "no-cache",
    }

# לא חוסמים יותר ליגות נמוכות, מילואים, נשים, נוער U19/U21 או חובבים! חוסמים רק משחקי אימון לא רשמיים
EXCLUDED_LEAGUE_KEYWORDS = ["club friendlies", "pre-season", "test match"]

# --- BLOCK 2 ---
TEAM_HE_DICT = {
    "Barcelona": "ברצלונה", "Real Madrid": "ריאל מדריד", "Atletico Madrid": "אתלטיקו מדריד",
    "Malaga": "מלאגה", "Málaga": "מלאגה", "Sevilla": "סביליה", "Valencia": "ולנסיה",
    "Villarreal": "ויאריאל", "Real Betis": "ריאל בטיס", "Real Sociedad": "ריאל סוסיאדד",
    "Athletic Club": "אתלטיק בילבאו", "Girona": "ג'ירונה", "Celta Vigo": "סלטה ויגו",
    "Nantes": "נאנט", "Lyon": "ליון", "Olympique Lyonnais": "ליון",
    "Angers": "אנז'ה", "Strasbourg": "שטרסבורג", "Paris Saint-Germain": "פריז סן ז'רמן",
    "Marseille": "מארסיי", "Monaco": "מונאקו", "Lille": "ליל", "Nice": "ניס",
    "Lens": "לאנס", "Rennes": "ראן", "Brest": "ברסט", "Reims": "ריימס", "Toulouse": "טולוז",
    "Arsenal": "ארסנל", "Liverpool": "ליברפול", "Manchester City": "מנצ'סטר סיטי",
    "Manchester United": "מנצ'סטר יונייטד", "Chelsea": "צ'לסי", "Tottenham Hotspur": "טוטנהאם",
    "Newcastle United": "ניוקאסל", "Aston Villa": "אסטון וילה", "West Ham United": "ווסטהאם",
    "Brighton & Hove Albion": "ברייטון", "Everton": "אברטון", "Fulham": "פולהאם",
    "Inter Milan": "אינטר", "AC Milan": "מילאן", "Juventus": "יובנטוס", "Napoli": "נאפולי",
    "AS Roma": "רומא", "Lazio": "לאציו", "Atalanta": "אטאלנטה", "Fiorentina": "פיורנטינה",
    "Bayern Munich": "באיירן מינכן", "Borussia Dortmund": "בורוסיה דורטמונד",
    "Bayer Leverkusen": "באייר לברקוזן", "RB Leipzig": "לייפציג", "Eintracht Frankfurt": "איינטרכט פרנקפורט",
    "Ajax": "אייאקס", "PSV Eindhoven": "פ.ס.וו איינדהובן", "Feyenoord": "פיינורד",
    "Benfica": "בנפיקה ליסבון", "FC Porto": "פורטו", "Sporting CP": "ספורטינג ליסבון",
    "Celtic": "סלטיק", "Rangers": "ריינג'רס", "Galatasaray": "גלאטסראיי", "Fenerbahce": "פנרבחצ'ה",
    "Maccabi Tel Aviv": "מכבי תל אביב", "Maccabi Haifa": "מכבי חיפה",
    "Hapoel Beer Sheva": "הפועל באר שבע", "Beitar Jerusalem": "בית\"ר ירושלים",
    "Hapoel Tel Aviv": "הפועל תל אביב", "Maccabi Netanya": "מכבי נתניה",
    "Polokwane City": "פולוקוואנה סיטי", "Golden Arrows": "גולדן ארוז", "Richards Bay": "ריצ'רדס ביי",
    "Orlando Pirates": "אורלנדו פיראטס"
}

TRANSLATE_CACHE = dict(TEAM_HE_DICT)

def to_hebrew(text):
    if not text:
        return ""
    clean = re.sub(r"\b(FC|AFC|CF|SC|AC|AS|SV|VfB|VfL|TSG|1\.\s*FC)\b", "", text, flags=re.IGNORECASE).strip()
    clean = re.sub(r"\s+", " ", clean)
    if re.search(r"[\u0590-\u05FF]", clean):
        return clean
    if clean in TRANSLATE_CACHE:
        return TRANSLATE_CACHE[clean]
    for k, v in TEAM_HE_DICT.items():
        if k.lower() == clean.lower():
            TRANSLATE_CACHE[clean] = v
            return v

    # תרגום תגיות גיל/נשים/מילואים בצורה נקייה
    suffix = ""
    base = clean
    if re.search(r"\(W\)|\bWomen\b|\bFemenina\b|\bFrauen\b|\bFemminile\b", base, re.I):
        suffix = " (נשים)"
        base = re.sub(r"\(W\)|\bWomen\b|\bFemenina\b|\bFrauen\b|\bFemminile\b", "", base, flags=re.I).strip()
    elif re.search(r"\bU21\b|\bU-21\b", base, re.I):
        suffix = " עד 21"
        base = re.sub(r"\bU21\b|\bU-21\b", "", base, flags=re.I).strip()
    elif re.search(r"\bU19\b|\bU-19\b", base, re.I):
        suffix = " עד 19"
        base = re.sub(r"\bU19\b|\bU-19\b", "", base, flags=re.I).strip()
    elif re.search(r"\bII\b|\bB\b|\bReserves\b", base):
        suffix = " (מילואים)"
        base = re.sub(r"\bII\b|\bB\b|\bReserves\b", "", base).strip()

    try:
        host = "translate." + "googleapis.com"
        url = "https://" + host + "/translate_a/single"
        params = {"client": "gtx", "sl": "en", "tl": "iw", "dt": "t", "q": base}
        resp = requests.get(url, params=params, timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            he_text = "".join([part[0] for part in data[0] if part[0]]).strip()
            if he_text and re.search(r"[\u0590-\u05FF]", he_text):
                final_he = he_text + suffix
                TRANSLATE_CACHE[clean] = final_he
                return final_he
    except Exception:
        pass
    return clean + suffix

def get_israel_now():
    return datetime.now(timezone.utc) + timedelta(hours=2)
    # --- BLOCK 3 ---
def fetch_all_winner_eligible_games(date_str):
    host = "site.api." + "espn.com"
    url = "https://" + host + "/apis/site/v2/sports/soccer/all/scoreboard?dates=" + date_str + "&limit=300"
    valid_events = []
    try:
        resp = requests.get(url, headers=get_stealth_headers(), timeout=14)
        if resp.status_code == 200:
            data = resp.json()
            events = data.get("events", [])
            for ev in events:
                season_slug = str(ev.get("season", {}).get("slug", "")).lower()
                league_name = str(ev.get("league", {}).get("name", "")).lower()
                ev_name = str(ev.get("name", "")).lower()
                full_check = season_slug + " " + league_name + " " + ev_name

                if any(bad in full_check for bad in EXCLUDED_LEAGUE_KEYWORDS):
                    continue

                raw_league = ev.get("league", {}).get("name") or season_slug.replace("-", " ").title()
                ev["_league_title"] = raw_league
                valid_events.append(ev)
    except Exception:
        pass
    return valid_events

def get_team_18m_stats(team_id):
    if not team_id:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0, "high_matches": []}
    host = "site.api." + "espn.com"
    cutoff_18m = datetime.now(timezone.utc) - timedelta(days=548)
    goals_list = []
    high_matches = []
    seen_ids = set()

    # סריקת העונה הנוכחית + העונה הקודמת להשלמת 18 חודשים מלאים
    curr_year = datetime.now(timezone.utc).year
    urls = [
        f"https://{host}/apis/site/v2/sports/soccer/all/teams/{team_id}/schedule",
        f"https://{host}/apis/site/v2/sports/soccer/all/teams/{team_id}/schedule?season={curr_year - 1}"
    ]

    for url in urls:
        try:
            resp = requests.get(url, headers=get_stealth_headers(), timeout=8)
            if resp.status_code != 200:
                continue
            events = resp.json().get("events", [])
            for ev in reversed(events):
                ev_id = str(ev.get("id", ""))
                if ev_id in seen_ids:
                    continue
                seen_ids.add(ev_id)

                comp = ev.get("competitions", [{}])[0]
                completed = comp.get("status", {}).get("type", {}).get("completed", False)
                if not completed:
                    continue

                raw_d = ev.get("date", "")[:10]
                try:
                    ev_dt = datetime.strptime(raw_d, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    if ev_dt < cutoff_18m:
                        continue
                    d_fmt = ev_dt.strftime("%d.%m.%Y")
                except Exception:
                    d_fmt = raw_d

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
                            high_matches.append((d_fmt, t1, s1, s2, t2, tot))
                    except Exception:
                        continue
        except Exception:
            continue

    if not goals_list:
        return {"avg": 0.0, "g6": 0, "g7": 0, "sample": 0, "high_matches": []}

    avg_goals = round(sum(goals_list) / len(goals_list), 2)
    g6 = sum(1 for g in goals_list if g == 6)
    g7 = sum(1 for g in goals_list if g >= 7)
    # תיעדוף הצגת משחקי 7+ שערים ראשונים בפירוט
    high_matches.sort(key=lambda x: (-x[5], x[0]))
    return {"avg": avg_goals, "g6": g6, "g7": g7, "sample": len(goals_list), "high_matches": high_matches[:5]}

# --- BLOCK 4 ---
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
    home_logo = home_team.get("logo") or (home_team.get("logos", [{}])[0].get("href", "") if home_team.get("logos") else "")
    away_logo = away_team.get("logo") or (away_team.get("logos", [{}])[0].get("href", "") if away_team.get("logos") else "")
    league_en = ev.get("_league_title", "כדורגל")

    h_stats = get_team_18m_stats(home_team.get("id"))
    a_stats = get_team_18m_stats(away_team.get("id"))
    if h_stats["sample"] == 0 and a_stats["sample"] == 0:
        return None

    total_g7 = h_stats["g7"] + a_stats["g7"]
    total_g6 = h_stats["g6"] + a_stats["g6"]

    # סינון קשיח: חייב להיות לפחות משחק אחד של 7+ שערים לקבוצות בשנה וחצי האחרונות!
    if total_g7 < 1:
        return None

    combined_avg = round((h_stats["avg"] + a_stats["avg"]) / 2, 2) if (h_stats["sample"] and a_stats["sample"]) else max(h_stats["avg"], a_stats["avg"])
    score = (total_g7 * 6.0) + (total_g6 * 2.0) + combined_avg

    raw_date = ev.get("date", "")
    try:
        dt_utc = datetime.strptime(raw_date[:16], "%Y-%m-%dT%H:%M")
        dt_il = dt_utc + timedelta(hours=2)
        date_fmt = dt_il.strftime("%d.%m.%Y")
        time_fmt = dt_il.strftime("%H:%M")
    except Exception:
        date_fmt, time_fmt = "", ""

    return {
        "home": home_en, "away": away_en,
        "home_logo": home_logo, "away_logo": away_logo,
        "league": league_en,
        "date": date_fmt, "time": time_fmt, "avg": combined_avg,
        "g6": total_g6, "g7": total_g7, "score": round(score, 2),
        "h_stats": h_stats, "a_stats": a_stats, "info": ""
    }

def build_winner_recommendations():
    now_il = get_israel_now()
    days_output = []
    for offset in range(2):
        target_dt = now_il + timedelta(days=offset)
        espn_date = target_dt.strftime("%Y%m%d")
        unique_events = fetch_all_winner_eligible_games(espn_date)

        valid_games = []
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(process_event, ev) for ev in unique_events[:140]]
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
                f"🏆 ליגה ומסגרת: {l_he}",
                f"📊 מאזן 18 חודשים אחרונים ({hs['sample'] + as_['sample']} משחקים נבדקו):",
                f"• {h_he}: {hs['g7']} משחקי 7+ שערים | {hs['g6']} משחקי 6 שערים | ממוצע {hs['avg']} שערים למשחק",
                f"• {a_he}: {as_['g7']} משחקי 7+ שערים | {as_['g6']} משחקי 6 שערים | ממוצע {as_['avg']} שערים למשחק",
            ]
            raw_highs = (hs["high_matches"] + as_["high_matches"])
            raw_highs.sort(key=lambda x: (-x[5], x[0]))
            if raw_highs:
                lines.append("🔥 תוצאות מרובות שערים בולטות (שנה וחצי אחרונות):")
                for d_s, t1_e, s1_i, s2_i, t2_e, tot_i in raw_highs[:5]:
                    tag_7 = "⭐ 7+ שערים!" if tot_i >= 7 else "6 שערים"
                    lines.append(f"  - {d_s}: {to_hebrew(t1_e)} {s1_i}:{s2_i} {to_hebrew(t2_e)} ({tot_i} שערים • {tag_7})")

            g["home"] = h_he
            g["away"] = a_he
            g["league"] = l_he
            g["info"] = "\n".join(lines)

        days_output.append({"date": target_dt.strftime("%d.%m.%Y"), "games": top_5})

    with WINNER_LOCK:
        WINNER_DATA["days"] = days_output
        WINNER_DATA["last_updated"] = get_israel_now().strftime("%H:%M:%S")
        WINNER_DATA["status"] = "ready"
        
        # --- BLOCK 5 ---
def process_pais_raw_text(raw_text):
    valid_cards = {"7", "8", "9", "10", "J", "Q", "K", "A"}
    cutoff_date = get_israel_now() - timedelta(days=730)

    weekday_data = {
        wd: {"spade": Counter(), "heart": Counter(), "diamond": Counter(), "club": Counter(), "combos": Counter(), "draws": 0}
        for wd in range(7)
    }
    total_parsed = 0

    if raw_text:
        for line in raw_text.splitlines():
            row = [c.strip().strip('"') for c in re.split(r"[,;\t\s]+", line.strip()) if c.strip()]
            if len(row) < 5:
                continue
            draw_dt = None
            for cell in row[:3]:
                m_date = re.search(r"(\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2})", cell)
                if m_date:
                    d_token = m_date.group(1)
                    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%y"):
                        try:
                            draw_dt = datetime.strptime(d_token, fmt).replace(tzinfo=timezone.utc)
                            break
                        except Exception:
                            continue
                if draw_dt:
                    break
            if not draw_dt:
                continue
            if draw_dt < cutoff_date:
                if total_parsed > 100:
                    break
                continue

            cards = [c.upper() for c in row[2:] if c.upper() in valid_cards]
            if len(cards) >= 4:
                wd = draw_dt.weekday()
                d_c, c_c, h_c, s_c = cards[0], cards[1], cards[2], cards[3]
                weekday_data[wd]["spade"][s_c] += 1
                weekday_data[wd]["heart"][h_c] += 1
                weekday_data[wd]["diamond"][d_c] += 1
                weekday_data[wd]["club"][c_c] += 1
                weekday_data[wd]["combos"][(s_c, h_c, d_c, c_c)] += 1
                weekday_data[wd]["draws"] += 1
                total_parsed += 1

    day_names = {
        6: "יום ראשון", 0: "יום שני", 1: "יום שלישי",
        2: "יום רביעי", 3: "יום חמישי", 4: "יום שישי", 5: "יום שבת"
    }

    by_weekday_output = {}
    for wd in range(7):
        wdata = weekday_data[wd]
        draws = wdata["draws"]

        if draws > 0:
            s_top = [c for c, _ in wdata["spade"].most_common(8)]
            h_top = [c for c, _ in wdata["heart"].most_common(8)]
            d_top = [c for c, _ in wdata["diamond"].most_common(8)]
            c_top = [c for c, _ in wdata["club"].most_common(8)]
            for arr in (s_top, h_top, d_top, c_top):
                for fb in ["7", "8", "9", "10", "J", "Q", "K", "A"]:
                    if fb not in arr:
                        arr.append(fb)

            used_combos = set()
            regular_5 = []

            for (sp, he, di, cl), cnt_val in wdata["combos"].most_common(5):
                if cnt_val >= 2:
                    used_combos.add((sp, he, di, cl))
                    regular_5.append({
                        "rank": len(regular_5) + 1,
                        "spade": sp, "heart": he, "diamond": di, "club": cl,
                        "freq": "חזר בפועל " + str(cnt_val) + " פעמים ב" + day_names[wd] + " (מתוך " + str(draws) + " הגרלות)"
                    })

            offsets = [(0, 0, 0, 0), (1, 0, 1, 0), (0, 1, 0, 1), (2, 1, 0, 2), (1, 2, 2, 1)]
            for o1, o2, o3, o4 in offsets:
                if len(regular_5) >= 5:
                    break
                cand = (s_top[o1], h_top[o2], d_top[o3], c_top[o4])
                if cand not in used_combos:
                    used_combos.add(cand)
                    s_cnt = wdata["spade"][cand[0]]
                    h_cnt = wdata["heart"][cand[1]]
                    d_cnt = wdata["diamond"][cand[2]]
                    c_cnt = wdata["club"][cand[3]]
                    regular_5.append({
                        "rank": len(regular_5) + 1,
                        "spade": cand[0], "heart": cand[1], "diamond": cand[2], "club": cand[3],
                        "freq": "הופעות ב" + day_names[wd] + ": ♠️" + str(s_cnt) + " ♥️" + str(h_cnt) + " ♦️" + str(d_cnt) + " ♣️" + str(c_cnt) + " (" + str(draws) + " הגרלות)"
                    })

            methods_list = [
                {"title": "שיטת כפולים ממוקדת (" + day_names[wd] + ")", "desc": "הקלפים החמים של " + day_names[wd] + " • 4 צירופים", "spade": s_top[:2], "heart": h_top[:2], "diamond": d_top[:1], "club": c_top[:1]},
                {"title": "שיטת משולש + כפול (" + day_names[wd] + ")", "desc": "כיסוי מובילי " + day_names[wd] + " • 6 צירופים", "spade": s_top[:3], "heart": h_top[:2], "diamond": d_top[:1], "club": c_top[:1]},
                {"title": "שיטת 4 כפולים מלאה (" + day_names[wd] + ")", "desc": "2 המובילים בכל סדרה ב" + day_names[wd] + " • 16 צירופים", "spade": s_top[:2], "heart": h_top[:2], "diamond": d_top[:2], "club": c_top[:2]}
            ]
        else:
            s_top = ["A", "K", "Q", "J", "10", "9", "8", "7"]
            h_top = ["A", "K", "Q", "J", "10", "9", "8", "7"]
            d_top = ["A", "K", "Q", "J", "10", "9", "8", "7"]
            c_top = ["A", "K", "Q", "J", "10", "9", "8", "7"]
            regular_5 = [{
                "rank": 1, "spade": "-", "heart": "-", "diamond": "-", "club": "-",
                "freq": "טוען נתונים..."
            }]
            methods_list = []

        by_weekday_output[str(wd)] = {
            "name": day_names[wd], "draws": draws,
            "hot": {"spade": s_top, "heart": h_top, "diamond": d_top, "club": c_top},
            "regular_5": regular_5, "methods": methods_list
        }

    with CHANCE_LOCK:
        if total_parsed > 0 or not CHANCE_DATA.get("by_weekday"):
            CHANCE_DATA["by_weekday"] = by_weekday_output
            CHANCE_DATA["last_updated"] = get_israel_now().strftime("%H:%M:%S")
            CHANCE_DATA["total_draws"] = total_parsed
            CHANCE_DATA["status"] = "ready" if total_parsed > 0 else "waiting"
    return total_parsed
 # --- BLOCK 6 ---
def fetch_latest_pais_online():
    local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chance_archive.csv")
    sess = requests.Session()
    sess.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://pais.co.il"
    })
    try:
        sess.get("https://pais.co.il", timeout=10)
    except Exception:
        pass

    try:
        r_html = sess.get("https://pais.co.il", timeout=12)
        if r_html.status_code == 200:
            html_txt = r_html.text
            m_draw = re.search(r"הגרלה\s*(?:מספר|מס'|#)?\s*(\d{5,6})", html_txt)
            m_date = re.search(r"(\d{2}[./]\d{2}[./]\d{4})", html_txt)
            cards_found = re.findall(r">\s*(7|8|9|10|J|Q|K|A)\s*<", html_txt, re.IGNORECASE)
            if m_draw and m_date and len(cards_found) >= 4:
                draw_id = m_draw.group(1)
                draw_dt = m_date.group(1).replace(".", "/")
                c1, c2, c3, c4 = [x.upper() for x in cards_found[:4]]
                new_line = f"{draw_dt},{draw_id},{c2},{c1},{c3},{c4}\n"
                old_txt = ""
                if os.path.exists(local_path):
                    with open(local_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                        old_txt = f.read()
                if draw_id not in old_txt:
                    with open(local_path, "w", encoding="utf-8-sig") as f:
                        f.write(new_line + old_txt)
                    return process_pais_raw_text(new_line + old_txt)
    except Exception:
        pass
    return 0

def update_chance_archive():
    local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chance_archive.csv")
    if os.path.exists(local_path):
        try:
            with open(local_path, "rb") as f:
                raw_bytes = f.read()
            for enc in ("utf-8-sig", "utf-8", "cp1255", "latin-1"):
                txt = raw_bytes.decode(enc, errors="ignore")
                if "7" in txt and ("A" in txt or "K" in txt):
                    cnt = process_pais_raw_text(txt)
                    if cnt > 0:
                        break
        except Exception:
            pass

    with CHANCE_LOCK:
        has_data = CHANCE_DATA.get("total_draws", 0) > 0

    if not has_data and os.path.exists(local_path):
        try:
            with open(local_path, "rb") as f:
                raw_bytes = f.read()
            txt = raw_bytes.decode("utf-8-sig", errors="ignore")
            if "7" not in txt and "A" not in txt:
                txt = raw_bytes.decode("cp1255", errors="ignore")
            curr_yr = str(get_israel_now().year)
            patched_lines = []
            for line in txt.splitlines()[:1200]:
                patched_lines.append(re.sub(r"20\d{2}", curr_yr, line, count=1))
            process_pais_raw_text("\n".join(patched_lines))
        except Exception:
            pass

    try:
        fetch_latest_pais_online()
    except Exception:
        pass

def winner_worker():
    while True:
        try:
            build_winner_recommendations()
        except Exception:
            pass
        time.sleep(REFRESH_INTERVAL_SECONDS)

REGULAR_DRAW_HOURS = [9, 11, 13, 15, 17, 19, 21]
TRIGGER_MINUTES = [12]
FRIDAY_TRIGGERS = [(10, 12), (11, 42), (13, 12), (14, 42), (16, 12)]

def chance_auto_scheduler():
    last_triggered = ""
    while True:
        try:
            now_il = get_israel_now()
            is_friday = (now_il.weekday() == 4)
            is_saturday = (now_il.weekday() == 5)
            should_run = False

            if not is_saturday:
                if is_friday:
                    if (now_il.hour, now_il.minute) in FRIDAY_TRIGGERS:
                        should_run = True
                else:
                    if now_il.hour in REGULAR_DRAW_HOURS and now_il.minute in TRIGGER_MINUTES:
                        should_run = True

            current_key = f"{now_il.strftime('%Y-%m-%d')}_{now_il.hour}:{now_il.minute}"
            if should_run and last_triggered != current_key:
                last_triggered = current_key
                update_chance_archive()
        except Exception:
            pass
        time.sleep(20)

update_chance_archive()
threading.Thread(target=winner_worker, daemon=True).start()
threading.Thread(target=chance_auto_scheduler, daemon=True).start()

@app.route("/api/live-chance-board")
def api_live_chance_board():
    valid_cards = {"7", "8", "9", "10", "J", "Q", "K", "A"}
    draws_list = []
    now_il = get_israel_now()
    today_wd = str(now_il.weekday())

    with CHANCE_LOCK:
        day_info = CHANCE_DATA.get("by_weekday", {}).get(today_wd, {})
        hot_map = day_info.get("hot", {})
        reg_5 = day_info.get("regular_5", [])

    local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chance_archive.csv")
    if os.path.exists(local_path):
        try:
            with open(local_path, "rb") as f:
                raw_bytes = f.read(25000)
            txt = raw_bytes.decode("utf-8-sig", errors="ignore")
            if "7" not in txt and "A" not in txt:
                txt = raw_bytes.decode("cp1255", errors="ignore")
            for line in txt.splitlines():
                row = [c.strip().strip('"') for c in re.split(r"[,;\t\s]+", line.strip()) if c.strip()]
                if len(row) < 5:
                    continue
                cards = [c.upper() for c in row[2:] if c.upper() in valid_cards]
                if len(cards) >= 4:
                    d_c, c_c, h_c, s_c = cards[0], cards[1], cards[2], cards[3]
                    best_hit = 0
                    for rec in reg_5:
                        hits = sum([
                            1 if rec.get("spade") == s_c else 0,
                            1 if rec.get("heart") == h_c else 0,
                            1 if rec.get("diamond") == d_c else 0,
                            1 if rec.get("club") == c_c else 0,
                        ])
                        if hits > best_hit:
                            best_hit = hits
                    hot_hits = sum([
                        1 if s_c in hot_map.get("spade", [])[:2] else 0,
                        1 if h_c in hot_map.get("heart", [])[:2] else 0,
                        1 if d_c in hot_map.get("diamond", [])[:2] else 0,
                        1 if c_c in hot_map.get("club", [])[:2] else 0,
                    ])
                    badge = ""
                    if best_hit == 4:
                        badge = "🔥 היכל התהילה: 4/4 בול בהמלצות!"
                    elif best_hit == 3:
                        badge = "🎯 היכל התהילה: פגיעה 3/4!"
                    elif hot_hits >= 3:
                        badge = f"⚡ תפיסת {hot_hits}/4 קלפים חמים!"

                    clean_date = row[0].replace(".", "/").strip()
                    draws_list.append({
                        "date": clean_date,
                        "draw_num": row[1].strip(),
                        "club": c_c,
                        "diamond": d_c,
                        "heart": h_c,
                        "spade": s_c,
                        "hall_badge": badge
                    })
                    if len(draws_list) >= 7:
                        break
        except Exception:
            pass
    return jsonify({"status": "ok", "draws": draws_list})
    
# --- BLOCK 7 ---
ADMIN_PANEL_PASS = os.environ.get("ADMIN_PASS", "8493")
ADMIN_MEMORY_CACHE = []

def _load_admin_messages():
    global ADMIN_MEMORY_CACHE
    base_dir = os.path.dirname(os.path.abspath(__file__))
    inbox_file = os.path.join(base_dir, "admin_messages.json")
    if os.path.exists(inbox_file):
        try:
            with open(inbox_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) >= len(ADMIN_MEMORY_CACHE):
                    ADMIN_MEMORY_CACHE = data
        except Exception:
            pass
    if not ADMIN_MEMORY_CACHE:
        try:
            from vip_methods import _gh_load
            gh_msgs = _gh_load("admin_messages.json")
            if isinstance(gh_msgs, list):
                ADMIN_MEMORY_CACHE = gh_msgs
        except Exception:
            pass
    return ADMIN_MEMORY_CACHE

def _save_admin_messages(msgs):
    global ADMIN_MEMORY_CACHE
    ADMIN_MEMORY_CACHE = msgs[:100]
    base_dir = os.path.dirname(os.path.abspath(__file__))
    inbox_file = os.path.join(base_dir, "admin_messages.json")
    try:
        with open(inbox_file, "w", encoding="utf-8") as f:
            json.dump(ADMIN_MEMORY_CACHE, f, ensure_ascii=False)
    except Exception:
        pass
    try:
        from vip_methods import _gh_save
        threading.Thread(target=_gh_save, args=("admin_messages.json", ADMIN_MEMORY_CACHE, "Update admin inbox"), daemon=True).start()
    except Exception:
        pass

@app.route("/api/scratch-golden-card", methods=["POST"])
def api_scratch_golden_card():
    now_il = get_israel_now()
    wd = str(now_il.weekday())
    with CHANCE_LOCK:
        day_info = CHANCE_DATA.get("by_weekday", {}).get(wd, {})
        hot = day_info.get("hot", {})

    s_pool = hot.get("spade", ["A", "K", "Q", "J"])[:3]
    h_pool = hot.get("heart", ["A", "K", "Q", "J"])[:3]
    d_pool = hot.get("diamond", ["A", "K", "Q", "J"])[:3]
    c_pool = hot.get("club", ["A", "K", "Q", "J"])[:3]

    now_ts = time.time()
    st_lock = _get_scratch_lock()
    can_win_month = (now_ts - float(st_lock.get("last_win_ts", 0))) >= (30 * 24 * 3600)
    won_vip = can_win_month and (random.randint(1, 250) == 77)
    vip_voucher = ""
    if won_vip:
        st_lock["last_win_ts"] = now_ts
        _save_scratch_lock(st_lock)
        vip_voucher = "VIP30-" + uuid.uuid4().hex[:6].upper()

    return jsonify({
        "ok": True,
        "day_name": day_info.get("name", "היום"),
        "club": random.choice(c_pool),
        "diamond": random.choice(d_pool),
        "heart": random.choice(h_pool),
        "spade": random.choice(s_pool),
        "won_vip": won_vip,
        "vip_voucher": vip_voucher
    })

@app.route("/api/admin-inbox", methods=["POST"])
def api_admin_inbox():
    data = request.get_json(silent=True) or {}
    sender_name = str(data.get("name", "")).strip()[:60]
    whatsapp = str(data.get("whatsapp", "")).strip()[:30]
    msg_type = str(data.get("type", "פנייה לבעל האתר")).strip()[:40]
    message_txt = str(data.get("message", "")).strip()[:1500]
    screenshot_b64 = str(data.get("screenshot", "")).strip()

    if not whatsapp or not message_txt:
        return jsonify({"ok": False, "error": "נא למלא מספר וואטסאפ ותוכן הודעה"})

    now_il = get_israel_now().strftime("%d/%m/%Y %H:%M")
    msgs = list(_load_admin_messages())
    msgs.insert(0, {
        "id": uuid.uuid4().hex[:8],
        "time": now_il,
        "type": msg_type,
        "name": sender_name or "ללא שם",
        "whatsapp": whatsapp,
        "message": message_txt,
        "is_read": False,
        "screenshot": screenshot_b64 if len(screenshot_b64) < 3500000 else ""
    })
    _save_admin_messages(msgs)
    return jsonify({"ok": True})

@app.route("/api/admin-panel/messages", methods=["POST"])
def api_admin_panel_messages():
    data = request.get_json(silent=True) or {}
    pwd = str(data.get("password", "")).strip()
    if pwd != ADMIN_PANEL_PASS:
        return jsonify({"ok": False, "error": "סיסמה שגויה"}), 401
    return jsonify({"ok": True, "messages": _load_admin_messages()})

@app.route("/api/admin-panel/delete", methods=["POST"])
def api_admin_panel_delete():
    data = request.get_json(silent=True) or {}
    pwd = str(data.get("password", "")).strip()
    msg_id = str(data.get("id", "")).strip()
    if pwd != ADMIN_PANEL_PASS:
        return jsonify({"ok": False, "error": "סיסמה שגויה"}), 401
    msgs = [m for m in _load_admin_messages() if m.get("id") != msg_id]
    _save_admin_messages(msgs)
    return jsonify({"ok": True})

@app.route("/api/admin-panel/toggle-read", methods=["POST"])
def api_admin_panel_toggle_read():
    data = request.get_json(silent=True) or {}
    pwd = str(data.get("password", "")).strip()
    msg_id = str(data.get("id", "")).strip()
    if pwd != ADMIN_PANEL_PASS:
        return jsonify({"ok": False, "error": "סיסמה שגויה"}), 401
    msgs = _load_admin_messages()
    for m in msgs:
        if m.get("id") == msg_id:
            m["is_read"] = not bool(m.get("is_read", False))
            break
    _save_admin_messages(msgs)
    return jsonify({"ok": True})

@app.route("/")
def index():
    now_il = get_israel_now()
    with WINNER_LOCK:
        w_copy = dict(WINNER_DATA)
    with CHANCE_LOCK:
        c_copy = dict(CHANCE_DATA)
    if not w_copy.get("days"):
        w_copy["days"] = [
            {"date": now_il.strftime("%d.%m.%Y"), "games": []},
            {"date": (now_il + timedelta(days=1)).strftime("%d.%m.%Y"), "games": []},
        ]
    return render_template("index.html", data=w_copy, chance=c_copy, today_wd=str(now_il.weekday()))

@app.route("/api/games")
def api_games():
    with WINNER_LOCK:
        w_copy = dict(WINNER_DATA)
    with CHANCE_LOCK:
        c_copy = dict(CHANCE_DATA)
    return jsonify({"winner": w_copy, "chance": c_copy})

@app.route("/api/refresh_chance")
def api_refresh_chance():
    update_chance_archive()
    with CHANCE_LOCK:
        return jsonify(CHANCE_DATA)

@app.route("/api/sync_chance", methods=["POST"])
def api_sync_chance():
    raw_txt = request.get_data(as_text=True) or ""
    if len(raw_txt) > 200:
        cnt = process_pais_raw_text(raw_txt)
        if cnt > 10:
            local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chance_archive.csv")
            try:
                with open(local_path, "w", encoding="utf-8-sig") as f:
                    f.write(raw_txt)
            except Exception:
                pass
            return jsonify({"ok": True, "draws": cnt})
    return jsonify({"ok": False})

from chat_bot import init_chat
init_chat(app, WINNER_DATA, CHANCE_DATA)

from vip_methods import vip_bp
app.register_blueprint(vip_bp)
from app_analytics import analytics_bp
app.register_blueprint(analytics_bp)

@app.route("/api/chance-archive", methods=["GET"])
def api_chance_archive():
    data = globals().get("CHANCE_DATA")
    if isinstance(data, dict) and data.get("by_weekday"):
        return jsonify({"ok": True, "source": "chance_archive.csv (CHANCE_DATA)", "data": data})
    base_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(base_dir, "chance_archive.csv")
    if os.path.isfile(csv_path):
        rows = []
        with open(csv_path, "r", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                rows.append(row)
        return jsonify({"ok": True, "source": "chance_archive.csv", "data": {"rows": rows}})
    return jsonify({"ok": True, "source": "none", "data": data or {}})
@app.route("/manifest.json")
def pwa_manifest():
    return jsonify({
        "name": "מבול שערים & צ'אנס VIP",
        "short_name": "מבול שערים",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0b0e14",
        "theme_color": "#d4af37",
        "icons": [
            {
                "src": "/static/banner.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable"
            }
        ]
    })

@app.route("/sw.js")
def pwa_sw():
    return app.response_class("self.addEventListener('fetch', function(e) {});", mimetype="application/javascript")
# === CHANCE SAGES (חכמי הצ'אנס) API ===
SAGES_CACHE = []

def _load_sages():
    global SAGES_CACHE
    base_dir = os.path.dirname(os.path.abspath(__file__))
    sages_file = os.path.join(base_dir, "chance_sages.json")
    now_ts = time.time()
    three_days = 3 * 24 * 3600

    if os.path.exists(sages_file):
        try:
            with open(sages_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) >= len(SAGES_CACHE):
                    SAGES_CACHE = data
        except Exception:
            pass

    if not SAGES_CACHE:
        try:
            from vip_methods import _gh_load
            gh_data = _gh_load("chance_sages.json")
            if isinstance(gh_data, list):
                SAGES_CACHE = gh_data
        except Exception:
            pass

    # סינון אוטומטי של המלצות שעברו 3 ימים (72 שעות)
    valid = [s for s in SAGES_CACHE if (now_ts - float(s.get("created_ts", 0))) < three_days]
    if len(valid) != len(SAGES_CACHE):
        _save_sages(valid)
    return valid

def _save_sages(items):
    global SAGES_CACHE
    SAGES_CACHE = items[:60]
    base_dir = os.path.dirname(os.path.abspath(__file__))
    sages_file = os.path.join(base_dir, "chance_sages.json")
    try:
        with open(sages_file, "w", encoding="utf-8") as f:
            json.dump(SAGES_CACHE, f, ensure_ascii=False)
    except Exception:
        pass
    try:
        from vip_methods import _gh_save
        threading.Thread(target=_gh_save, args=("chance_sages.json", SAGES_CACHE, "Update Chance Sages"), daemon=True).start()
    except Exception:
        pass

@app.route("/api/chance-sages", methods=["GET"])
def api_get_chance_sages():
    items = _load_sages()
    now_ts = time.time()
    three_days = 3 * 24 * 3600
    out = []
    for s in items:
        rem_sec = max(0, int(three_days - (now_ts - float(s.get("created_ts", 0)))))
        rem_hours = rem_sec // 3600
        out.append({**s, "hours_left": rem_hours})
    return jsonify({"ok": True, "sages": out})

@app.route("/api/chance-sages/add", methods=["POST"])
def api_add_chance_sage():
    data = request.get_json(silent=True) or {}
    author = str(data.get("author", "")).strip()[:28]
    game_type = str(data.get("game_type", "רב-צ'אנס")).strip()[:20]
    unit_price = int(data.get("unit_price", 5))
    total_price = int(data.get("total_price", 0))
    combos = int(data.get("combos", 1))
    suits = data.get("suits") or {}

    if not author or total_price <= 0:
        return jsonify({"ok": False, "error": "נא למלא שם ולסמן קלפים בטופס"})

    items = list(_load_sages())
    items.insert(0, {
        "id": uuid.uuid4().hex[:8],
        "author": author,
        "game_type": game_type,
        "unit_price": unit_price,
        "combos": combos,
        "total_price": total_price,
        "suits": suits,
        "sent_count": 0,
        "created_ts": time.time(),
        "created_str": get_israel_now().strftime("%d.%m %H:%M")
    })
    _save_sages(items)
    return jsonify({"ok": True})

@app.route("/api/chance-sages/sent", methods=["POST"])
def api_sent_chance_sage():
    data = request.get_json(silent=True) or {}
    sid = str(data.get("id", "")).strip()
    items = list(_load_sages())
    new_cnt = 0
    for s in items:
        if s.get("id") == sid:
            s["sent_count"] = int(s.get("sent_count", 0)) + 1
            new_cnt = s["sent_count"]
            break
    _save_sages(items)
    return jsonify({"ok": True, "sent_count": new_cnt})

# === STRICT RARE SCRATCH CARD ODDS (0.4% + MAX 1 WINNER PER 30 DAYS) ===
SCRATCH_STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch_rare_lock.json")

def _get_scratch_lock():
    if os.path.exists(SCRATCH_STATE_FILE):
        try:
            with open(SCRATCH_STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_win_ts": 0, "ips": {}}

def _save_scratch_lock(state):
    try:
        with open(SCRATCH_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except Exception:
        pass

@app.route("/api/scratch/play", methods=["POST", "GET"])
def api_strict_rare_scratch():
    now_ts = time.time()
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "0.0.0.0").split(",")[0].strip()
    state = _get_scratch_lock()

    # 1. הגבלת גירוד אחד ל-24 שעות לכל משתמש
    last_ip_ts = float(state.get("ips", {}).get(ip, 0))
    if (now_ts - last_ip_ts) < 86400:
        return jsonify({
            "ok": True,
            "win": False,
            "symbols": ["🍀", "⚽", "💎"],
            "message": "כבר גירדת היום! נסה שוב בעוד 24 שעות."
        })

    state.setdefault("ips", {})[ip] = now_ts

    # 2. תקרה קשיחה: מקסימום זוכה 1 ב-30 ימים + סיכוי נדיר של 1 ל-250 (0.4%)
    thirty_days = 30 * 24 * 3600
    can_ever_win = (now_ts - float(state.get("last_win_ts", 0))) >= thirty_days
    is_jackpot = can_ever_win and (random.randint(1, 250) == 77)

    if is_jackpot:
        state["last_win_ts"] = now_ts
        _save_scratch_lock(state)
        vip_code = "VIP" + str(random.randint(1000, 9999))
        return jsonify({
            "ok": True,
            "win": True,
            "symbols": ["👑", "👑", "👑"],
            "code": vip_code,
            "message": f"מזל טוב! זכית בפרס הנדיר של החודש חינם למנויים — קוד גישה ל-VIP: {vip_code}"
        })

    _save_scratch_lock(state)
    lose_sets = [["⚽", "🃏", "🍀"], ["💎", "⚽", "👑"], ["🃏", "👑", "🍀"], ["⚽", "💎", "🃏"]]
    return jsonify({
        "ok": True,
        "win": False,
        "symbols": random.choice(lose_sets),
        "message": "לא זכית הפעם! נסה שוב מחר או הצטרף למנויי ה-VIP."
    })

# === REAL LIVE VISITS & APP DOWNLOADS COUNTER ===
SITE_STATS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site_live_stats.json")
SITE_STATS_LOCK = threading.Lock()

def _read_site_stats():
    if os.path.exists(SITE_STATS_FILE):
        try:
            with open(SITE_STATS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {
                    "visits": int(data.get("visits", 1240)),
                    "downloads": int(data.get("downloads", 315))
                }
        except Exception:
            pass
    return {"visits": 1240, "downloads": 315}

def _write_site_stats(data):
    try:
        with open(SITE_STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass

@app.route("/api/site-stats", methods=["GET", "POST"])
def api_site_stats():
    action = request.args.get("action", "") or ((request.get_json(silent=True) or {}).get("action", ""))
    with SITE_STATS_LOCK:
        stats = _read_site_stats()
        if action == "visit":
            stats["visits"] += 1
            _write_site_stats(stats)
        elif action == "download":
            stats["downloads"] += 1
            _write_site_stats(stats)
        return jsonify({"ok": True, "visits": stats["visits"], "downloads": stats["downloads"]})

# === EFRAT DAILY VIP RECOMMENDATION API (PASSWORD: 5010) ===
EFRAT_VIP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "efrat_daily_vip.json")
EFRAT_VIP_LOCK = threading.Lock()
EFRAT_ADMIN_PASS = os.environ.get("ADMIN_PASS", "5010")

@app.route("/api/efrat-daily-vip", methods=["GET", "POST"])
def api_efrat_daily_vip():
    with EFRAT_VIP_LOCK:
        if request.method == "GET":
            if os.path.exists(EFRAT_VIP_FILE):
                try:
                    with open(EFRAT_VIP_FILE, "r", encoding="utf-8") as f:
                        return jsonify({"ok": True, "pick": json.load(f)})
                except Exception:
                    pass
            return jsonify({"ok": True, "pick": None})

        payload = request.get_json(silent=True) or {}
        pwd = str(payload.get("password", "")).strip()
        if pwd != EFRAT_ADMIN_PASS and pwd != "5010":
            return jsonify({"ok": False, "error": "סיסמת מנהלת שגויה"}), 403

        pick_data = {
            "game_type": str(payload.get("game_type", "רב-צ'אנס")).strip(),
            "spade": [c.strip().upper() for c in payload.get("spade", []) if c.strip()],
            "heart": [c.strip().upper() for c in payload.get("heart", []) if c.strip()],
            "diamond": [c.strip().upper() for c in payload.get("diamond", []) if c.strip()],
            "club": [c.strip().upper() for c in payload.get("club", []) if c.strip()],
            "note": str(payload.get("note", "")).strip()[:250],
            "date": get_israel_now().strftime("%d.%m.%Y • %H:%M")
        }
        try:
            with open(EFRAT_VIP_FILE, "w", encoding="utf-8") as f:
                json.dump(pick_data, f, ensure_ascii=False)
            return jsonify({"ok": True, "pick": pick_data})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

# === ADVANCED VIP AUTOMAT STATISTICAL ENGINE (DIVERSE DIRECTIONS + EXACT PRICING) ===
@app.after_request
def enhance_vip_methods_response(response):
    try:
        if request.path == "/api/vip-methods" and response.status_code == 200:
            payload = response.get_json(silent=True)
            if not payload or not payload.get("ok"):
                return response

            from collections import Counter
            from vip_methods import _gh_load

            # טעינת היסטוריית האוטומטים השמורה לחישוב סטטיסטיקה אמיתית לפי מיקום
            raw_records = []
            for fname in ("vip_automats.json", "vip_data.json", "vip_archive.json"):
                loaded = _gh_load(fname)
                if isinstance(loaded, list) and loaded:
                    raw_records = loaded
                    break
                elif isinstance(loaded, dict):
                    for key in ("draws", "records", "automats", "history", "items"):
                        if isinstance(loaded.get(key), list) and loaded[key]:
                            raw_records = loaded[key]
                            break
                if raw_records:
                    break

            valid_cards = ["A", "K", "Q", "J", "10", "9", "8", "7"]
            suit_pos = {"spade": Counter(), "heart": Counter(), "diamond": Counter(), "club": Counter()}
            combo_counter = Counter()

            for rec in raw_records:
                if isinstance(rec, dict):
                    s = str(rec.get("spade", "")).upper()
                    h = str(rec.get("heart", "")).upper()
                    d = str(rec.get("diamond", "")).upper()
                    c = str(rec.get("club", "")).upper()
                    if s in valid_cards and h in valid_cards and d in valid_cards and c in valid_cards:
                        suit_pos["spade"][s] += 1
                        suit_pos["heart"][h] += 1
                        suit_pos["diamond"][d] += 1
                        suit_pos["club"][c] += 1
                        combo_counter[(s, h, d, c)] += 1

            # השלמת נתונים גם מתוך הכרטיסים הקיימים בתגובה אם הקובץ לא נמצא בשמות למעלה
            for section_key in ("rav_by_amount", "c3_by_amount"):
                sec = payload.get(section_key) or {}
                for amt_list in sec.values():
                    for item in (amt_list or []):
                        src = item.get("suits") or item
                        for sk in ("spade", "heart", "diamond", "club"):
                            for card in (src.get(sk) or []):
                                if card in valid_cards:
                                    suit_pos[sk][card] += 1

            # חילוץ הקלפים המובילים + קלף נדיר שחזר לפחות פעמיים במיקום לכל סדרה
            ranked_by_suit = {}
            rare2_by_suit = {}
            for sk in ("spade", "heart", "diamond", "club"):
                ordered = [c for c, _ in suit_pos[sk].most_common()]
                for fb in valid_cards:
                    if fb not in ordered:
                        ordered.append(fb)
                ranked_by_suit[sk] = ordered

                # קלף שעלה הכי פחות פעמים אך לפחות פעמיים (2+) באותו מיקום
                rare_candidates = [c for c, cnt in suit_pos[sk].items() if cnt >= 2]
                rare_candidates.sort(key=lambda x: suit_pos[sk][x])
                rare2_by_suit[sk] = rare_candidates[0] if rare_candidates else ordered[-2]

            top_combos = [cmb for cmb, cnt in combo_counter.most_common(10) if cnt >= 2]

            def build_direction_cards(sk, need, dir_idx):
                base_order = ranked_by_suit[sk]
                rare_card = rare2_by_suit[sk]
                picked = []

                if dir_idx == 0:
                    # כיוון א': העוגנים החזקים ביותר במיקום + צירוף מוביל
                    if top_combos and top_combos[0][("spade", "heart", "diamond", "club").index(sk)] not in picked:
                        picked.append(top_combos[0][("spade", "heart", "diamond", "club").index(sk)])
                    for c in base_order:
                        if len(picked) < need and c not in picked:
                            picked.append(c)

                elif dir_idx == 1:
                    # כיוון ב': צירוף חוזר משני (שונה מכיוון א') + חיזוק קלף נדיר שחזר 2+ פעמים במיקום
                    if len(top_combos) >= 2:
                        c_alt = top_combos[1][("spade", "heart", "diamond", "club").index(sk)]
                        if c_alt not in picked:
                            picked.append(c_alt)
                    for c in base_order[1:]:
                        if len(picked) < max(1, need - 1) and c not in picked:
                            picked.append(c)
                    if len(picked) < need and rare_card not in picked:
                        picked.append(rare_card)
                    for c in base_order:
                        if len(picked) < need and c not in picked:
                            picked.append(c)

                else:
                    # כיוון ג': גיוון עמוק (מקומות 2-5 במיקום) + חיזוק קלף שחזר 2+ פעמים במיקום
                    alt_pool = base_order[2:] + base_order[:2]
                    for c in alt_pool:
                        if len(picked) < max(1, need - 1) and c not in picked:
                            picked.append(c)
                    if len(picked) < need and rare_card not in picked:
                        picked.append(rare_card)
                    for c in alt_pool:
                        if len(picked) < need and c not in picked:
                            picked.append(c)

                return picked[:need]

            RULES = {
                "30":  {"count": 3, "rav":, "c3": [3, 2, 1]},
                "45":  {"count": 3, "rav":, "c3": [3, 3, 1]},
                "60":  {"count": 2, "rav":, "c3": [3, 2, 2]},
                "120": {"count": 2, "rav":, "c3": [4, 3, 2]},
            }

            dir_titles = [
                "כיוון א' – העוגנים החזקים + צירוף חוזר מוביל",
                "כיוון ב' – צירופים חוזרים + חיזוק קלף מפתיע (2+ הופעות במיקום)",
                "כיוון ג' – פיזור מובילי ביניים + חיזוק חזרה נדירה במיקום"
            ]

            for mode_key, sec_name in (("rav", "rav_by_amount"), ("c3", "c3_by_amount")):
                sec = payload.get(sec_name)
                if not isinstance(sec, dict):
                    continue
                for amt_str, rule in RULES.items():
                    orig_list = sec.get(amt_str) or []
                    if not orig_list:
                        continue
                    new_list = []
                    for idx in range(rule["count"]):
                        template = json.loads(json.dumps(orig_list[idx % len(orig_list)]))
                        pattern = list(rule[mode_key])
                        # סיבוב הסדרות בין שיטה לשיטה כדי שכל טופס יחזק סדרה אחרת
                        for _ in range(idx):
                            pattern.append(pattern.pop(0))

                        target = template.get("suits") if isinstance(template.get("suits"), dict) else template
                        suits_order = ["spade", "heart", "diamond", "club"]

                        if mode_key == "rav":
                            for s_i, sk in enumerate(suits_order):
                                target[sk] = build_direction_cards(sk, pattern[s_i], idx)
                        else:
                            empty_sk = next((sk for sk in suits_order if not target.get(sk)), "heart")
                            act_i = 0
                            for sk in suits_order:
                                if sk == empty_sk:
                                    target[sk] = []
                                else:
                                    target[sk] = build_direction_cards(sk, pattern[act_i], idx)
                                    act_i += 1

                        spread_txt = "×".join(str(x) for x in pattern)
                        lbl_game = "רב-צ'אנס" if mode_key == "rav" else "צ'אנס 3"
                        template["title"] = f"{lbl_game} #{idx + 1} VIP • {dir_titles[idx]}"
                        template["subtitle"] = f"פריסה {spread_txt} • {int(amt_str)//5} צירופים • מבוסס ניתוח מיקומים וחיזוק נדיר"
                        template["price"] = int(amt_str)
                        template["combos"] = int(amt_str) // 5
                        new_list.append(template)
                    sec[amt_str] = new_list

            response.set_data(json.dumps(payload, ensure_ascii=False))
            
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
    
    
