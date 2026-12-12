import re
import time
import threading
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request

chat_bp = Blueprint("chat_bp", __name__)

CHAT_LOCK = threading.Lock()
CHAT_MESSAGES = []
IP_VIOLATIONS = {}  # ip -> {"strikes": int, "muted_until": float, "nick": str}
ACTIVE_USERS = {}   # ip -> {"nick": str, "last_seen": float}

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
            return "פרסום קבוצות וואטסאפ/טלגרם או שיווק מנויים בתשלום"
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

def generate_bot_reply(user_nick, text):
    low = text.strip().lower()
    today_wd = str(get_il_now().weekday())

    if "בוט" not in low and not low.startswith("!"):
        return None

    if any(k in low for k in ["צ'אנס", "צאנס", "המלצה", "המלצות", "צירוף", "טופס", "קלפים"]):
        d = CHANCE_REF.get("by_weekday", {}).get(today_wd, {})
        regs = d.get("regular_5", [])
        if regs and regs[0].get("spade") != "-":
            r1 = regs[0]
            r2 = regs[1] if len(regs) > 1 else r1
            return (
                f"היי {user_nick}! לפי ארכיון מפעל הפיס לשנתיים האחרונות עבור {d.get('name', 'היום')}:\n"
                f"🔹 צירוף מוביל #1: ♠️{r1['spade']} ♥️{r1['heart']} ♦️{r1['diamond']} ♣️{r1['club']}\n"
                f"🔹 צירוף מוביל #2: ♠️{r2['spade']} ♥️{r2['heart']} ♦️{r2['diamond']} ♣️{r2['club']}\n"
                f"לשיטות מלאות (כפולים ומשולשים) לחץ על לשונית הצ'אנס למעלה 🃏"
            )
        return f"היי {user_nick}! ארכיון הצ'אנס נטען כרגע — נסה שוב בעוד כמה שניות 🃏"

    if any(k in low for k in ["ווינר", "כדורגל", "שערים", "משחק"]):
        days = WINNER_REF.get("days", [])
        if days and days[0].get("games"):
            g = days[0]["games"][0]
            return (
                f"היי {user_nick}! המשחק החם ביותר בתוכניית הווינר להיום ({days[0]['date']}):\n"
                f"⚽ {g['home']} נגד {g['away']} (שעה {g['time']}) • ממוצע {g['avg']} שערים למשחק!"
            )
        return f"היי {user_nick}! סורק כרגע את משחקי הווינר להיום ⚽"

    if any(k in low for k in ["חוקים", "תקנון", "עזרה"]):
        return (
            f"שלום {user_nick}! ברוך הבא לחדר הקהילה 24/7:\n"
            f"✅ מותר: המלצות צ'אנס וווינר, שיח מכבד והחלפת טלפון אישי.\n"
            f"⛔ אסור: קללות, איומים, קישורי וואטסאפ/טלגרם או שיווק קבוצות ומנויים.\n"
            f"⚠️ הפרה ראשונה = השתקה ל-2 דקות | הפרה שנייה = מחיקת הודעות והשתקה ל-24 שעות."
        )

    return f"היי {user_nick}! אני הבוט של הקהילה 🤖 אפשר לשאול אותי 'בוט מה מומלץ לצ'אנס היום?' או 'בוט מה חזק בווינר?'"

def init_chat(app, winner_data, chance_data):
    global WINNER_REF, CHANCE_REF
    WINNER_REF = winner_data
    CHANCE_REF = chance_data
    with CHAT_LOCK:
        if not CHAT_MESSAGES:
            add_bot_message("ברוכים הבאים לחדר הקהילה הפעיל 24/7! 💬 מותר לשתף המלצות צ'אנס וווינר וטלפון אישי. קללות, איומים, קישורי וואטסאפ או פרסום קבוצות/מנויים גוררים השתקה אוטומטית!")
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
            if rec["strikes"] == 1:
                rec["muted_until"] = now_ts + 120
                IP_VIOLATIONS[ip] = rec
                add_bot_message(f"⚠️ אזהרה למשתמש {nick}: ההודעה נחסמה עקב {violation}. הושתקת ל-2 דקות. הפרה נוספת תגרור מחיקת הודעות והשתקה ל-24 שעות!")
                return jsonify({"ok": False, "muted": True, "mute_seconds": 120, "strikes": 1})
            else:
                rec["muted_until"] = now_ts + 86400
                IP_VIOLATIONS[ip] = rec
                CHAT_MESSAGES[:] = [m for m in CHAT_MESSAGES if m.get("ip") != ip]
                add_bot_message(f"🚫 המשתמש {nick} הפר שוב את תקנון הצ'אט ({violation}). כל הודעותיו נמחקו והוא הושתק ל-24 שעות!")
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
