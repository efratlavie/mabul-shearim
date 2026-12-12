# --- BLOCK 1 ---
import os
import re
import time
import random
import threading
import requests
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request

chat_bp = Blueprint("chat_bp", __name__)

CHAT_LOCK = threading.Lock()
CHAT_MESSAGES = []
IP_VIOLATIONS = {}
ACTIVE_USERS = {}

CHANCE_REF = {}
WINNER_REF = {}

PROFANITY_AND_THREATS = [
    "זונה", "בן זונה", "בת זונה", "מניאק", "שרמוטה", "כוס אמק", "כוסאמק",
    "לך תזדיין", "מזדיין", "חרא", "זבל", "מטומטם", "אידיוט", "מפגר",
    "אהרוג אותך", "ארצח אותך", "אשבור לך", "תמות", "אפוצץ אותך", "אאיים",
    "נאצי", "היטלר", "סרטן בראש"
]

SPAM_PATTERNS = [
    r"chat\.whatsapp\.com",
    r"wa\.me/",
    r"t\.me/",
    r"telegram\.me/",
    r"קבוצת\s*צ['׳]?אנס",
    r"קבוצת\s*וואט?סאפ",
    r"קבוצה\s*בוואט?סאפ",
    r"להצטרפות\s*לקבוצה",
    r"מנויי\s*צ['׳]?אנס",
    r"מנוי\s*צ['׳]?אנס",
    r"מנוי\s*vip",
    r"קבוצת\s*vip",
    r"המלצות\s*בתשלום",
    r"רווח\s*מובטח",
    r"ערוץ\s*טלגרם"
]

def get_il_now():
    return datetime.now(timezone.utc) + timedelta(hours=2)

def get_client_ip():
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "unknown_ip"

def check_message_violation(text):
    low = text.lower().strip()
    for bad in PROFANITY_AND_THREATS:
        if bad in low:
            return "שפה פוגענית, קללות או איומים"
    for pat in SPAM_PATTERNS:
        if re.search(pat, low):
            return "פרסום קבוצות וואטסאפ/טלגרם או שיווק מנויים"
    return None

def add_bot_message(text):
    now_str = get_il_now().strftime("%H:%M")
    CHAT_MESSAGES.append({
        "id": int(time.time() * 1000) + len(CHAT_MESSAGES),
        "ip": "BOT_SYSTEM",
        "nick": "🤖 בוט הקהילה (24/7)",
        "color": "#ffd166",
        "font": "modern",
        "text": text,
        "time": now_str,
        "is_bot": True
    })
    if len(CHAT_MESSAGES) > 120:
        del CHAT_MESSAGES[:-120]

def detect_requested_weekday(low_text):
    day_patterns = [
        ("6", [r"ראשון", r"יום\s*א['׳]?\b"]),
        ("0", [r"שני", r"יום\s*ב['׳]?\b"]),
        ("1", [r"שלישי", r"יום\s*ג['׳]?\b"]),
        ("2", [r"רביעי", r"יום\s*ד['׳]?\b"]),
        ("3", [r"חמישי", r"יום\s*ה['׳]?\b"]),
        ("4", [r"שישי", r"יום\s*ו['׳]?\b"]),
        ("5", [r"שבת"])
    ]
    if "מחר" in low_text:
        return str((get_il_now() + timedelta(days=1)).weekday())
    for wd_id, pats in day_patterns:
        for p in pats:
            if re.search(p, low_text):
                return wd_id
    return None
    # --- BLOCK 2 ---
def get_live_weather_israel(query):
    cities = {
        "דרום": ("Beersheba", "בדרום (באר שבע והסביבה)"),
        "באר שבע": ("Beersheba", "בבאר שבע"),
        "אילת": ("Eilat", "באילת"),
        "תל אביב": ("Tel+Aviv", "בתל אביב והמרכז"),
        "מרכז": ("Tel+Aviv", "במרכז"),
        "ירושלים": ("Jerusalem", "בירושלים"),
        "חיפה": ("Haifa", "בחיפה"),
        "צפון": ("Haifa", "בצפון")
    }
    target_city, label = "Tel+Aviv", "בישראל"
    for k, (en_c, he_lbl) in cities.items():
        if k in query:
            target_city, label = en_c, he_lbl
            break
    try:
        r = requests.get("https://wttr.in" + target_city + "?format=j1", headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
        if r.status_code == 200:
            curr = r.json()["current_condition"][0]
            temp = curr["temp_C"]
            feels = curr["FeelsLikeC"]
            hum = curr["humidity"]
            wind = curr["windspeedKmph"]
            return f"מזג האוויר {label} כרגע 🌤️: {temp}°C (מרגיש כמו {feels}°C), לחות {hum}%, רוח {wind} קמ\"ש."
    except Exception:
        pass
    return None

def fetch_ai_response_fast(user_nick, clean_question):
    low = clean_question.lower()

    # 1. מזג אוויר בזמן אמת
    if any(k in low for k in ["מזג אוויר", "מזג האוויר", "מעלות", "חם היום", "קר היום", "גשם", "תחזית"]):
        w_ans = get_live_weather_israel(low)
        if w_ans:
            return f"היי {user_nick}! {w_ans}"

    # 2. שעה ותאריך
    if any(k in low for k in ["מה השעה", "תאריך", "איזה יום היום"]):
        now_il = get_il_now()
        days_he = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
        return f"היי {user_nick}! עכשיו יום {days_he[now_il.weekday()]}, תאריך {now_il.strftime('%d.%m.%Y')} והשעה {now_il.strftime('%H:%M')} 🕒"

    # 3. חישובים מתמטיים
    math_m = re.search(r"(\d+\s*[\+\-\*\/]\s*\d+)", clean_question)
    if math_m:
        try:
            expr = math_m.group(1)
            res = eval(expr, {"__builtins__": None}, {})
            return f"היי {user_nick}! התוצאה של {expr} היא **{res}** 🧮"
        except Exception:
            pass

    # 4. מנוע AI אמיתי (Llama 3.3 70B דרך Groq)
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            r = requests.post(
                "https://groq.com",
                headers={"Authorization": "Bearer " + groq_key, "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [
                        {"role": "system", "content": f"אתה עוזר AI חכם, חד, שנון וישיר בעברית בתוך חדר קהילה. ענה למשתמש {user_nick} תשובה עניינית, ברורה ומלאה בלי להתחמק."},
                        {"role": "user", "content": clean_question}
                    ],
                    "max_tokens": 400
                },
                timeout=8
            )
            if r.status_code == 200:
                ans = r.json()["choices"][0]["message"]["content"].strip()
                if ans:
                    return ans
        except Exception:
            pass

    # 5. חיפוש חכם בוויקיפדיה העברית
    topic = re.sub(r"(מה זה|מי זה|מי הוא|מי היא|תסביר על|ספר לי על|מה אומר|מה דעתך על|למה|איך|תן לי|מה אתה חושב על|\?)", "", clean_question).strip()
    if len(topic) >= 2:
        try:
            wiki_host = "he.wikipedia." + "org"
            s_url = "https://" + wiki_host + "/w/api.php"
            params = {"action": "query", "list": "search", "srsearch": topic, "format": "json", "utf8": 1, "srlimit": 1}
            sr = requests.get(s_url, params=params, headers={"User-Agent": "CommunityBot/1.0"}, timeout=5)
            hits = sr.json().get("query", {}).get("search", [])
            if hits:
                title = hits[0]["title"]
                sum_url = "https://" + wiki_host + "/api/rest_v1/page/summary/" + requests.utils.quote(title)
                r2 = requests.get(sum_url, headers={"User-Agent": "CommunityBot/1.0"}, timeout=5)
                if r2.status_code == 200:
                    extract = r2.json().get("extract", "").strip()
                    if extract:
                        sentences = extract.split(".")
                        return f"היי {user_nick}! הנה תשובה עניינית על **{title}**:\n" + ".".join(sentences[:2]).strip() + "."
        except Exception:
            pass

    # 6. תשובות שיחה טבעיות
    if any(k in low for k in ["מה שלומך", "מה נשמע", "מה קורה", "מה המצב", "בוקר טוב", "ערב טוב", "שבת שלום", "היי", "שלום", "אהלן"]):
        return random.choice([
            f"הכל מצוין {user_nick}! ☀️ איך עובר עליך היום? במה אוכל לעזור?",
            f"אהלן {user_nick}! 👋 כאן 24/7 בשיא האנרגיה. על מה בא לך לדבר או לשאול?"
        ])

    return f"היי {user_nick}! תוכל לחדד לי במילה או שתיים למה בדיוק התכוונת ב-'{clean_question}' כדי שאתן לך תשובה מדויקת ישר לעניין? 🎯"

def build_bot_reply(user_nick, text):
    low = text.strip().lower()
    addressed_to_bot = ("בוט" in low) or low.startswith("!")
    req_wd = detect_requested_weekday(low)

    if any(k in low for k in ["לקלל", "קללה", "קללות", "איומים", "לאיים", "מותר לפרסם", "פרסום", "וואטסאפ", "טלגרם", "מותר כאן", "אסור כאן", "חוקים", "תקנון", "השתקה", "חסימה"]):
        return (
            f"היי {user_nick}! אסור בתכלית האיסור לקלל, לאיים, או לפרסם קבוצות וואטסאפ/טלגרם ומנויים בתשלום 🚫. "
            f"על 5 הפרות ראשונות ההודעה נמחקת מיד ויש השתקה ל-2 דקות, ובהפרה השישית הכתובת נחסמת ל-24 שעות. "
            f"מותר בכיף לשוחח על הכל, לשתף המלצות ולהעביר טלפון אישי!"
        )

    is_chance_q = any(k in low for k in ["צ'אנס", "צאנס", "המלצה", "המלצות", "צירוף", "טופס", "קלפים"])
    if is_chance_q or (addressed_to_bot and req_wd is not None):
        target_wd = req_wd if req_wd is not None else str(get_il_now().weekday())
        d = CHANCE_REF.get("by_weekday", {}).get(target_wd, {})
        regs = d.get("regular_5", [])
        meths = d.get("methods", [])
        if regs and regs[0].get("spade") != "-":
            r1 = regs[0]
            r2 = regs[1] if len(regs) > 1 else r1
            m_txt = ""
            if meths:
                m0 = meths[0]
                m_txt = f"\n🟢 שיטה מומלצת ל{d.get('name', '')}: ♠️({','.join(m0['spade'])}) ♥️({','.join(m0['heart'])}) ♦️({','.join(m0['diamond'])}) ♣️({','.join(m0['club'])})"
            return (
                f"היי {user_nick}! הנה הנתונים האמיתיים מארכיון מפעל הפיס לשנתיים האחרונות עבור **{d.get('name', 'היום')}**:\n"
                f"🔹 צירוף מוביל #1: ♠️{r1['spade']} ♥️{r1['heart']} ♦️{r1['diamond']} ♣️{r1['club']}\n"
                f"🔹 צירוף מוביל #2: ♠️{r2['spade']} ♥️{r2['heart']} ♦️{r2['diamond']} ♣️{r2['club']}"
                + m_txt
            )
        return f"היי {user_nick}! ארכיון הצ'אנס נטען כרגע — נסה שוב בעוד כמה שניות 🃏"

    if any(k in low for k in ["ווינר", "כדורגל", "שערים", "משחק"]) and (addressed_to_bot or "?" in low or "תן" in low or "מה " in low):
        days = WINNER_REF.get("days", [])
        if days and days[0].get("games"):
            g = days[0]["games"][0]
            return (
                f"היי {user_nick}! המשחק החם ביותר בתוכניית הווינר להיום ({days[0]['date']}):\n"
                f"⚽ {g['home']} נגד {g['away']} (שעה {g['time']}) • ממוצע {g['avg']} שערים למשחק!"
            )
        return f"היי {user_nick}! סורק כרגע את משחקי הווינר להיום ⚽"

    if addressed_to_bot or "?" in low or any(k in low for k in ["בוקר טוב", "ערב טוב", "לילה טוב", "שבת שלום", "מה נשמע", "מה קורה", "מה שלומך"]):
        clean_q = re.sub(r"\bבוט\b[,:!?\s]*", "", text, flags=re.IGNORECASE).strip()
        if not clean_q:
            clean_q = "מה נשמע"
        return fetch_ai_response_fast(user_nick, clean_q)

    return None

def async_bot_worker(user_nick, text):
    try:
        reply = build_bot_reply(user_nick, text)
        if reply:
            with CHAT_LOCK:
                add_bot_message(reply)
    except Exception:
        pass
        # --- BLOCK 3 ---
def init_chat(app, winner_data, chance_data):
    global WINNER_REF, CHANCE_REF
    WINNER_REF = winner_data
    CHANCE_REF = chance_data
    with CHAT_LOCK:
        if not CHAT_MESSAGES:
            add_bot_message("ברוכים הבאים לחדר הקהילה הפעיל 24/7 (גיל 18+ בלבד)! 💬 כאן כולם רואים את ההודעות של כולם בזמן אמת. אפשר לשוחח על כל נושא שבעולם, לשאול אותי כל שאלה ('בוט ...'), ולשתף המלצות צ'אנס וווינר!")
    app.register_blueprint(chat_bp)

@chat_bp.route("/api/chat/state", methods=["GET"])
def api_chat_state():
    ip = get_client_ip()
    now_ts = time.time()
    nick_q = request.args.get("nick", "").strip()[:20]
    with CHAT_LOCK:
        if nick_q:
            ACTIVE_USERS[ip] = {"nick": nick_q, "last_seen": now_ts}
        online_cnt = sum(1 for u in ACTIVE_USERS.values() if now_ts - u["last_seen"] < 90)
        rec = IP_VIOLATIONS.get(ip, {"strikes": 0, "muted_until": 0})
        mute_rem = max(0, int(rec["muted_until"] - now_ts))
        public_msgs = [{k: v for k, v in m.items() if k != "ip"} for m in CHAT_MESSAGES[-80:]]
        return jsonify({
            "messages": public_msgs,
            "online": max(1, online_cnt),
            "mute_seconds": mute_rem,
            "strikes": rec.get("strikes", 0)
        })

@chat_bp.route("/api/chat/send", methods=["POST"])
def api_chat_send():
    ip = get_client_ip()
    now_ts = time.time()
    payload = request.get_json(silent=True) or {}
    nick = str(payload.get("nick", "")).strip()[:20] or "אורח"
    text = str(payload.get("text", "")).strip()[:400]
    color = str(payload.get("color", "#4cc9f0")).strip()[:15]
    font = str(payload.get("font", "modern")).strip()[:15]

    if not text:
        return jsonify({"ok": False, "error": "הודעה ריקה"}), 400

    with CHAT_LOCK:
        ACTIVE_USERS[ip] = {"nick": nick, "last_seen": now_ts}
        rec = IP_VIOLATIONS.get(ip, {"strikes": 0, "muted_until": 0, "nick": nick})

        if rec["muted_until"] > now_ts:
            rem = int(rec["muted_until"] - now_ts)
            return jsonify({"ok": False, "muted": True, "mute_seconds": rem, "strikes": rec["strikes"]})

        violation = check_message_violation(text)
        if violation:
            rec["strikes"] = rec.get("strikes", 0) + 1
            rec["nick"] = nick
            CHAT_MESSAGES[:] = [m for m in CHAT_MESSAGES if m.get("ip") != ip]

            if rec["strikes"] <= 5:
                rec["muted_until"] = now_ts + 120
                IP_VIOLATIONS[ip] = rec
                add_bot_message(f"⚠️ אזהרה {rec['strikes']} מתוך 5 למשתמש {nick}: ההודעה נמחקה עקב {violation}. הושתקת ל-2 דקות! (בהפרה ה-6 תיחסם ל-24 שעות).")
                return jsonify({"ok": False, "muted": True, "mute_seconds": 120, "strikes": rec["strikes"]})
            else:
                rec["muted_until"] = now_ts + 86400
                IP_VIOLATIONS[ip] = rec
                add_bot_message(f"🚫 המשתמש {nick} הגיע ל-6 הפרות תקנון ({violation}). כל הודעותיו נמחקו והוא הושתק ל-24 שעות!")
                return jsonify({"ok": False, "muted": True, "mute_seconds": 86400, "strikes": rec["strikes"]})

        now_str = get_il_now().strftime("%H:%M")
        CHAT_MESSAGES.append({
            "id": int(now_ts * 1000) + len(CHAT_MESSAGES),
            "ip": ip,
            "nick": nick,
            "color": color,
            "font": font,
            "text": text,
            "time": now_str,
            "is_bot": False
        })
        if len(CHAT_MESSAGES) > 120:
            del CHAT_MESSAGES[:-120]

    threading.Thread(target=async_bot_worker, args=(nick, text), daemon=True).start()
    return jsonify({"ok": True})
    
