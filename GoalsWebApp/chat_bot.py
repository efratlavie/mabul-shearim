## === BLOCK 1: CHAT SETUP & MODERATION ===
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
import requests
from flask import Blueprint, jsonify, request

chat_bp = Blueprint("chat_bp", __name__)

CHAT_LOCK = threading.Lock()
CHAT_MESSAGES = []
IP_VIOLATIONS = {}
ACTIVE_USERS = {}

CHANCE_REF = {}
WINNER_REF = {}

PROFANITY_AND_THREATS = [
    "זונה", "בן זונה", "בת זונה", "שרמוטה",
    "מניאק", "כוס אמק", "כוסאמק", "לך תזדיין",
    "מזדיין", "זבל", "מטומטם", "אידיוט", "מפגר",
    "אהרוג אותך", "ארצח אותך", "אשבור לך",
    "תמות", "אפוצץ אותך", "אאיים", "נאצי",
    "היטלר", "סרטן בראש",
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
    r"מנוי\s*צ['׳]?אנס",
    r"מנוי\s*vip",
    r"קבוצת\s*vip",
    r"המלצות\s*בתשלום",
    r"רווח\s*מובטח",
    r"ערוץ\s*טלגרם",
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
        "nick": "בוט הקהילה (24/7)",
        "color": "#ffd166",
        "font": "modern",
        "text": text,
        "time": now_str,
        "is_bot": True,
    })
    if len(CHAT_MESSAGES) > 120:
        del CHAT_MESSAGES[:-120]

def detect_requested_weekday(low_text):
    day_patterns = [
        ("6", [r"\bא['׳]?\s*יום", r"ראשון"]),
        ("0", [r"\bב['׳]?\s*יום", r"שני"]),
        ("1", [r"\bג['׳]?\s*יום", r"שלישי"]),
        ("2", [r"\bד['׳]?\s*יום", r"רביעי"]),
        ("3", [r"\bה['׳]?\s*יום", r"חמישי"]),
        ("4", [r"\bו['׳]?\s*יום", r"שישי"]),
        ("5", [r"שבת"]),
    ]
    if "מחר" in low_text:
        return str((get_il_now() + timedelta(days=1)).weekday())
    for wd_id, pats in day_patterns:
        for p in pats:
            if re.search(p, low_text):
                return wd_id
    return None
## === END BLOCK 1 ===
## === BLOCK 2: GEMINI AI & FREE DATA ONLY ===
def build_system_prompt(user_nick, req_wd):
    now_il = get_il_now()
    days_he = [
        "שני", "שלישי", "רביעי",
        "חמישי", "שישי", "שבת", "ראשון",
    ]
    today_wd = str(now_il.weekday())
    target_wd = req_wd if req_wd is not None else today_wd

    by_wd = (CHANCE_REF or {}).get("by_weekday", {})
    day_chance = by_wd.get(target_wd) or by_wd.get(today_wd) or {}
    free_chance = json.dumps(
        day_chance, ensure_ascii=False, default=str
    )[:3000]
    free_winner = json.dumps(
        (WINNER_REF or {}).get("days", [])[:4],
        ensure_ascii=False,
        default=str,
    )[:3000]

    return (
        f"אתה בוט הקהילה החכם של האתר (24/7). "
        f"ענה למשתמש {user_nick} בעברית ברורה, טבעית וידידותית "
        f"על כל הודעה וכל נושא שבעולם.\n"
        f"היום יום {days_he[now_il.weekday()]}, "
        f"{now_il.strftime('%d.%m.%Y')} שעה {now_il.strftime('%H:%M')}.\n"
        "כללים מחייבים:\n"
        "1. כששואלים על צ'אנס, רב-צ'אנס, שיטות או ווינר "
        "(להיום, למחר או ליום מסוים), התבסס אך ורק על הנתונים "
        "החינמיים הפתוחים באתר שמופיעים כאן למטה.\n"
        "2. אסור בהחלט לחשוף, לנחש או להמציא שיטות מתוך "
        "קטגוריית מועדון ה-VIP הסגורה או למסור קוד גישה ל-VIP. "
        "אם שואלים על שיטות VIP או קוד גישה, הסבר בנימוס שהן "
        "פתוחות רק בלשונית מועדון VIP לבעלי קוד גישה.\n"
        "3. אם מידע ליום מסוים חסר בנתונים החינמיים, אמור זאת "
        "בכנות ואל תמציא משחקים או קלפים.\n\n"
        f"צ'אנס ושיטות חינמיות ליום המבוקש:\n{free_chance}\n\n"
        f"משחקי ווינר חינמיים פתוחים באתר:\n{free_winner}"
    )

def ask_gemini(user_nick, clean_question, req_wd):
    api_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()
    if not api_key:
        return f"היי {user_nick}, חסר מפתח GEMINI_API_KEY בשרת."

    sys_prompt = build_system_prompt(user_nick, req_wd)
    payload = {
        "system_instruction": {
            "parts": [{"text": sys_prompt}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": clean_question}],
            }
        ],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 700,
        },
    }

    custom_model = os.environ.get("GEMINI_MODEL", "").strip()
    models = [m for m in [
        custom_model,
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-flash-latest",
    ] if m]

    g_host = "generativelanguage." + "googleapis.com"
    last_err = ""
    for model_name in models:
        url = (
            "https://"
            + g_host
            + f"/v1beta/models/{model_name}:generateContent"
        )
        try:
            r = requests.post(
                url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                timeout=20,
            )
            if r.status_code == 200:
                data = r.json()
                cands = data.get("candidates") or []
                parts = (
                    cands[0].get("content", {}).get("parts") or []
                    if cands else []
                )
                ans = "".join(p.get("text", "") for p in parts).strip()
                if ans:
                    return ans[:900]
            last_err = f"HTTP {r.status_code}"
        except Exception as exc:
            last_err = str(exc)

    return f"היי {user_nick}, הייתה תקלה זמנית בחיבור ל-Gemini ({last_err})."

def build_bot_reply(user_nick, text):
    clean_q = re.sub(r"^בוט[\s,:!?]*", "", text.strip()).strip()
    req_wd = detect_requested_weekday(text.strip().lower())
    return ask_gemini(user_nick, clean_q or text.strip(), req_wd)

def async_bot_worker(user_nick, text):
    try:
        reply = build_bot_reply(user_nick, text)
        if reply:
            with CHAT_LOCK:
                add_bot_message(reply)
    except Exception:
        pass
## === END BLOCK 2 ===
## === BLOCK 3: ORIGINAL CHAT ROUTES ===
def init_chat(app, winner_data, chance_data):
    global WINNER_REF, CHANCE_REF
    WINNER_REF = winner_data
    CHANCE_REF = chance_data
    with CHAT_LOCK:
        if not CHAT_MESSAGES:
            add_bot_message(
                "ברוכים הבאים לחדר הקהילה 24/7 (+18). "
                "אפשר לשוחח על כל נושא שבעולם, לשאול כל שאלה "
                "ולקבל מידע על ההמלצות החינמיות הפתוחות באתר."
            )
    if "chat_bp" not in app.blueprints:
        app.register_blueprint(chat_bp)

@chat_bp.route("/api/chat/state", methods=["GET"])
def api_chat_state():
    ip = get_client_ip()
    now_ts = time.time()
    nick_q = request.args.get("nick", "").strip()[:20]
    with CHAT_LOCK:
        if nick_q:
            ACTIVE_USERS[ip] = {"nick": nick_q, "last_seen": now_ts}
        online_cnt = sum(
            1 for u in ACTIVE_USERS.values()
            if now_ts - u["last_seen"] < 90
        )
        rec = IP_VIOLATIONS.get(ip, {"strikes": 0, "muted_until": 0})
        mute_rem = max(0, int(rec["muted_until"] - now_ts))
        public_msgs = [
            {k: v for k, v in m.items() if k != "ip"}
            for m in CHAT_MESSAGES[-80:]
        ]
        return jsonify({
            "messages": public_msgs,
            "online": max(1, online_cnt),
            "mute_seconds": mute_rem,
            "strikes": rec.get("strikes", 0),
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
        rec = IP_VIOLATIONS.get(
            ip, {"strikes": 0, "muted_until": 0, "nick": nick}
        )
        if rec["muted_until"] > now_ts:
            rem = int(rec["muted_until"] - now_ts)
            return jsonify({
                "ok": False,
                "muted": True,
                "mute_seconds": rem,
                "strikes": rec["strikes"],
            })

        violation = check_message_violation(text)
        if violation:
            rec["strikes"] = rec.get("strikes", 0) + 1
            rec["nick"] = nick
            CHAT_MESSAGES[:] = [
                m for m in CHAT_MESSAGES if m.get("ip") != ip
            ]
            if rec["strikes"] <= 5:
                rec["muted_until"] = now_ts + 120
                IP_VIOLATIONS[ip] = rec
                add_bot_message(
                    f"{nick}: ההודעה נמחקה עקב ({violation}). "
                    "הושתקת ל-2 דקות! (בהפרה ה-6 תיחסם ל-24 שעות)"
                )
                return jsonify({
                    "ok": False,
                    "muted": True,
                    "mute_seconds": 120,
                    "strikes": rec["strikes"],
                })
            rec["muted_until"] = now_ts + 86400
            IP_VIOLATIONS[ip] = rec
            add_bot_message(
                f"המשתמש {nick} הגיע ל-6 הפרות תקנון ({violation}). "
                "כל הודעותיו נמחקו והוא הושתק ל-24 שעות"
            )
            return jsonify({
                "ok": False,
                "muted": True,
                "mute_seconds": 86400,
                "strikes": rec["strikes"],
            })

        now_str = get_il_now().strftime("%H:%M")
        CHAT_MESSAGES.append({
            "id": int(now_ts * 1000) + len(CHAT_MESSAGES),
            "ip": ip,
            "nick": nick,
            "color": color,
            "font": font,
            "text": text,
            "time": now_str,
            "is_bot": False,
        })
        if len(CHAT_MESSAGES) > 120:
            del CHAT_MESSAGES[:-120]

    threading.Thread(
        target=async_bot_worker, args=(nick, text), daemon=True
    ).start()
    return jsonify({"ok": True})
## === END BLOCK 3 ===
