import os
import re
import time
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

BAD_WORDS = [
    "זונה", "בן זונה", "בת זונה", "מניאק", "שרמוטה", "כוס אמק", "כוסאמק",
    "לך תזדיין", "מזדיין", "חרא", "זבל", "מטומטם", "אידיוט", "מפגר",
    "אהרוג אותך", "ארצח אותך", "אשבור לך", "תמות", "אפוצץ אותך"
]

SPAM_PATTERNS = [
    r"chat\.whatsapp\.com", r"wa\.me/", r"t\.me/", r"telegram\.me/",
    r"קבוצת\s*צ['׳]?אנס", r"קבוצת\s*וואט?סאפ", r"קבוצה\s*בוואט?סאפ",
    r"להצטרפות\s*לקבוצה", r"מנויי\s*צ['׳]?אנס", r"מנוי\s*צ['׳]?אנס",
    r"מנוי\s*vip", r"קבוצת\s*vip", r"המלצות\s*בתשלום", r"ערוץ\s*טלגרם"
]

def now_il():
    return datetime.now(timezone.utc) + timedelta(hours=2)

def client_ip():
    xff = request.headers.get("X-Forwarded-For", "")
    return xff.split(",")[0].strip() if xff else (request.remote_addr or "unknown")

def find_violation(text):
    low = text.lower()
    if any(w in low for w in BAD_WORDS):
        return "קללות או איומים"
    if any(re.search(p, low) for p in SPAM_PATTERNS):
        return "פרסום קבוצות או מנויים"
    return None

def add_bot(text):
    CHAT_MESSAGES.append({
        "id": int(time.time() * 1000) + len(CHAT_MESSAGES),
        "ip": "BOT",
        "nick": "🤖 בוט הקהילה (24/7)",
        "color": "#ffd166",
        "font": "modern",
        "text": text,
        "time": now_il().strftime("%H:%M"),
        "is_bot": True
    })
    if len(CHAT_MESSAGES) > 120:
        del CHAT_MESSAGES[:-120]

def find_weekday(low):
    if "מחר" in low:
        return str((now_il() + timedelta(days=1)).weekday())
    days = [
        ("6", r"ראשון|יום\s*א['׳]?\b"),
        ("0", r"שני|יום\s*ב['׳]?\b"),
        ("1", r"שלישי|יום\s*ג['׳]?\b"),
        ("2", r"רביעי|יום\s*ד['׳]?\b"),
        ("3", r"חמישי|יום\s*ה['׳]?\b"),
        ("4", r"שישי|יום\s*ו['׳]?\b"),
        ("5", r"שבת"),
    ]
    for wd, pat in days:
        if re.search(pat, low):
            return wd
    return None

def ask_gemini(nick, question):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return "חסר המשתנה GEMINI_API_KEY בהגדרות Environment ב-Render."
    prompt = (
        f"ענה בעברית טבעית, ברורה ועניינית למשתמש בשם {nick}. "
        f"בנושאי פוליטיקה שמור על איזון וניטרליות.\nשאלה: {question}"
    )
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    last_err = ""
    for model in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest"]:
        url = f"https://googleapis.com{model}:generateContent"
        try:
            r = requests.post(url, headers={"x-goog-api-key": key}, json=body, timeout=12)
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()[:800]
            last_err = f"{model}: HTTP {r.status_code}"
        except Exception as e:
            last_err = str(e)[:60]
    return f"שגיאה בחיבור ל-Gemini ({last_err})"

def make_reply(nick, text):
    low = text.strip().lower()
    to_bot = ("בוט" in low) or low.startswith("!")
    wd = find_weekday(low)

    if any(k in low for k in ["צ'אנס", "צאנס", "צירוף", "טופס"]) or (to_bot and wd is not None):
        target = wd if wd is not None else str(now_il().weekday())
        d = CHANCE_REF.get("by_weekday", {}).get(target, {})
        regs = d.get("regular_5", [])
        if regs and regs[0].get("spade") != "-":
            r1 = regs[0]
            r2 = regs[1] if len(regs) > 1 else r1
            return (
                f"היי {nick}, נתוני הארכיון עבור {d.get('name', 'היום')}:\n"
                f"1. ♠️{r1['spade']} ♥️{r1['heart']} ♦️{r1['diamond']} ♣️{r1['club']}\n"
                f"2. ♠️{r2['spade']} ♥️{r2['heart']} ♦️{r2['diamond']} ♣️{r2['club']}"
            )
        return f"היי {nick}, ארכיון הצ'אנס עדיין נטען."

    if to_bot or "?" in low:
        clean = re.sub(r"בוט[,:!?\s]*", "", text).strip() or text
        return ask_gemini(nick, clean)
    return None

def bot_worker(nick, text):
    reply = make_reply(nick, text)
    if reply:
        with CHAT_LOCK:
            add_bot(reply)

def init_chat(app, winner_data, chance_data):
    global WINNER_REF, CHANCE_REF
    WINNER_REF = winner_data
    CHANCE_REF = chance_data
    with CHAT_LOCK:
        if not CHAT_MESSAGES:
            add_bot("ברוכים הבאים לחדר הקהילה 24/7 (18+). כתבו 'בוט' לפני כל שאלה.")
    app.register_blueprint(chat_bp)

@chat_bp.route("/api/chat/state", methods=["GET"])
def chat_state():
    ip = client_ip()
    now = time.time()
    nick = request.args.get("nick", "").strip()[:20]
    with CHAT_LOCK:
        if nick:
            ACTIVE_USERS[ip] = {"nick": nick, "last_seen": now}
        online = sum(1 for u in ACTIVE_USERS.values() if now - u["last_seen"] < 90)
        rec = IP_VIOLATIONS.get(ip, {"strikes": 0, "muted_until": 0})
        msgs = [{k: v for k, v in m.items() if k != "ip"} for m in CHAT_MESSAGES[-80:]]
        return jsonify({
            "messages": msgs,
            "online": max(1, online),
            "mute_seconds": max(0, int(rec["muted_until"] - now)),
            "strikes": rec.get("strikes", 0)
        })

@chat_bp.route("/api/chat/send", methods=["POST"])
def chat_send():
    ip = client_ip()
    now = time.time()
    data = request.get_json(silent=True) or {}
    nick = str(data.get("nick", "")).strip()[:20] or "אורח"
    text = str(data.get("text", "")).strip()[:400]
    if not text:
        return jsonify({"ok": False}), 400

    with CHAT_LOCK:
        ACTIVE_USERS[ip] = {"nick": nick, "last_seen": now}
        rec = IP_VIOLATIONS.get(ip, {"strikes": 0, "muted_until": 0})
        if rec["muted_until"] > now:
            return jsonify({"ok": False, "muted": True, "mute_seconds": int(rec["muted_until"] - now)})

        bad = find_violation(text)
        if bad:
            rec["strikes"] += 1
            CHAT_MESSAGES[:] = [m for m in CHAT_MESSAGES if m.get("ip") != ip]
            wait = 120 if rec["strikes"] <= 5 else 86400
            rec["muted_until"] = now + wait
            IP_VIOLATIONS[ip] = rec
            add_bot(f"⚠️ {nick}: ההודעה נמחקה ({bad}). אזהרה {rec['strikes']}/5.")
            return jsonify({"ok": False, "muted": True, "mute_seconds": wait})

        CHAT_MESSAGES.append({
            "id": int(now * 1000) + len(CHAT_MESSAGES),
            "ip": ip,
            "nick": nick,
            "color": str(data.get("color", "#4cc9f0"))[:15],
            "font": str(data.get("font", "modern"))[:15],
            "text": text,
            "time": now_il().strftime("%H:%M"),
            "is_bot": False
        })
        if len(CHAT_MESSAGES) > 120:
            del CHAT_MESSAGES[:-120]

    threading.Thread(target=bot_worker, args=(nick, text), daemon=True).start()
    return jsonify({"ok": True})
