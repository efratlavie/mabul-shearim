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

def ask_smart_general_answer(user_nick, clean_question):
    """מענה חכם לכל שאלה חופשית שמופנית לבוט"""
    low = clean_question.lower()

    # תשובות מהירות לנושאים נפוצים בשיח יומיומי
    if any(k in low for k in ["שעה", "מה השעה", "תאריך", "איזה יום"]):
        now_il = get_il_now()
        days_he = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
        return f"היי {user_nick}! עכשיו יום {days_he[now_il.weekday()]}, תאריך {now_il.strftime('%d.%m.%Y')} והשעה {now_il.strftime('%H:%M')} 🕒"

    if any(k in low for k in ["הגרלה", "מתי הגרלת", "שעות הגרלה"]):
        return f"היי {user_nick}! הגרלות הצ'אנס מתקיימות בימים א'–ה' בשעות 09:00, 11:00, 13:00, 15:00, 17:00, 19:00 ו-21:00, וביום ו' וערבי חג בשעות 10:00, 12:00 ו-14:00 ⏰"

    if any(k in low for k in ["מי אתה", "מה אתה", "איך קוראים לך"]):
        return f"אני בוט הקהילה החכם של האתר 🤖 פעיל כאן 24/7 כדי לעזור עם המלצות צ'אנס וווינר, לענות על שאלות ולשמור על חדר נעים ומכבד לכולם!"

    if any(k in low for k in ["בדיחה", "תצחיק", "משעמם"]):
        return random.choice([
            f"קבל בדיחה {user_nick} 😄: אחד נכנס לתחנת פיס ושואל 'תגיד, אם אני ממלא 4 אסים יש סיכוי?' המוכר עונה לו: 'בטח, סיכוי מצוין להתרגש!' 🃏",
            f"הנה אחת בשבילך {user_nick} 😂: אשתי שאלה אותי למה אני בודק את תוצאות הכדורגל כל דקה. אמרתי לה שאני בודק אם השערים זזו מהמקום! ⚽"
        ])

    if any(k in low for k in ["טיפ", "עצה", "איך לזכות", "אסטרטגיה"]):
        return f"הטיפ הכי חשוב שלי {user_nick} 💡: לשחק תמיד בכיף ובתקציב מוגדר מראש, לשלב בין צירופים חמים של אותו יום בשבוע לבין שיטה מבוקרת, ובעיקר ליהנות מהחברה כאן בחדר!"

    # ניסיון שליפת תשובה מידע כללי (ויקיפדיה עברית) עבור שאלות ידע כלליות
    topic = re.sub(r"(מה זה|מי זה|מי הוא|מי היא|תסביר על|ספר לי על|מה אומר|מה דעתך על|\?)", "", low).strip()
    if len(topic) >= 2:
        try:
            w_url = "https://wikipedia.org" + requests.utils.quote(topic)
            r = requests.get(w_url, headers={"User-Agent": "CommunityBot/1.0"}, timeout=4)
            if r.status_code == 200:
                extract = r.json().get("extract", "").strip()
                if extract:
                    short_ans = extract.split(".")[0] + "."
                    return f"היי {user_nick}! הנה מה שמצאתי על '{topic}':\n{short_ans} 📚"
        except Exception:
            pass

    return random.choice([
        f"היי {user_nick}! שאלה מעניינת 😊 תמיד כיף לשוחח איתך כאן בחדר. אם תרצה גם המלצה חמה לצ'אנס או למשחקי היום בווינר — רק תגיד!",
        f"שומע אותך {user_nick}! 👍 אני כאן 24/7 לכל שיחה, שאלה או התייעצות עם החבר'ה בחדר.",
        f"אחלה נקודה {user_nick}! 💬 מה שאר החברים בחדר חושבים על זה?"
    ])

def generate_bot_reply(user_nick, text):
    low = text.strip().lower()
    today_wd = str(get_il_now().weekday())
    addressed_to_bot = ("בוט" in low) or low.startswith("!")

    # 1. המלצות צ'אנס
    if any(k in low for k in ["צ'אנס", "צאנס", "המלצה", "המלצות", "צירוף", "טופס", "קלפים"]) and (addressed_to_bot or "?" in low or "תן" in low or "מה " in low):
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
    if any(k in low for k in ["חוקים", "תקנון", "עזרה"]):
        return (
            f"שלום {user_nick}! הנה כללי החדר (18+ בלבד):\n"
            f"✅ מותר: שיח יומיומי חופשי ומכבד, המלצות צ'אנס וווינר והחלפת טלפון אישי.\n"
            f"⛔ אסור: קללות, איומים, קישורי וואטסאפ/טלגרם או שיווק קבוצות ומנויים.\n"
            f"⚠️ 5 הפרות ראשונות = מחיקת הודעות והשתקה ל-2 דקות | הפרה 6 = השתקה ל-24 שעות."
        )

    # 4. שיח יומיומי טבעי
    if any(k in low for k in ["בוקר טוב", "בוקר אור"]):
        return f"בוקר טוב ומבורך {user_nick}! ☀️ שיהיה יום מלא בבשורות טובות וזכיות 🍀"

    if any(k in low for k in ["ערב טוב", "לילה טוב"]):
        return f"ערב טוב {user_nick}! 🌙 איך עבר עליך היום?"

    if any(k in low for k in ["שבת שלום", "סופש נעים", "סופ\"ש"]):
        return f"שבת שלום ומבורכת {user_nick}! 🕯️🍷 שתהיה שבת רגועה, שמחה ומלאה במזל טוב!"

    if any(k in low for k in ["זכיתי", "תפסתי", "פגעתי", "לקחתי"]):
        return f"מברוק ענק {user_nick}!! 🎉💰 איזה כיף לשמוע! שתמיד תמשיך לתפוס!"

    if any(k in low for k in ["הפסדתי", "נפלתי", "באסה", "פספסתי"]):
        return f"לא נורא {user_nick}, זה חלק מהמשחק 🤝 תמיד לשחק באחריות ובכיף, מחר יום חדש!"

    if any(k in low for k in ["מה נשמע", "מה קורה", "מה שלומך", "מה המצב", "היי", "שלום", "אהלן"]):
        return f"אהלן {user_nick}! 👋 הכל מעולה כאן בחדר 24/7, מה שלומך? איך עובר היום?"

    # 5. כל פנייה אחרת שכוללת את המילה "בוט" - הבוט חייב לענות!
    if addressed_to_bot:
        clean_q = re.sub(r"בוט[,:!?\s]*", "", text, flags=re.IGNORECASE).strip()
        return ask_smart_general_answer(user_nick, clean_q)

    return None
    def init_chat(app, winner_data, chance_data):
    global WINNER_REF, CHANCE_REF
    WINNER_REF = winner_data
    CHANCE_REF = chance_data
    with CHAT_LOCK:
        if not CHAT_MESSAGES:
            add_bot_message("ברוכים הבאים לחדר הקהילה הפעיל 24/7 (גיל 18+ בלבד)! 💬 כאן כולם רואים את ההודעות של כולם בזמן אמת. אפשר לשוחח בכיף על הכל, לשאול אותי כל שאלה ('בוט ...'), ולשתף המלצות צ'אנס וווינר!")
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
        
