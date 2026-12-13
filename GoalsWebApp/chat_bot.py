## === BLOCK 1: CHAT BOT SETUP & GEMINI FIX ===
import datetime
import json
import os
import urllib.error
import urllib.request
from flask import Blueprint, jsonify, request

chat_bp = Blueprint("chat_bp", __name__)

GEMINI_API_KEY = (
    os.environ.get("GEMINI_API_KEY")
    or os.environ.get("GOOGLE_API_KEY")
    or ""
).strip()

GEMINI_MODEL = os.environ.get(
    "GEMINI_MODEL", "gemini-2.5-flash"
).strip()

GEMINI_URL = (
    "https://googleapis.com"
    f"/v1beta/models/{GEMINI_MODEL}:generateContent"
)

HE_DAYS = {
    0: "שני",
    1: "שלישי",
    2: "רביעי",
    3: "חמישי",
    4: "שישי",
    5: "שבת",
    6: "ראשון",
}
## === END BLOCK 1 ===

## === BLOCK 2: PROMPT & FREE SITE DATA ONLY ===
def build_system_prompt(winner_data, chance_data):
    now = datetime.datetime.now()
    today_he = HE_DAYS.get(now.weekday(), "")
    date_str = now.strftime("%d.%m.%Y")

    free_winner = json.dumps(
        winner_data, ensure_ascii=False, default=str
    )[:3500]
    free_chance = json.dumps(
        chance_data, ensure_ascii=False, default=str
    )[:3500]

    return (
        "אתה בוט הקהילה החכם של האתר (24/7). "
        "ענה בעברית ברורה, עניינית וידידותית על כל נושא שבעולם.\n"
        f"התאריך היום: יום {today_he}, {date_str}.\n"
        "כללים מחייבים:\n"
        "1. כששואלים על המלצות יומיות או לפי יום מסוים "
        "(היום, מחר, שני וכו'), התבסס רק על הנתונים החינמיים "
        "שמופיעים כאן למטה והתאם ליום שנשאל.\n"
        "2. אסור בהחלט לחשוף, לנחש או להמציא שיטות מתוך "
        "קטגוריית מועדון ה-VIP הסגורה או למסור קוד גישה ל-VIP. "
        "אם שואלים על שיטות VIP, הסבר בנימוס שהן פתוחות רק "
        "בלשונית מועדון VIP לבעלי קוד גישה.\n"
        "3. אם מידע ליום מסוים לא מופיע בנתונים החינמיים, "
        "ציין זאת בכנות ואל תמציא משחקים או קלפים.\n\n"
        f"נתוני ווינר חינמיים פתוחים באתר:\n{free_winner}\n\n"
        f"נתוני צ'אנס ורב-צ'אנס חינמיים פתוחים באתר:\n{free_chance}"
    )

def ask_gemini(user_text, system_prompt):
    if not GEMINI_API_KEY:
        return "חסר מפתח GEMINI_API_KEY בהגדרות השרת ב-Render."

    body = json.dumps({
        "system_instruction": {
            "parts": [{"text": system_prompt}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_text}],
            }
        ],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 700,
        },
    }).encode("utf-8")

    req = urllib.request.Request(
        GEMINI_URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cands = data.get("candidates") or []
        parts = (
            cands[0].get("content", {}).get("parts") or []
            if cands else []
        )
        reply = "".join(p.get("text", "") for p in parts).strip()
        return reply or "לא התקבלה תשובה מהמודל, נסו לנסח מחדש."
    except urllib.error.HTTPError as err:
        return f"שגיאת שרת Gemini ({err.code}). נסו שוב בעוד רגע."
    except Exception as err:
        return f"שגיאה בחיבור ל-Gemini: {err}"
## === END BLOCK 2 ===

## === BLOCK 3: INIT CHAT ROUTES ===
def init_chat(app, winner_data=None, chance_data=None):
    w_data = winner_data if winner_data is not None else {}
    c_data = chance_data if chance_data is not None else {}

    @chat_bp.route("/api/chat", methods=["POST"])
    @chat_bp.route("/chat", methods=["POST"])
    def handle_chat():
        payload = request.get_json(silent=True) or {}
        raw = str(
            payload.get("message")
            or payload.get("text")
            or payload.get("prompt")
            or ""
        ).strip()
        if not raw:
            return jsonify({"ok": False, "reply": "כתבו שאלה לבוט."}), 400
        cleaned = raw[3:].strip() if raw.startswith("בוט") else raw
        prompt = build_system_prompt(w_data, c_data)
        reply = ask_gemini(cleaned or raw, prompt)
        return jsonify({"ok": True, "reply": reply, "answer": reply})

    if "chat_bp" not in app.blueprints:
        app.register_blueprint(chat_bp)
## === END BLOCK 3 ==
