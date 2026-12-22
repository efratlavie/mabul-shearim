import os, re, json, base64, random, requests
from datetime import datetime, timedelta, timezone
from flask import jsonify, request

VIP_ADMIN_CODE = os.environ.get("VIP_ADMIN_CODE", "5010")
VIP_AMOUNTS = [30, 45, 60, 120]
MAX_DEVICES_PER_SUB = 2

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_SUBS_PATH = "vip_subscribers.json"
LOCAL_SUBS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vip_subscribers.json")
SUBS_CACHE = []

def _il_today_str():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")

def _gh_subs_url():
    return f"https://github.com{GITHUB_REPO}/contents/{GITHUB_SUBS_PATH}"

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
  def register_vip_subs_routes(vip_bp, build_daily_vip_fn):
    @vip_bp.route("/api/vip-register", methods=["POST"])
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
      
