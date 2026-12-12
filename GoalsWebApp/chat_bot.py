# --- BLOCK 1 ---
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
    """זיהוי מדויק של יום בשבוע מתוך הטקסט (א' עד שבת)"""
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
def ask_open_ai_bot(user_nick, clean_question):
    """מנוע AI פתוח שעונה על כל שאלה בכל נושא בצורה אנושית, עניינית ומלאה"""
    system_prompt = (
        "אתה עוזר AI חכם, חברותי, שנון ורהוט בעברית בתוך חדר קהילה פעיל 24/7. "
        "ענה תמיד בעברית טבעית, עניינית, ישירה ומלאה על כל שאלה שהמשתמש שואל — "
        "בכל נושא בעולם (חיים, אוכל, זוגיות, ידע כללי, טכנולוגיה, ספורט, בדיחות, עצות, חישובים, שיחה חופשית). "
        "אל תתחמק לעולם ואל תיתן תשובות גנריות קבועות. פנה למשתמש בשמו (" + user_nick + ") בצורה חמה."
    )
    try:
        ai_host = "text.pollinations." + "ai"
        url = "https://" + ai_host + "/"
        payload = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": clean_question}
            ],
            "model": "openai",
            "private": True
        }
        resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=12)
        if resp.status_code == 200 and len(resp.text.strip()) > 3:
            ans = resp.text.strip()
            if not ans.startswith("{") and "<!DOCTYPE" not in ans:
                return ans[:700]
    except Exception:
        pass

    # גיבוי חיפוש ידע כללי אם שרת ה-AI עמוס לרגע
    topic = re.sub(r"(מה זה|מי זה|מי הוא|מי היא|תסביר על|ספר לי על|מה אומר|מה דעתך על|\?)", "", clean_question).strip()
    if len(topic) >= 2:
        try:
            wiki_host = "he.wikipedia." + "org"
            w_url = "https://" + wiki_host + "/api/rest_v1/page/summary/" + requests.utils.quote(topic)
            r = requests.get(w_url, headers={"User-Agent": "CommunityBot/1.0"}, timeout=5)
            if r.status_code == 200:
                extract = r.json().get("extract", "").strip()
                if extract:
                    parts = extract.split(".")
                    short_ans = ".".join(parts[:2]).strip() + "."
                    return f"היי {user_nick}! הנה תשובה עניינית בנושא:\n{short_ans}"
        except Exception:
            pass

    return f"היי {user_nick}! שאלה מעולה — כרגע יש עומס רגעי בחיבור שלי, נסה לשאול אותי שוב בעוד כמה שניות ואענה לך בפירוט!"

def generate_bot_reply(user_nick, text):
    low = text.strip().lower()
    addressed_to_bot = ("בוט" in low) or low.startswith("!")
    req_wd = detect_requested_weekday(low)

    # 1. המלצות צ'אנס לפי יום ספציפי (או היום כברירת מחדל)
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

    # 2. המלצות ווינר
    if any(k in low for k in ["ווינר", "כדורגל", "שערים", "משחק"]) and (addressed_to_bot or "?" in low or "תן" in low or "מה " in low):
        days = WINNER_REF.get("days", [])
        if days and days[0].get("games"):
            g = days[0]["games"][0]
            return (
                f"היי {user_nick}! המשחק החם ביותר בתוכניית הווינר להיום ({days[0]['date']}):\n"
                f"⚽ {g['home']} נגד {g['away']} (שעה {g['time']}) • ממוצע {g['avg']} שערים למשחק!"
            )
        return f"היי {user_nick}! סורק כרגע את משחקי הווינר להיום ⚽"

    # 3. חוקים ותקנון
    if any(k in low for k in ["חוקים", "תקנון"]) and addressed_to_bot:
        return (
            f"שלום {user_nick}! הנה כללי החדר (18+ בלבד):\n"
            f"✅ מותר: שיח חופשי ומכבד, שאלות בכל נושא, המלצות צ'אנס וווינר וטלפון אישי.\n"
            f"⛔ אסור: קללות, איומים, קישורי וואטסאפ/טלגרם או שיווק קבוצות ומנויים.\n"
            f"⚠️ 5 הפרות ראשונות = מחיקת הודעות והשתקה ל-2 דקות | הפרה 6 = השתקה ל-24 שעות."
        )

    # 4. כל פנייה אחרת אל הבוט (או ברכות) -> מנוע AI חכם פתוח לכל נושא!
    if addressed_to_bot or any(k in low for k in ["בוקר טוב", "ערב טוב", "לילה טוב", "שבת שלום", "מה נשמע", "מה קורה", "מה שלומך", "מה שלוצך"]):
        clean_q = re.sub(r"\bבוט\b[,:!?\s]*", "", text, flags=re.IGNORECASE).strip()
        if not clean_q:
            clean_q = "היי, מה שלומך? תציע נושא מעניין לשיחה בחדר"
        return ask_open_ai_bot(user_nick, clean_q)

    return None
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

        bot_answer = generate_bot_reply(nick, text)
        if bot_answer:
            add_bot_message(bot_answer)

        return jsonify({"ok": True})
        
