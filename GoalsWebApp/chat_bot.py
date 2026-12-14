## === BLOCK 1: CHAT SETUP, 24H STORAGE & MODERATION ===
import base64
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
CHAT_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "chat_history.json",
)
RETENTION_SECONDS = 86400  # 24 שעות בדיוק
IP_VIOLATIONS = {}
ACTIVE_USERS = {}
CACHED_MODELS = []

CHANCE_REF = {}
WINNER_REF = {}
import os, json, base64, threading, zlib, struct, requests
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request, Response

analytics_bp = Blueprint("analytics_bp", __name__)
STATS_FILE = os.path.join(os.path.dirname(__file__), "app_stats.json")
STATS_LOCK = threading.Lock()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_STATS_PATH = "GoalsWebApp/app_stats.json"

def _il_today():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")

def _gh_url():
    return "https://api." + "https://github.com" + GITHUB_REPO + "/contents/" + GITHUB_STATS_PATH

def _default_stats():
    return {"total_visits": 0, "app_opens": 0, "install_clicks": 0, "installed_confirmed": 0, "daily_visits": {}}

def _gh_load_stats():
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    try:
        r = requests.get(_gh_url(), headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}, timeout=6)
        if r.status_code == 200:
            data = json.loads(base64.b64decode(r.json().get("content", "")).decode("utf-8", errors="ignore"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return None

def _gh_push_stats(snapshot):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return
    try:
        url = _gh_url()
        hdrs = {"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
        sha = None
        r_get = requests.get(url, headers=hdrs, timeout=6)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
        body = {"message": "Update persistent app stats", "content": base64.b64encode(json.dumps(snapshot, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")}
        if sha:
            body["sha"] = sha
        requests.put(url, headers=hdrs, json=body, timeout=8)
    except Exception:
        pass

def _init_stats():
    base = _default_stats()
    gh = _gh_load_stats()
    if isinstance(gh, dict):
        base.update(gh)
        return base
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                base.update(json.load(f))
        except Exception:
            pass
    return base

STATS_CACHE = _init_stats()

def _persist_now():
    snap = json.loads(json.dumps(STATS_CACHE))
    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    threading.Thread(target=_gh_push_stats, args=(snap,), daemon=True).start()

def _format_response(data):
    today = _il_today()
    downloads = max(data.get("installed_confirmed", 0), data.get("install_clicks", 0))
    return {
        "ok": True,
        "today": today,
        "today_visits": data.get("daily_visits", {}).get(today, 0),
        "total_visits": data.get("total_visits", 0),
        "downloads": downloads,
        "app_opens": data.get("app_opens", 0),
    }

def _make_png_icon(size):
    rows = []
    border = max(6, size // 16)
    inner = max(12, size // 8)
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            if x < border or x >= size - border or y < border or y >= size - border:
                row.extend((212, 175, 55, 255))
            elif (inner <= x < inner + border and inner <= y < size - inner) or (size - inner - border <= x < size - inner and inner <= y < size - inner) or (inner <= y < inner + border and inner <= x < size - inner) or (size - inner - border <= y < size - inner and inner <= x < size - inner):
                row.extend((245, 208, 97, 255))
            else:
                row.extend((7, 7, 9, 255))
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack("!IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")

@analytics_bp.route("/api/track", methods=["POST"])
def track_event():
    payload = request.get_json(silent=True) or {}
    event = str(payload.get("event", "")).strip()
    today = _il_today()
    with STATS_LOCK:
        if event == "visit":
            STATS_CACHE["total_visits"] = STATS_CACHE.get("total_visits", 0) + 1
            daily = STATS_CACHE.setdefault("daily_visits", {})
            daily[today] = daily.get(today, 0) + 1
        elif event == "app_open":
            STATS_CACHE["app_opens"] = STATS_CACHE.get("app_opens", 0) + 1
        elif event == "install_click":
            STATS_CACHE["install_clicks"] = STATS_CACHE.get("install_clicks", 0) + 1
        elif event == "installed":
            STATS_CACHE["installed_confirmed"] = STATS_CACHE.get("installed_confirmed", 0) + 1
        _persist_now()
        return jsonify(_format_response(STATS_CACHE))

@analytics_bp.route("/api/app-stats", methods=["GET"])
def get_stats():
    with STATS_LOCK:
        return jsonify(_format_response(STATS_CACHE))

@analytics_bp.route("/app-icon-192.png")
def app_icon_192():
    return Response(_make_png_icon(192), mimetype="image/png")

@analytics_bp.route("/app-icon-512.png")
def app_icon_512():
    return Response(_make_png_icon(512), mimetype="image/png")

@analytics_bp.route("/sw.js")
def root_sw():
    js = 'self.addEventListener("install",function(e){self.skipWaiting();});self.addEventListener("activate",function(e){e.waitUntil(clients.claim());});self.addEventListener("fetch",function(e){e.respondWith(fetch(e.request));});'
    return Response(js, mimetype="application/javascript")

@analytics_bp.route("/ping", methods=["GET", "HEAD"])
def ping_alive():
    return Response("OK", status=200, mimetype="text/plain")

def load_chat_messages():
    gh_data = _github_load_chat()
    if isinstance(gh_data, list):
        pruned = _prune_24h(gh_data)
        try:
            with open(CHAT_FILE, "w", encoding="utf-8") as f:
                json.dump(pruned, f, ensure_ascii=False)
        except Exception:
            pass
        return pruned
    try:
        if os.path.exists(CHAT_FILE):
            with open(CHAT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return _prune_24h(data)
    except Exception:
        pass
    return []

def save_chat_messages(msgs):
    pruned = _prune_24h(msgs)
    try:
        with open(CHAT_FILE, "w", encoding="utf-8") as f:
            json.dump(pruned, f, ensure_ascii=False)
    except Exception:
        pass
    _github_save_chat_async(list(pruned))

CHAT_MESSAGES = load_chat_messages()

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
    global CHAT_MESSAGES
    now_ts = time.time()
    now_str = get_il_now().strftime("%H:%M")
    CHAT_MESSAGES = _prune_24h(CHAT_MESSAGES)
    CHAT_MESSAGES.append({
        "id": int(now_ts * 1000) + len(CHAT_MESSAGES),
        "ts": now_ts,
        "ip": "BOT_SYSTEM",
        "nick": "בוט הקהילה (24/7)",
        "color": "#ffd166",
        "font": "modern",
        "text": text,
        "time": now_str,
        "is_bot": True,
    })
    save_chat_messages(CHAT_MESSAGES)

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
## === BLOCK 2: GEMINI AI ENGINE (MULTI-TURN + AUTO MODEL) ===
def get_day_free_summary(req_wd):
    now_il = get_il_now()
    days_he = [
        "שני", "שלישי", "רביעי",
        "חמישי", "שישי", "שבת", "ראשון",
    ]
    today_wd = str(now_il.weekday())
    target_wd = req_wd if req_wd is not None else today_wd
    by_wd = (CHANCE_REF or {}).get("by_weekday", {})
    day_data = by_wd.get(target_wd) or by_wd.get(today_wd) or {}

    lines = []
    day_name = day_data.get("name") or days_he[int(target_wd)]
    regs = day_data.get("regular_5") or []
    if regs and regs[0].get("spade") != "-":
        r1 = regs[0]
        lines.append(
            f"צ'אנס חינמי ל{day_name}: "
            f"עלה {r1.get('spade')}, לב {r1.get('heart')}, "
            f"יהלום {r1.get('diamond')}, תלתן {r1.get('club')}."
        )
    for idx, m in enumerate(day_data.get("methods") or [], 1):
        label = m.get("name") or m.get("price") or f"שיטה {idx}"
        lines.append(
            f"שיטה חינמית ({label}) ל{day_name}: "
            f"עלה {','.join(m.get('spade', []))}, "
            f"לב {','.join(m.get('heart', []))}, "
            f"יהלום {','.join(m.get('diamond', []))}, "
            f"תלתן {','.join(m.get('club', []))}."
        )
    for wd in ((WINNER_REF or {}).get("days") or [])[:3]:
        for g in (wd.get("games") or [])[:3]:
            lines.append(
                f"ווינר חינמי ({wd.get('date', '')}): "
                f"{g.get('home')} נגד {g.get('away')} "
                f"(שעה {g.get('time')}, ממוצע {g.get('avg')})."
            )
    return "\n".join(lines)

def build_system_prompt(user_nick, req_wd):
    now_il = get_il_now()
    days_he = [
        "שני", "שלישי", "רביעי",
        "חמישי", "שישי", "שבת", "ראשון",
    ]
    free_summary = get_day_free_summary(req_wd)
    return (
        "אתה עוזר בינה מלאכותית חכם, טבעי וחד (בדיוק כמו צ'אט AI מתקדם) "
        f"שמשוחח בעברית עם {user_nick} ועם חברי הקהילה באתר.\n"
        f"הזמן כעת: יום {days_he[now_il.weekday()]}, "
        f"{now_il.strftime('%d.%m.%Y')}, שעה {now_il.strftime('%H:%M')}.\n"
        "הנחיות:\n"
        "1. ענה ישירות ובעניין על כל נושא שבעולם (שיחה חופשית, ידע כללי, "
        "שאלות המשך, ספורט וכו'). אל תדביק רשימת המלצות אם לא שאלו עליהן.\n"
        "2. רק כששואלים על צ'אנס, רב-צ'אנס, שיטות או ווינר (להיום, למחר "
        "או ליום ספציפי), השתמש בנתונים החינמיים הפתוחים שלמטה.\n"
        "3. לעולם אל תחשוף, תנחש או תמציא שיטות מתוך קטגוריית מועדון "
        "ה-VIP הסגורה ואל תמסור קוד גישה ל-VIP. אם שואלים על ה-VIP, "
        "הסבר בנימוס שהקטגוריה סגורה לבעלי קוד גישה בלבד.\n"
        "4. אם סכום או יום מסוים לא מופיעים בנתונים החינמיים, אמור זאת "
        "בפשטות ואל תמציא קלפים או משחקים.\n\n"
        f"מאגר ההמלצות החינמיות הפתוחות באתר:\n{free_summary}"
    )

def build_contents(user_nick, current_text):
    contents = []
    with CHAT_LOCK:
        recent = list(_prune_24h(CHAT_MESSAGES)[-8:])
    for m in recent:
        txt = str(m.get("text") or "").strip()
        if not txt:
            continue
        role = "model" if m.get("is_bot") else "user"
        msg_line = txt if role == "model" else f"{m.get('nick', 'אורח')}: {txt}"
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"][0]["text"] += f"\n{msg_line}"
        else:
            contents.append({"role": role, "parts": [{"text": msg_line}]})
    if not contents or contents[-1]["role"] != "user":
        contents.append({
            "role": "user",
            "parts": [{"text": f"{user_nick}: {current_text}"}],
        })
    return contents

def get_candidate_models(api_key, g_host):
    global CACHED_MODELS
    if CACHED_MODELS:
        return CACHED_MODELS
    preferred = [
        os.environ.get("GEMINI_MODEL", "").strip(),
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-flash-latest",
    ]
    models = [m for m in preferred if m]
    try:
        r = requests.get(
            f"https://{g_host}/v1beta/models",
            headers={"x-goog-api-key": api_key},
            timeout=(5, 8),
        )
        if r.status_code == 200:
            for item in (r.json().get("models") or []):
                methods = item.get("supportedGenerationMethods") or []
                name = str(item.get("name") or "").replace("models/", "")
                if "generateContent" in methods and "flash" in name and name not in models:
                    models.append(name)
    except Exception:
        pass
    seen = []
    for m in models:
        if m and m not in seen:
            seen.append(m)
    CACHED_MODELS = seen[:6]
    return CACHED_MODELS

def ask_gemini(user_nick, text, req_wd):
    api_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()
    if not api_key:
        print("CHAT_BOT: Missing GEMINI_API_KEY", flush=True)
        return None

    g_host = "generativelanguage." + "googleapis.com"
    payload = {
        "system_instruction": {
            "parts": [{"text": build_system_prompt(user_nick, req_wd)}]
        },
        "contents": build_contents(user_nick, text),
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 1000,
        },
    }

    for model_name in get_candidate_models(api_key, g_host):
        url = (
            f"https://{g_host}/v1beta/models/"
            f"{model_name}:generateContent"
        )
        try:
            r = requests.post(
                url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                timeout=(5, 18),
            )
            if r.status_code == 200:
                data = r.json()
                cands = data.get("candidates") or []
                parts = (
                    cands[0].get("content", {}).get("parts") or []
                    if cands else []
                )
                ans = "".join(
                    p.get("text", "")
                    for p in parts
                    if not p.get("thought")
                ).strip()
                if ans:
                    return ans
            else:
                print(
                    f"CHAT_BOT: {model_name} -> HTTP {r.status_code} {r.text[:160]}",
                    flush=True,
                )
        except Exception as exc:
            print(f"CHAT_BOT: {model_name} err: {exc}", flush=True)
    return None

def build_bot_reply(user_nick, text):
    req_wd = detect_requested_weekday(text.strip().lower())
    ans = ask_gemini(user_nick, text.strip(), req_wd)
    if ans:
        return ans
    low = text.strip().lower()
    if any(k in low for k in ["צ'אנס", "צאנס", "שיטה", "שיטות", "ווינר", "המלצה"]):
        summary = get_day_free_summary(req_wd)
        if summary:
            return summary
    return None

def async_bot_worker(user_nick, text):
    try:
        reply = build_bot_reply(user_nick, text)
        if reply:
            with CHAT_LOCK:
                add_bot_message(reply)
    except Exception as exc:
        print(f"CHAT_BOT worker err: {exc}", flush=True)
## === END BLOCK 2 ===
## === BLOCK 3: 24H SHARED CHAT ROUTES ===
def init_chat(app, winner_data, chance_data):
    global WINNER_REF, CHANCE_REF, CHAT_MESSAGES
    WINNER_REF = winner_data
    CHANCE_REF = chance_data
    with CHAT_LOCK:
        CHAT_MESSAGES = _prune_24h(CHAT_MESSAGES)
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
    global CHAT_MESSAGES
    ip = get_client_ip()
    now_ts = time.time()
    nick_q = request.args.get("nick", "").strip()[:20]
    with CHAT_LOCK:
        before_len = len(CHAT_MESSAGES)
        CHAT_MESSAGES = _prune_24h(CHAT_MESSAGES)
        if not CHAT_MESSAGES:
            add_bot_message(
                "בוצע ניקיון יומי אוטומטי (24 שעות). "
                "ברוכים הבאים לחדר הקהילה 24/7 (+18)!"
            )
        elif len(CHAT_MESSAGES) != before_len:
            save_chat_messages(CHAT_MESSAGES)

        if nick_q:
            ACTIVE_USERS[ip] = {"nick": nick_q, "last_seen": now_ts}
        online_cnt = sum(
            1 for u in ACTIVE_USERS.values()
            if now_ts - u["last_seen"] < 90
        )
        rec = IP_VIOLATIONS.get(ip, {"strikes": 0, "muted_until": 0})
        mute_rem = max(0, int(rec["muted_until"] - now_ts))
        public_msgs = [
            {k: v for k, v in m.items() if k not in ("ip", "ts")}
            for m in CHAT_MESSAGES[-150:]
        ]
        return jsonify({
            "messages": public_msgs,
            "online": max(1, online_cnt),
            "mute_seconds": mute_rem,
            "strikes": rec.get("strikes", 0),
        })

@chat_bp.route("/api/chat/send", methods=["POST"])
def api_chat_send():
    global CHAT_MESSAGES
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
        CHAT_MESSAGES = _prune_24h(CHAT_MESSAGES)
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
                "ההודעה נמחקה והוא הושתק ל-24 שעות"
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
            "ts": now_ts,
            "ip": ip,
            "nick": nick,
            "color": color,
            "font": font,
            "text": text,
            "time": now_str,
            "is_bot": False,
        })
        save_chat_messages(CHAT_MESSAGES)

    threading.Thread(
        target=async_bot_worker, args=(nick, text), daemon=True
    ).start()
    return jsonify({"ok": True})
## === END BLOCK 3 ===
