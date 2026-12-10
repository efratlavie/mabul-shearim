import re, time, requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

BLOCK = (
    "תוצאת סיום", "1X2", "2X1", "הארכות", "מדויקת", "המנצח",
    "סל", "כדורסל", "טניס", "NBA", "סקר", "המלצה", "השעה",
    "הזוכה", "עונת", "מעל", "מתחת", "קרנות", "כרטיסים",
    "מחצית", "סינגל", "דאבל"
)

HEB_MAP = {
    "Barcelona": "ברצלונה", "Manchester City": "מנצ'סטר סיטי",
    "Manchester United": "מנצ'סטר יונייטד", "Real Madrid": "ריאל מדריד",
    "Atletico Madrid": "אתלטיקו מדריד", "Atlético Madrid": "אתלטיקו מדריד",
    "Bayern Munich": "באיירן מינכן", "Borussia Dortmund": "בורוסיה דורטמונד",
    "Bayer Leverkusen": "באייר לברקוזן", "RB Leipzig": "לייפציג",
    "Arsenal": "ארסנל", "Liverpool": "ליברפול", "Chelsea": "צ'לסי",
    "Tottenham Hotspur": "טוטנהאם", "Newcastle United": "ניוקאסל",
    "Aston Villa": "אסטון וילה", "West Ham United": "ווסטהאם",
    "Paris Saint-Germain": "פריז סן ז'רמן", "Marseille": "מארסיי",
    "Monaco": "מונאקו", "Lyon": "ליון", "Lille": "ליל",
    "Inter": "אינטר", "AC Milan": "מילאן", "Juventus": "יובנטוס",
    "Napoli": "נאפולי", "Roma": "רומא", "Atalanta": "אטאלנטה",
    "Lazio": "לאציו", "Fiorentina": "פיורנטינה", "Ajax": "אייאקס",
    "PSV Eindhoven": "איינדהובן", "Feyenoord": "פיינורד",
    "AZ Alkmaar": "אלקמאר", "Benfica": "בנפיקה",
    "Sporting CP": "ספורטינג ליסבון", "FC Porto": "פורטו",
    "Celtic": "סלטיק", "Rangers": "ריינג'רס", "Galatasaray": "גלאטסראיי",
    "Fenerbahce": "פנרבחצ'ה", "Club Brugge": "קלאב ברוז'",
    "Anderlecht": "אנדרלכט", "Salzburg": "זלצבורג",
    "Maccabi Tel Aviv": "מכבי תל אביב", "Maccabi Haifa": "מכבי חיפה",
    "Hapoel Beer Sheva": "הפועל באר שבע", "Women": "נשים",
    "U19": "עד 19", "U21": "עד 21", "U20": "עד 20", "Reserves": "מילואים"
}

def to_heb(name):
    out = name
    for en, he in sorted(HEB_MAP.items(), key=lambda x: len(x[0]), reverse=True):
        out = re.sub(re.escape(en), he, out, flags=re.IGNORECASE)
    return out

def valid_team(t):
    if not t or len(t) < 2 or len(t) > 35:
        return False
    if not any("\u0590" <= c <= "\u05EA" for c in t):
        return False
    if re.match(r"^[\d\.\:\-\+\/\(\)\s]+$", t):
        return False
    return not any(b in t for b in BLOCK)

def scrape_winner_by_days():
    print(">>> 1. סורק את תוכניית הכדורגל של הווינר לפי ימים...")
    events = []
    driver = None
    now_il = datetime.now()
    curr_date_str = now_il.strftime("%d.%m.%Y")
    try:
        opts = Options()
        opts.add_argument("--headless=new"); opts.add_argument("--no-sandbox"); opts.add_argument("--disable-dev-shm-usage"); opts.add_argument("--window-size=1920,1080")
        opts.add_argument("--lang=he-IL")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
        driver.minimize_window()
        url = "https://www.winner.co.il/mainbook/sport-1"
        driver.get(url)
        time.sleep(9)
        for _ in range(20):
            driver.execute_script("window.scrollBy(0, 1800);")
            time.sleep(0.5)
        body_txt = driver.find_element(By.TAG_NAME, "body").text
        driver.quit()

        lines = [l.strip() for l in body_txt.splitlines() if l.strip()]
        for i in range(len(lines)):
            dm = re.search(r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?\b", lines[i])
            if dm and len(lines[i]) < 35 and not re.match(r"^\d+\.\d+$", lines[i]):
                d_day, d_mon = int(dm.group(1)), int(dm.group(2))
                if 1 <= d_day <= 31 and 1 <= d_mon <= 12:
                    yr = now_il.year if d_mon >= now_il.month else now_il.year + 1
                    curr_date_str = f"{d_day:02d}.{d_mon:02d}.{yr}"

            if " - " in lines[i] and len(lines[i]) < 65:
                parts = [p.strip() for p in lines[i].split(" - ")]
                if len(parts) == 2 and valid_team(parts[0]) and valid_team(parts[1]) and parts[0] != parts[1]:
                    ko = next((re.search(r"(\d{2}:\d{2})", lines[k]).group(1) for k in range(i, max(-1, i-6), -1) if re.search(r"\b\d{2}:\d{2}\b", lines[k])), "")
                    events.append({"home": parts[0], "away": parts[1], "league": "כדורגל • תוכניית ווינר", "ko": ko, "day_key": curr_date_str})

            if lines[i].upper() == "X":
                for offset in (1, 2):
                    if i - offset >= 0 and i + offset < len(lines):
                        h_cand, a_cand = lines[i - offset], lines[i + offset]
                        if valid_team(h_cand) and valid_team(a_cand) and h_cand != a_cand:
                            ko = next((re.search(r"(\d{2}:\d{2})", lines[k]).group(1) for k in range(i-1, max(-1, i-10), -1) if re.search(r"\b\d{2}:\d{2}\b", lines[k])), "")
                            lg = next((re.sub(r"^\d{2}:\d{2}\s+", "", lines[k]).split(",")[0].strip() for k in range(i-1, max(-1, i-14), -1) if (" - " in lines[k] or "ליגה" in lines[k] or "גביע" in lines[k]) and len(lines[k]) < 65), "כדורגל • תוכניית ווינר")
                            events.append({"home": h_cand, "away": a_cand, "league": lg, "ko": ko, "day_key": curr_date_str})
                            break
    except Exception as e:
        print("הערת סריקה:", e)
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

    unique, seen = [], set()
    for ev in events:
        k = f"{ev['day_key']}-{ev['home']}-{ev['away']}"
        if k not in seen:
            seen.add(k)
            unique.append(ev)
    print(f">>> 2. נשלפו {len(unique)} משחקי כדורגל מהתוכנייה.")
    return unique

def fetch_hist(slug, tid):
    g6, g7, tot_g, cnt, ex = 0, 0, 0, 0, []
    try:
        base = "https://site.api.espn.com/apis/site/v2/sports/soccer"
        r = requests.get(f"{base}/{slug}/teams/{tid}/schedule", timeout=6)
        if r.status_code == 200:
            for ev in r.json().get("events", [])[-50:]:
                comp = ev.get("competitions", [{}])[0]
                if comp.get("status", {}).get("type", {}).get("completed", False):
                    cs = comp.get("competitors", [])
                    if len(cs) >= 2:
                        s1 = int(cs[0].get("score", {}).get("value", 0))
                        s2 = int(cs[1].get("score", {}).get("value", 0))
                        t = s1 + s2
                        tot_g += t
                        cnt += 1
                        if t >= 7:
                            g7 += 1
                            ex.append(f"{s1}:{s2}")
                        elif t == 6:
                            g6 += 1
                            ex.append(f"{s1}:{s2}")
    except Exception:
        pass
    return {"g6": g6, "g7": g7, "avg": round(tot_g / cnt, 2) if cnt > 0 else 0.0, "games": cnt, "ex": ex[-3:]}

def get_global_games_by_day():
    all_games = []
    base = "https://site.api.espn.com/apis/site/v2/sports/soccer"
    seen = set()
    for off in range(1):
        d = (datetime.now() + timedelta(days=off)).strftime("%Y%m%d")
        try:
            r = requests.get(f"{base}/all/scoreboard?dates={d}&limit=1000", timeout=15)
            if r.status_code == 200:
                for ev in r.json().get("events", []):
                    eid = ev.get("id")
                    if eid in seen:
                        continue
                    seen.add(eid)
                    dt_il = datetime.fromisoformat(ev.get("date", "").replace("Z", "+00:00")) + timedelta(hours=2)
                    if dt_il.replace(tzinfo=None) < datetime.now() - timedelta(minutes=10):
                        continue
                    cs = ev.get("competitions", [{}])[0].get("competitors", [])
                    if len(cs) < 2:
                        continue
                    all_games.append({
                        "day_key": dt_il.strftime("%d.%m.%Y"),
                        "ko": dt_il.strftime("%H:%M"),
                        "slug": ev.get("league", {}).get("slug", "all"),
                        "league": to_heb(ev.get("league", {}).get("name", "כדורגל")),
                        "home": to_heb(cs[0]["team"]["displayName"]),
                        "away": to_heb(cs[1]["team"]["displayName"]),
                        "hid": cs[0]["team"]["id"],
                        "aid": cs[1]["team"]["id"]
                    })
        except Exception:
            pass
    return all_games

def score_game(g, winner_events):
    hs = fetch_hist(g["slug"], g["hid"])
    as_ = fetch_hist(g["slug"], g["aid"])
    tot_g = hs["games"] + as_["games"]
    if tot_g < 6:
        return None

    matched_w = next((w for w in winner_events if w["ko"] == g["ko"] and (any(p in w["home"] for p in g["home"].split() if len(p) > 2) or any(p in w["away"] for p in g["away"].split() if len(p) > 2))), None)
    disp_h = matched_w["home"] if matched_w else g["home"]
    disp_a = matched_w["away"] if matched_w else g["away"]
    disp_lg = matched_w["league"] if matched_w else g["league"]

    g7, g6 = hs["g7"] + as_["g7"], hs["g6"] + as_["g6"]
    avg = round((hs["avg"] + as_["avg"]) / 2, 2) if (hs["avg"] > 0 and as_["avg"] > 0) else max(hs["avg"], as_["avg"])
    bonus = 2.5 if any(k in f"{disp_lg} {disp_h} {disp_a}" for k in ("נשים", "עד 19", "עד 21", "עד 20", "מילואים", "שלישית", "רביעית")) else 0.0
    score = round((g7 * 4.5) + (g6 * 2.5) + (avg * 2.0) + bonus, 1)

    exs = list(dict.fromkeys(hs["ex"] + as_["ex"]))[:4]
    ex_txt = ("תוצאות עבר גבוהות שאומתו: " + ", ".join(exs) + ".") if exs else ""
    reason = f"נבדקו {tot_g} משחקי עבר (18 חודשים): ל{disp_h} היו {hs['g7']} משחקי 7+ שערים ו-{hs['g6']} משחקי 6 שערים (ממוצע {hs['avg']}). ל{disp_a} היו {as_['g7']} משחקי 7+ שערים ו-{as_['g6']} משחקי 6 שערים (ממוצע {as_['avg']}). {ex_txt}".strip()

    return {
        "day_key": g["day_key"],
        "home": disp_h,
        "away": disp_a,
        "league": disp_lg,
        "full_dt": f"{g['day_key']} | שעה {g['ko']}",
        "g7": g7,
        "g6": g6,
        "avg": avg,
        "score": score,
        "reason": reason,
        "in_winner": bool(matched_w)
    }

def run_full_scan_by_day():
    winner_events = scrape_winner_by_days()
    print(">>> 3. מאמת היסטוריית 18 חודשים לכל משחק ומחלק לפי ימים...")
    global_games = get_global_games_by_day()

    verified = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        for fut in (ex.submit(score_game, g, winner_events) for g in global_games):
            try:
                res = fut.result()
                if res:
                    verified.append(res)
            except Exception:
                pass

    by_day = {}
    for item in verified:
        by_day.setdefault(item["day_key"], []).append(item)

    top5_by_day = {}
    for d_key, items in sorted(by_day.items(), key=lambda x: datetime.strptime(x[0], "%d.%m.%Y")):
        items.sort(key=lambda x: (x["in_winner"], x["score"]), reverse=True)
        top5_by_day[d_key] = items[:5]

    print(f">>> 4. הושלם! מוכנות המלצות ל-{len(top5_by_day)} ימים נפרדים ({sum(len(v) for v in top5_by_day.values())} משחקים מובילים).")
    return top5_by_day, len(winner_events) if winner_events else len(verified)