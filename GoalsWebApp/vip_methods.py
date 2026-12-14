import os
import re
import json
import base64
from datetime import datetime, timedelta, timezone
import requests
from flask import Blueprint, jsonify, request

vip_bp = Blueprint("vip_bp", __name__)

VIP_ACCESS_CODE = os.environ.get("VIP_ACCESS_CODE", "909011")
VIP_ADMIN_CODE = os.environ.get("VIP_ADMIN_CODE", "8493")
VIP_AMOUNTS = [30, 45, 60, 120]

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_VIP_PATH = "GoalsWebApp/vip_daily_data.json"
LOCAL_VIP_FILE = os.path.join(os.path.dirname(__file__), "vip_daily_data.json")

RAV_SHAPES = {
    30:  (3, 2, 1, 1),
    45:  (3, 3, 1, 1),
    60:  (3, 2, 2, 1),
    120: (3, 2, 2, 2),
}

C3_SHAPES = {
    30:  (3, 2, 1),
    45:  (3, 3, 1),
    60:  (3, 2, 2),
    120: (3, 3, 2),
}

SUIT_KEYS = ["עלה", "לב", "יהלום", "תלתן"]
ALL_CARDS = ["10", "Q", "A", "K", "9", "7", "8", "J"]

def _il_today_str():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")
    def _default_vip_state():
    return {
        "updated_at": _il_today_str(),
        "directions": [
            {
                "name": "כיוון א' – הצמד המוביל (10+Q / 10+A)",
                "עלה": ["10", "Q", "A"],
                "לב": ["Q", "A", "10"],
                "יהלום": ["Q", "10", "7"],
                "תלתן": ["Q", "7", "10"],
            },
            {
                "name": "כיוון ב' – קינגים/קצוות (K..7 / Q..7)",
                "עלה": ["K", "Q", "10"],
                "לב": ["10", "A", "Q"],
                "יהלום": ["Q", "10", "9"],
                "תלתן": ["7", "A", "Q"],
            },
            {
                "name": "כיוון ג' – תשיעיות ואסים (9+A / A..A)",
                "עלה": ["9", "A", "J"],
                "לב": ["A", "9", "Q"],
                "יהלום": ["9", "8", "10"],
                "תלתן": ["A", "9", "Q"],
            },
        ],
        "c2_pairs": [
            {
                "id": 1,
                "title": "צמד #1 (הכי חוזר באוטומטים)",
                "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)",
                "suits": {"עלה": "10", "לב": "Q"},
            },
            {
                "id": 2,
                "title": "צמד #2 (רצף מוביל חזק)",
                "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)",
                "suits": {"עלה": "10", "לב": "A"},
            },
            {
                "id": 3,
                "title": "צמד #3 (צמד סיום חוזר)",
                "positions": "מיקום 3 (♦️ יהלום) + מיקום 4 (♣️ תלתן)",
                "suits": {"יהלום": "Q", "תלתן": "7"},
            },
        ],
    }

def _gh_load(path):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    try:
        url = f"https://github.com{GITHUB_REPO}/contents/{path}"
        r = requests.get(
            url,
            headers={
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "Accept": "application/vnd.github+json",
            },
            timeout=6,
        )
        if r.status_code == 200:
            raw = base64.b64decode(r.json().get("content", "")).decode("utf-8", errors="ignore")
            return json.loads(raw)
    except Exception:
        pass
    return None

def _gh_save(path, obj, msg):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False
    try:
        url = f"https://github.com{GITHUB_REPO}/contents/{path}"
        hdrs = {
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json",
        }
        sha = None
        r_get = requests.get(url, headers=hdrs, timeout=6)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
        encoded = base64.b64encode(
            json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
        ).decode("ascii")
        body = {"message": msg, "content": encoded}
        if sha:
            body["sha"] = sha
        r_put = requests.put(url, headers=hdrs, json=body, timeout=8)
        return r_put.status_code in (200, 201)
    except Exception:
        return False

def _load_vip_state():
    gh = _gh_load(GITHUB_VIP_PATH)
    if isinstance(gh, dict) and gh.get("directions"):
        return gh
    if os.path.exists(LOCAL_VIP_FILE):
        try:
            with open(LOCAL_VIP_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data.get("directions"):
                    return data
        except Exception:
            pass
    return _default_vip_state()

VIP_STATE_CACHE = _load_vip_state()
def parse_automat_tokens(raw_text):
    chunks = re.split(r"[\s,\-\n\r;/|]+", raw_text.upper().strip())
    tickets = []
    for ch in chunks:
        if not ch:
            continue
        cards = re.findall(r"10|[789JQKA]", ch)
        if len(cards) == 4:
            tickets.append(cards)
    return tickets

def analyze_tickets_to_vip(tickets):
    pos_counts = [{}, {}, {}, {}]
    pair_counts = {}

    for t in tickets:
        for i in range(4):
            c = t[i]
            pos_counts[i][c] = pos_counts[i].get(c, 0) + 1
        for (i, j) in [(0, 1), (1, 2), (2, 3), (0, 3)]:
            key = (i, j, t[i], t[j])
            pair_counts[key] = pair_counts.get(key, 0) + 1

    ranked_pos = []
    for i in range(4):
        ordered = sorted(
            pos_counts[i].keys(),
            key=lambda c: (-pos_counts[i][c], ALL_CARDS.index(c) if c in ALL_CARDS else 99),
        )
        for c in ALL_CARDS:
            if c not in ordered:
                ordered.append(c)
        ranked_pos.append(ordered)

    top_pairs = sorted(pair_counts.keys(), key=lambda k: -pair_counts[k])

    dir1 = {
        "name": "כיוון א' – הצמדים והמיקומים המובילים",
        "עלה": ranked_pos[0][:3],
        "לב": ranked_pos[1][:3],
        "יהלום": ranked_pos[2][:3],
        "תלתן": ranked_pos[3][:3],
    }

    dir2 = {
        "name": "כיוון ב' – מיקומים חוזרים משניים ודמויות",
        "עלה": [ranked_pos[0][1], ranked_pos[0][0], ranked_pos[0][2]],
        "לב": [ranked_pos[1][1], ranked_pos[1][0], ranked_pos[1][2]],
        "יהלום": [ranked_pos[2][1], ranked_pos[2][0], ranked_pos[2][2]],
        "תלתן": [ranked_pos[3][1], ranked_pos[3][0], ranked_pos[3][2]],
    }

    dir3 = {
        "name": "כיוון ג' – פריסת עומק מהאוטומטים",
        "עלה": [ranked_pos[0][2], ranked_pos[0][0], ranked_pos[0][1]],
        "לב": [ranked_pos[1][2], ranked_pos[1][0], ranked_pos[1][1]],
        "יהלום": [ranked_pos[2][2], ranked_pos[2][0], ranked_pos[2][1]],
        "תלתן": [ranked_pos[3][2], ranked_pos[3][0], ranked_pos[3][1]],
    }

    suit_labels = [
        "מיקום 1 (♠️ עלה)",
        "מיקום 2 (♥️ לב)",
        "מיקום 3 (♦️ יהלום)",
        "מיקום 4 (♣️ תלתן)",
    ]
    c2_list = []
    used_pairs = set()
    for (i, j, c1, c2) in top_pairs:
        if (i, j, c1, c2) in used_pairs:
            continue
        used_pairs.add((i, j, c1, c2))
        cnt = pair_counts[(i, j, c1, c2)]
        c2_list.append({
            "id": len(c2_list) + 1,
            "title": f"צמד #{len(c2_list) + 1} (חזר {cnt} פעמים באוטומטים)",
            "positions": f"{suit_labels[i]} + {suit_labels[j]}",
            "suits": {SUIT_KEYS[i]: c1, SUIT_KEYS[j]: c2},
        })
        if len(c2_list) == 3:
            break

    while len(c2_list) < 3:
        n = len(c2_list)
        c2_list.append({
            "id": n + 1,
            "title": f"צמד #{n + 1} (מוביל לפי מיקום)",
            "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)",
            "suits": {"עלה": ranked_pos[0][n % 3], "לב": ranked_pos[1][n % 3]},
        })

    return {
        "updated_at": _il_today_str(),
        "tickets_count": len(tickets),
        "directions": [dir1, dir2, dir3],
        "c2_pairs": c2_list,
    }
    def build_daily_vip():
    st = VIP_STATE_CACHE
    dirs = st.get("directions") or _default_vip_state()["directions"]
    rav_by_amt = {}
    c3_by_amt = {}
    for amt in VIP_AMOUNTS:
        r_shape = RAV_SHAPES[amt]
        c_shape = C3_SHAPES[amt]
        rav_by_amt[str(amt)] = []
        c3_by_amt[str(amt)] = []
        active_dirs = dirs[:2] if amt in (60, 120) else dirs[:3]
        for idx, d in enumerate(active_dirs, 1):
            r_suits = {
                "עלה": ", ".join(d["עלה"][:r_shape[0]]),
                "לב": ", ".join(d["לב"][:r_shape[1]]),
                "יהלום": ", ".join(d["יהלום"][:r_shape[2]]),
                "תלתן": ", ".join(d["תלתן"][:r_shape[3]]),
            }
            rav_by_amt[str(amt)].append({
                "id": idx,
                "direction": d["name"],
                "price": amt,
                "layout": "×".join(str(x) for x in r_shape),
                "note": "",
                "suits": r_suits,
            })
            c_suits = {
                "עלה": ", ".join(d["עלה"][:c_shape[0]]),
                "לב": ", ".join(d["לב"][:c_shape[1]]),
                "תלתן": ", ".join(d["תלתן"][:c_shape[2]]),
            }
            c3_by_amt[str(amt)].append({
                "id": idx,
                "direction": d["name"],
                "price": amt,
                "layout": "×".join(str(x) for x in c_shape),
                "note": "שילוב מוגבר" if amt == 120 else "",
                "suits": c_suits,
            })
    return {
        "updated_at": st.get("updated_at") or _il_today_str(),
        "rav_by_amount": rav_by_amt,
        "c3_by_amount": c3_by_amt,
        "c2_pairs": st.get("c2_pairs", []),
    }

@vip_bp.route("/api/vip-methods", methods=["POST"])
def get_vip_methods():
    payload = request.get_json(silent=True) or {}
    code = str(payload.get("code", "")).strip()
    if code != VIP_ACCESS_CODE:
        return jsonify({"ok": False, "error": "קוד גישה שגוי"}), 403
    return jsonify({
        "ok": True,
        "amounts": VIP_AMOUNTS,
        "data": build_daily_vip(),
    })

@vip_bp.route("/api/vip-admin-update", methods=["POST"])
def admin_update_vip():
    global VIP_STATE_CACHE
    payload = request.get_json(silent=True) or {}
    admin_code = str(payload.get("admin_code", "")).strip()
    raw_text = str(payload.get("automats", "")).strip()
    if admin_code != VIP_ADMIN_CODE:
        return jsonify({"ok": False, "error": "קוד ניהול מנהלת שגוי"}), 403
    tickets = parse_automat_tokens(raw_text)
    if len(tickets) < 2:
        return jsonify({
            "ok": False,
            "error": "לא זוהו מספיק טפסי אוטומט (יש להזין לפחות 2 צירופים של 4 קלפים, לדוגמה: 1010JQ - QK810)",
        }), 400
    new_state = analyze_tickets_to_vip(tickets)
    VIP_STATE_CACHE = new_state
    try:
        with open(LOCAL_VIP_FILE, "w", encoding="utf-8") as f:
            json.dump(new_state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    saved_gh = _gh_save(GITHUB_VIP_PATH, new_state, f"Update daily VIP ({new_state['updated_at']}) from {len(tickets)} automats")
    return jsonify({
        "ok": True,
        "updated_at": new_state["updated_at"],
        "parsed_count": len(tickets),
        "saved_cloud": saved_gh,
        "amounts": VIP_AMOUNTS,
        "data": build_daily_vip(),
    })
