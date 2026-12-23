import os, re, json, base64, random, requests
import hashlib, hmac, secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from threading import RLock
from flask import jsonify, request

VIP_ADMIN_CODE = os.environ.get("VIP_ADMIN_CODE", "5010")
VIP_AMOUNTS = [30, 45, 60, 120]
MAX_DEVICES_PER_SUB = 2
# Temporarily suspend device-based admission limits as requested.
# Set this to True only when the owner chooses to re-enable the limit.
VIP_DEVICE_LIMIT_ENABLED = False

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_SUBS_PATH = "vip_subscribers.json"
LOCAL_SUBS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vip_subscribers.json")
SUBS_CACHE = []
SUBS_LOCK = RLock()
# First-party, server-set, signed browser identity. It is a device-slot
# identifier, not an authentication credential; the personal VIP code
# is still checked on every request.
VIP_BROWSER_COOKIE = "vip_browser_id_v2"
VIP_BROWSER_COOKIE_AGE = 365 * 24 * 60 * 60
# Reuse an existing high-entropy deployment secret when available, so a
# normal Render deploy does not invalidate the new cookie. No new setting
# is required. A process-local key is only a fallback for standalone tests.
_cookie_secret = os.environ.get("VIP_DEVICE_COOKIE_SECRET", "").strip() or GITHUB_TOKEN or os.environ.get("SECRET_KEY", "").strip()
_COOKIE_KEY = hmac.new(_cookie_secret.encode(), b"vip-browser-cookie-v2", hashlib.sha256).digest() if _cookie_secret else secrets.token_bytes(32)


def _with_subs_lock(fn):
    # Flask serves multiple requests in parallel; serialize subscriber updates.
    @wraps(fn)
    def wrapped(*args, **kwargs):
        with SUBS_LOCK:
            return fn(*args, **kwargs)
    return wrapped

def _valid_device_id(value):
    return isinstance(value, str) and re.fullmatch(r"dev_[a-zA-Z0-9_-]{8,76}", value) is not None

def _cookie_signature(device_id):
    return hmac.new(_COOKIE_KEY, device_id.encode("ascii"), hashlib.sha256).hexdigest()

def _read_verified_browser_cookie():
    raw = request.cookies.get(VIP_BROWSER_COOKIE, "")
    if not isinstance(raw, str) or len(raw) > 150 or "." not in raw:
        return ""
    device_id, signature = raw.split(".", 1)
    if not _valid_device_id(device_id) or not re.fullmatch(r"[a-f0-9]{64}", signature):
        return ""
    return device_id if hmac.compare_digest(_cookie_signature(device_id), signature) else ""

def _vip_device_response(payload, device_id, status=200):
    response = jsonify(payload)
    response.set_cookie(
        VIP_BROWSER_COOKIE, device_id + "." + _cookie_signature(device_id),
        max_age=VIP_BROWSER_COOKIE_AGE, secure=True, httponly=True,
        samesite="Lax", path="/api/vip-methods"
    )
    response.headers["Cache-Control"] = "no-store"
    return response, status

def _clear_rejected_devices(sub):
    sub["share_alerts"] = 0
    sub["rejected_device_ids"] = []
    sub["verified_rejected_device_ids"] = []
    sub["pending_rejected_device_id"] = ""

def _register_unknown_attempt(sub, device_id, verified):
    # The first unknown request is always denied and produces an alert.
    # Do not treat client-generated IDs alone as proof of distinct browsers:
    # Safari can lose localStorage or JS cookies. Confirm a rejected browser
    # only when it returns its valid server-issued signed cookie.
    prior = sub.get("verified_rejected_device_ids", [])
    confirmed = list(dict.fromkeys(d for d in prior if _valid_device_id(d))) if isinstance(prior, list) else []
    pending = sub.get("pending_rejected_device_id", "")
    if not _valid_device_id(pending):
        pending = ""
    if verified:
        if device_id not in confirmed:
            confirmed.append(device_id)
        # A verified attempt replaces the single provisional warning. Do
        # not retain unrelated unproven identifiers as extra device alerts.
        pending = ""
    elif device_id not in confirmed and not pending:
        # Keep one provisional alert instead of accumulating ephemeral IDs
        # or writing to storage on every click with a newly generated ID.
        pending = device_id
    alerts = list(dict.fromkeys(confirmed + ([pending] if pending else [])))
    new_values = {
        "verified_rejected_device_ids": confirmed,
        "pending_rejected_device_id": pending,
        "rejected_device_ids": alerts,
        "share_alerts": len(alerts),
    }
    if len(confirmed) >= 2:
        new_values["status"] = "blocked"
    changed = any(sub.get(k) != v for k, v in new_values.items())
    sub.update(new_values)
    return changed

def _il_today_str():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")

def _gh_subs_url():
    host = "api." + "github.com"
    return f"https://{host}/repos/{GITHUB_REPO}/contents/{GITHUB_SUBS_PATH}"

def _load_subscribers():
    global SUBS_CACHE
    if os.path.exists(LOCAL_SUBS_FILE):
        try:
            with open(LOCAL_SUBS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) >= len(SUBS_CACHE):
                    SUBS_CACHE = data
                    return SUBS_CACHE
        except Exception:
            pass
    if not SUBS_CACHE and GITHUB_TOKEN and GITHUB_REPO:
        try:
            r = requests.get(_gh_subs_url(), headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}, timeout=6)
            if r.status_code == 200:
                gh = json.loads(base64.b64decode(r.json().get("content", "")).decode("utf-8", errors="ignore"))
                if isinstance(gh, list):
                    SUBS_CACHE = gh
        except Exception:
            pass
    return SUBS_CACHE

def _save_subscribers(subs_list):
    global SUBS_CACHE
    SUBS_CACHE = subs_list
    try:
        with open(LOCAL_SUBS_FILE, "w", encoding="utf-8") as f:
            json.dump(SUBS_CACHE, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    if GITHUB_TOKEN and GITHUB_REPO:
        try:
            url = _gh_subs_url()
            hdrs = {"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
            sha = None
            r_get = requests.get(url, headers=hdrs, timeout=6)
            if r_get.status_code == 200:
                sha = r_get.json().get("sha")
            body = {"message": "Update VIP subscribers", "content": base64.b64encode(json.dumps(SUBS_CACHE, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")}
            if sha:
                body["sha"] = sha
            requests.put(url, headers=hdrs, json=body, timeout=8)
        except Exception:
            pass

def _gen_6digit(existing):
    used = {str(s.get("code", "")) for s in existing if s.get("code")}
    for _ in range(500):
        c = f"{random.randint(100000, 999999)}"
        if c not in used and c != VIP_ADMIN_CODE:
            return c
    return f"{random.randint(100000, 999999)}"

def _days_left(exp_ts):
    if not exp_ts:
        return 0
    diff = float(exp_ts) - datetime.now(timezone.utc).timestamp()
    return 0 if diff <= 0 else max(1, int((diff + 86399) // 86400))

def _exp_date(exp_ts):
    if not exp_ts:
        return ""
    return (datetime.fromtimestamp(float(exp_ts), tz=timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")

def _norm_phone(raw):
    d = re.sub(r"\D", "", str(raw or ""))
    if d.startswith("972"):
        d = "0" + d[3:]
    return d if len(d) == 10 and d.startswith("05") else ""
# --- ROUTES ---
def register_vip_subs_routes(vip_bp, build_daily_vip_fn):
    @vip_bp.route("/api/vip-register", methods=["POST"])
    @_with_subs_lock
    def vip_register_request():
        p = request.get_json(silent=True) or {}
        name = str(p.get("name", "")).strip()[:60]
        phone = _norm_phone(p.get("phone", ""))
        if not name or not phone:
            return jsonify({"ok": False, "error": "נא למלא שם מלא ומספר וואטסאפ ישראלי תקין בן 10 ספרות"}), 400
        subs = list(_load_subscribers())
        subs.insert(0, {
            "id": f"sub_{int(datetime.now(timezone.utc).timestamp())}_{random.randint(100,999)}",
            "name": name, "phone": phone, "code": "", "status": "pending",
            "device_ids": [], "share_alerts": 0, "created_at": _il_today_str(), "expires_ts": 0
        })
        _save_subscribers(subs)
        return jsonify({"ok": True})

    @vip_bp.route("/api/vip-check-status", methods=["POST"])
    @_with_subs_lock
    def vip_check_sub_status():
        entered = str((request.get_json(silent=True) or {}).get("code", "")).strip()
        if entered == VIP_ADMIN_CODE:
            return jsonify({"ok": True, "name": "מנהלת האתר", "days_left": 999, "expires_date": "ללא הגבלה", "devices_used": 0})
        if not re.fullmatch(r"\d{6}", entered):
            return jsonify({"ok": False, "error": "נא להזין קוד אישי בן 6 ספרות"}), 400
        m = next((s for s in _load_subscribers() if str(s.get("code", "")).strip() == entered), None)
        if not m:
            return jsonify({"ok": False, "error": "קוד לא נמצא במערכת"}), 404
        if m.get("status") == "blocked":
            return jsonify({"ok": False, "error": "הקוד נחסם עקב הפרת תקנון"}), 403
        devs = m.get("device_ids") if isinstance(m.get("device_ids"), list) else []
        return jsonify({"ok": True, "name": m.get("name", "מנוי VIP"), "days_left": _days_left(m.get("expires_ts", 0)), "expires_date": _exp_date(m.get("expires_ts", 0)), "devices_used": len(devs)})

    @vip_bp.route("/api/vip-forgot-code", methods=["POST"])
    @_with_subs_lock
    def vip_forgot_code():
        phone = _norm_phone((request.get_json(silent=True) or {}).get("phone", ""))
        if not phone:
            return jsonify({"ok": False, "error": "נא להזין מספר וואטסאפ תקין בן 10 ספרות"}), 400
        subs = list(_load_subscribers())
        m = next((s for s in subs if _norm_phone(s.get("phone", "")) == phone), None)
        if not m:
            return jsonify({"ok": False, "error": "מספר הוואטסאפ לא נמצא ברשימת המנויים"}), 404
        m["forgot_request"] = _il_today_str()
        _save_subscribers(subs)
        return jsonify({"ok": True, "name": m.get("name", "מנוי VIP"), "phone": phone})

    @vip_bp.route("/api/vip-methods", methods=["POST"])
    def get_vip_methods():
        p = request.get_json(silent=True) or {}
        entered = str(p.get("code", "")).strip()
        if entered == VIP_ADMIN_CODE:
            return jsonify({"ok": True, "is_admin": True, "subscriber_name": "מנהלת האתר", "days_left": 999, "expires_date": "ללא הגבלה", "amounts": VIP_AMOUNTS, "data": build_daily_vip_fn()})
        if not re.fullmatch(r"\d{6}", entered):
            return jsonify({"ok": False, "error": "יש להזין קוד אישי בן 6 ספרות בלבד"}), 403
        verified_id = _read_verified_browser_cookie()
        client_id = p.get("device_id", "")
        if not _valid_device_id(client_id):
            client_id = ""
        legacy_id = request.cookies.get("vip_device_uid", "")
        if not _valid_device_id(legacy_id):
            legacy_id = ""

        # Keep the check and registration atomic across concurrent requests.
        # Build the recommendations after releasing the lock.
        with SUBS_LOCK:
            subs = _load_subscribers()
            m = next((s for s in subs if str(s.get("code", "")).strip() == entered), None)
            if not m or m.get("status") == "blocked":
                return jsonify({"ok": False, "error": "קוד גישה שגוי או נחסם עקב הפרת תקנון"}), 403
            d_left = _days_left(m.get("expires_ts", 0))
            if d_left <= 0:
                return jsonify({"ok": False, "error": "⛔ תוקף המנוי החודשי הסתיים והקוד אינו פעיל. לחידוש פני להנהלת האתר."}), 403
            devs = m.get("device_ids") if isinstance(m.get("device_ids"), list) else []
            # While paused, do not require a device ID, write device records,
            # or create any automatic sharing alerts/blocks. Keep personal
            # code, subscription expiry and pre-existing/manual blocks intact.
            if not VIP_DEVICE_LIMIT_ENABLED:
                result = {"ok": True, "is_admin": False, "subscriber_name": m.get("name", "מנוי VIP"),
                          "days_left": d_left, "expires_date": _exp_date(m.get("expires_ts", 0)),
                          "devices_used": 0, "device_limits_enabled": False, "amounts": VIP_AMOUNTS}
            else:
                m["device_ids"] = devs
                # Recover an already registered browser from the server cookie even
                # if the JS storage changed. Existing valid client IDs still work.
                candidates = [d for d in (verified_id, client_id, legacy_id) if d]
                dev_id = next((d for d in candidates if d in devs), candidates[0] if candidates else "")
                if not dev_id:
                    # If JavaScript storage is unavailable, establish the server
                    # cookie first. No device slot or sharing alert is consumed.
                    return _vip_device_response({
                        "ok": False, "error": "זיהוי הדפדפן מאותחל. לחצו שוב על כניסה ל-VIP. אם ההודעה חוזרת, יש לאפשר עוגיות בדפדפן.",
                        "device_cookie_pending": True
                    }, "dev_" + secrets.token_hex(16), 409)
                if dev_id not in devs:
                    if len(devs) < MAX_DEVICES_PER_SUB:
                        devs.append(dev_id)
                        _save_subscribers(subs)
                    else:
                        # Every third browser is denied, even before confirmation.
                        # An account-wide block requires two different verified
                        # server cookies, not merely two newly generated JS IDs.
                        if _register_unknown_attempt(m, dev_id, verified_id == dev_id):
                            _save_subscribers(subs)
                        if m.get("status") == "blocked":
                            return _vip_device_response({"ok": False, "error": "⛔ המנוי נחסם בעקבות כניסות מאומתות מדפדפנים נוספים. יש לפנות להנהלת האתר."}, dev_id, 403)
                        return _vip_device_response({"ok": False, "error": "⛔ כבר רשומים 2 מכשירים במנוי. כניסה מדפדפן נוסף נחסמה. אם זהו המכשיר שלך, פני להנהלת האתר לאיפוס מכשירים."}, dev_id, 403)
                result = {"ok": True, "is_admin": False, "subscriber_name": m.get("name", "מנוי VIP"), "days_left": d_left, "expires_date": _exp_date(m.get("expires_ts", 0)), "devices_used": len(devs), "amounts": VIP_AMOUNTS}
        result["data"] = build_daily_vip_fn()
        if not VIP_DEVICE_LIMIT_ENABLED:
            return jsonify(result)
        return _vip_device_response(result, dev_id)

    @vip_bp.route("/api/vip-subs/list", methods=["POST"])
    @_with_subs_lock
    def vip_subs_list():
        if str((request.get_json(silent=True) or {}).get("admin_code", "")).strip() != VIP_ADMIN_CODE:
            return jsonify({"ok": False, "error": "קוד ניהול שגוי"}), 403
        return jsonify({"ok": True, "subscribers": [{**s, "days_left": _days_left(s.get("expires_ts", 0)) if s.get("code") else 0, "expires_date": _exp_date(s.get("expires_ts", 0))} for s in _load_subscribers()]})

    @vip_bp.route("/api/vip-subs/issue", methods=["POST"])
    @_with_subs_lock
    def vip_subs_issue():
        p = request.get_json(silent=True) or {}
        if str(p.get("admin_code", "")).strip() != VIP_ADMIN_CODE:
            return jsonify({"ok": False, "error": "קוד ניהול שגוי"}), 403
        sub_id, name, phone, days = str(p.get("id", "")).strip(), str(p.get("name", "")).strip()[:60], _norm_phone(p.get("phone", "")), int(p.get("days", 30))
        subs = list(_load_subscribers())
        now_ts = datetime.now(timezone.utc).timestamp()
        t = next((s for s in subs if s.get("id") == sub_id), None)
        if t:
            if not t.get("code"):
                t["code"] = _gen_6digit(subs)
            t["expires_ts"] = max(now_ts, float(t.get("expires_ts", 0))) + (days * 86400)
            t["status"] = "active"
            t["forgot_request"] = ""
        else:
            if not name or not phone:
                return jsonify({"ok": False, "error": "נא להזין שם מנוי ומספר וואטסאפ תקין בן 10 ספרות"}), 400
            t = {"id": f"sub_{int(now_ts)}_{random.randint(100,999)}", "name": name, "phone": phone, "code": _gen_6digit(subs), "status": "active", "device_ids": [], "share_alerts": 0, "created_at": _il_today_str(), "expires_ts": now_ts + (days * 86400)}
            subs.insert(0, t)
        _save_subscribers(subs)
        return jsonify({"ok": True, "subscriber": {**t, "days_left": _days_left(t["expires_ts"])}})

    @vip_bp.route("/api/vip-subs/action", methods=["POST"])
    @_with_subs_lock
    def vip_subs_action():
        p = request.get_json(silent=True) or {}
        if str(p.get("admin_code", "")).strip() != VIP_ADMIN_CODE:
            return jsonify({"ok": False, "error": "קוד ניהול שגוי"}), 403
        sub_id, act = str(p.get("id", "")).strip(), str(p.get("action", "")).strip()
        subs = list(_load_subscribers())
        for s in subs:
            if s.get("id") == sub_id:
                if act == "block":
                    s["status"] = "blocked"
                elif act == "unblock":
                    s["status"] = "active"
                    _clear_rejected_devices(s)
                elif act == "reset_devices":
                    s["device_ids"] = []
                    _clear_rejected_devices(s)
                break
        _save_subscribers(subs)
        return jsonify({"ok": True})

    @vip_bp.route("/api/vip-subs/delete", methods=["POST"])
    @_with_subs_lock
    def vip_subs_delete():
        p = request.get_json(silent=True) or {}
        if str(p.get("admin_code", "")).strip() != VIP_ADMIN_CODE:
            return jsonify({"ok": False, "error": "קוד ניהול שגוי"}), 403
        _save_subscribers([s for s in _load_subscribers() if s.get("id") != str(p.get("id", "")).strip()])
        return jsonify({"ok": True})
