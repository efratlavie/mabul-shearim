# === VIP BLOCK 1 ===
import os, re, json, base64, requests
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request

vip_bp = Blueprint("vip_bp", __name__)
VIP_ACCESS_CODE = os.environ.get("VIP_ACCESS_CODE", "909011")
VIP_ADMIN_CODE = os.environ.get("VIP_ADMIN_CODE", "5010")
VIP_AMOUNTS = [30, 45, 60, 120]
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_VIP_PATH = "vip_daily_data.json"
LOCAL_VIP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vip_daily_data.json")
RAV_SHAPES = {30: (3, 2, 1, 1), 45: (3, 3, 1, 1), 60: (3, 2, 2, 1), 120: (3, 2, 2, 2)}
C3_SHAPES = {30: (3, 2, 1), 45: (3, 3, 1), 60: (3, 2, 2), 120: (3, 3, 2)}
SUIT_KEYS = ["עלה", "לב", "יהלום", "תלתן"]
ALL_CARDS = ["10", "Q", "A", "K", "9", "7", "8", "J"]

def _il_today_str():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%d.%m.%Y")

def _default_vip_state():
    return {
        "updated_at": _il_today_str(),
        "pos_counts": [{}, {}, {}, {}],
        "ranked_pos": [ALL_CARDS[:], ALL_CARDS[:], ALL_CARDS[:], ALL_CARDS[:]],
        "min_repeat_2x": [[], [], [], []],
        "directions": [
            {"name": "כיוון א' – הצמד המוביל (10+Q / 10+A)", "עלה": ["10", "Q", "A", "K"], "לב": ["Q", "A", "10", "9"], "יהלום": ["Q", "10", "7", "9"], "תלתן": ["Q", "7", "10", "K"]},
            {"name": "כיוון ב' – קינגים/קצוות (K..7 / Q..7)", "עלה": ["K", "Q", "10", "9"], "לב": ["10", "A", "Q", "J"], "יהלום": ["Q", "10", "9", "8"], "תלתן": ["7", "A", "Q", "10"]},
            {"name": "כיוון ג' – תשיעיות ואסים (9+A / A..A)", "עלה": ["9", "A", "J", "K"], "לב": ["A", "9", "Q", "8"], "יהלום": ["9", "8", "10", "7"], "תלתן": ["A", "9", "Q", "7"]},
        ],
        "c2_pairs": [
            {"id": 1, "title": "צמד #1 (הכי חוזר באוטומטים)", "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)", "suits": {"עלה": "10", "לב": "Q"}},
            {"id": 2, "title": "צמד #2 (רצף מוביל חזק)", "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)", "suits": {"עלה": "10", "לב": "A"}},
            {"id": 3, "title": "צמד #3 (צמד סיום חוזר)", "positions": "מיקום 3 (♦️ יהלום) + מיקום 4 (♣️ תלתן)", "suits": {"יהלום": "Q", "תלתן": "7"}},
        ],
    }

def _gh_api_url(path):
    host = "api." + "github.com"
    return f"https://{host}/repos/{GITHUB_REPO}/contents/{path}"

def _gh_load(path):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    try:
        r = requests.get(_gh_api_url(path), headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}, timeout=6)
        if r.status_code == 200:
            return json.loads(base64.b64decode(r.json().get("content", "")).decode("utf-8", errors="ignore"))
    except Exception:
        pass
    return None

def _gh_save(path, obj, msg):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False
    try:
        url = _gh_api_url(path)
        hdrs = {"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
        sha = None
        r_get = requests.get(url, headers=hdrs, timeout=6)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
        body = {"message": msg, "content": base64.b64encode(json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")}
        if sha:
            body["sha"] = sha
        return requests.put(url, headers=hdrs, json=body, timeout=8).status_code in (200, 201)
    except Exception:
        return False

def _load_vip_state():
    if os.path.exists(LOCAL_VIP_FILE):
        try:
            with open(LOCAL_VIP_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data.get("directions"):
                    return data
        except Exception:
            pass
    gh = _gh_load(GITHUB_VIP_PATH)
    if isinstance(gh, dict) and gh.get("directions"):
        return gh
    return _default_vip_state()

VIP_STATE_CACHE = _load_vip_state()

def parse_automat_tokens(raw_text):
    tickets = []
    for ch in re.split(r"[\s,\-\n\r;/|]+", raw_text.upper().strip()):
        cards = re.findall(r"10|[789JQKA]", ch)
        if len(cards) == 4:
            tickets.append(cards)
    return tickets
    # === VIP BLOCK 2 ===
def analyze_tickets_to_vip(tickets):
    pos_counts = [{}, {}, {}, {}]
    pair_counts = {}
    for t in tickets:
        for i in range(4):
            pos_counts[i][t[i]] = pos_counts[i].get(t[i], 0) + 1
        for (i, j) in [(0, 1), (1, 2), (2, 3), (0, 3), (0, 2), (1, 3)]:
            pair_counts[(i, j, t[i], t[j])] = pair_counts.get((i, j, t[i], t[j]), 0) + 1

    ranked_pos = []
    min_repeat_2x = [[], [], [], []]

    for i in range(4):
        ordered = sorted(
            pos_counts[i].keys(),
            key=lambda c: (-pos_counts[i][c], ALL_CARDS.index(c) if c in ALL_CARDS else 99)
        )
        for c in ALL_CARDS:
            if c not in ordered:
                ordered.append(c)
        ranked_pos.append(ordered)

        exact_two = [c for c in ordered if pos_counts[i].get(c, 0) == 2]
        min_repeat_2x[i] = exact_two

    top_pairs = sorted(pair_counts.keys(), key=lambda k: (-pair_counts[k], k[0], k[1]))

    dirs = [
        {
            "name": "כיוון א' – העוגנים החזקים (3+ הופעות במיקום)",
            "עלה": ranked_pos[0][:4],
            "לב": ranked_pos[1][:4],
            "יהלום": ranked_pos[2][:4],
            "תלתן": ranked_pos[3][:4],
        },
        {
            "name": "כיוון ב' – עוגנים + השלמת חזרה מינימלית (2x)",
            "עלה": [ranked_pos[0][0]] + (min_repeat_2x[0][:3] or ranked_pos[0][1:4]),
            "לב": [ranked_pos[1][0]] + (min_repeat_2x[1][:3] or ranked_pos[1][1:4]),
            "יהלום": [ranked_pos[2][0]] + (min_repeat_2x[2][:3] or ranked_pos[2][1:4]),
            "תלתן": [ranked_pos[3][0]] + (min_repeat_2x[3][:3] or ranked_pos[3][1:4]),
        },
        {
            "name": "כיוון ג' – פריסת עומק וצירופים משניים",
            "עלה": [ranked_pos[0][1], ranked_pos[0][2], ranked_pos[0][0], ranked_pos[0][3]],
            "לב": [ranked_pos[1][1], ranked_pos[1][2], ranked_pos[1][0], ranked_pos[1][3]],
            "יהלום": [ranked_pos[2][1], ranked_pos[2][2], ranked_pos[2][0], ranked_pos[2][3]],
            "תלתן": [ranked_pos[3][1], ranked_pos[3][2], ranked_pos[3][0], ranked_pos[3][3]],
        },
    ]

    suit_labels = ["מיקום 1 (♠️ עלה)", "מיקום 2 (♥️ לב)", "מיקום 3 (♦️ יהלום)", "מיקום 4 (♣️ תלתן)"]
    c2_list = []
    for (i, j, c1, c2) in top_pairs[:4]:
        cnt = pair_counts[(i, j, c1, c2)]
        if cnt >= 3:
            tag = "חזרה חזקה באוטומטים"
        elif cnt == 2:
            tag = "חזרה מינימלית (פעמיים) • לכיסוי רחב בלבד"
        else:
            tag = "הופעה בודדת"
        c2_list.append({
            "id": len(c2_list) + 1,
            "title": f"צמד #{len(c2_list) + 1} (חזר {cnt} פעמים • {tag})",
            "positions": f"{suit_labels[i]} + {suit_labels[j]}",
            "suits": {SUIT_KEYS[i]: c1, SUIT_KEYS[j]: c2}
        })
    while len(c2_list) < 3:
        n = len(c2_list)
        c2_list.append({
            "id": n + 1,
            "title": f"צמד #{n + 1} (מוביל לפי מיקום)",
            "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)",
            "suits": {"עלה": ranked_pos[0][n % 3], "לב": ranked_pos[1][n % 3]}
        })

    return {
        "updated_at": _il_today_str(),
        "tickets_count": len(tickets),
        "pos_counts": pos_counts,
        "ranked_pos": ranked_pos,
        "min_repeat_2x": min_repeat_2x,
        "directions": dirs,
        "c2_pairs": c2_list
    }
# === VIP BLOCK 3 ===
def build_daily_vip():
    global VIP_STATE_CACHE
    if os.path.exists(LOCAL_VIP_FILE):
        try:
            with open(LOCAL_VIP_FILE, "r", encoding="utf-8") as f:
                disk_data = json.load(f)
                if isinstance(disk_data, dict) and disk_data.get("directions"):
                    VIP_STATE_CACHE = disk_data
        except Exception:
            pass
    st = VIP_STATE_CACHE
    dirs = st.get("directions") or _default_vip_state()["directions"]
    min_2x = st.get("min_repeat_2x") or [[], [], [], []]
    pos_counts = st.get("pos_counts") or [{}, {}, {}, {}]

    # זיהוי 3 הסדרות החזקות ביותר עבור צ'אנס 3 (כדי להשאיר את הרביעית ריקה בטופס שלם)
    suit_scores = [sum(pos_counts[i].values()) if pos_counts[i] else (10 - i) for i in range(4)]
    # דירוג 3 הסדרות המובילות לפי עוצמת העוגן העליון בכל סדרה
    top_card_scores = [max(pos_counts[i].values()) if pos_counts[i] else (10 - i) for i in range(4)]
    ranked_suits_idx = sorted(range(4), key=lambda i: (-top_card_scores[i], -suit_scores[i], i))
    active_c3_suits = set(ranked_suits_idx[:3])

    rav_by_amt, c3_by_amt = {}, {}
    for amt in VIP_AMOUNTS:
        r_s, c_s = RAV_SHAPES[amt], C3_SHAPES[amt]
        rav_by_amt[str(amt)], c3_by_amt[str(amt)] = [], []
        active_dirs = dirs[:2] if amt in (60, 120) else dirs[:3]

        for idx, d in enumerate(active_dirs, 1):
            sp_list = list(d["עלה"][:r_s[0]])
            he_list = list(d["לב"][:r_s[1]])
            di_list = list(d["יהלום"][:r_s[2]])
            cl_list = list(d["תלתן"][:r_s[3]])

            note_txt = ""
            if amt in (60, 120) and idx == 2:
                added_2x = []
                suit_lists = [sp_list, he_list, di_list, cl_list]
                for s_i in range(4):
                    for cand in min_2x[s_i]:
                        if cand not in suit_lists[s_i] and len(suit_lists[s_i]) > 1:
                            suit_lists[s_i][-1] = cand
                            added_2x.append(f"{SUIT_KEYS[s_i]} {cand}")
                            break
                if added_2x:
                    note_txt = "תוספת כיסוי רחב מהופעה מינימלית (2x): " + " • ".join(added_2x[:3])

            rav_by_amt[str(amt)].append({
                "id": idx,
                "direction": d["name"],
                "price": amt,
                "layout": "×".join(str(x) for x in r_s),
                "note": note_txt,
                "suits": {
                    "עלה": ", ".join(sp_list),
                    "לב": ", ".join(he_list),
                    "יהלום": ", ".join(di_list),
                    "תלתן": ", ".join(cl_list)
                }
            })

            # צ'אנס 3: טופס מלא של 4 סדרות, כשרק 3 הסדרות החזקות מסומנות והרביעית ריקה!
            c3_full_suits = {"עלה": "", "לב": "", "יהלום": "", "תלתן": ""}
            c3_counts_iter = iter(c_s)
            for s_i in range(4):
                s_name = SUIT_KEYS[s_i]
                if s_i in active_c3_suits:
                    cnt_take = next(c3_counts_iter, 1)
                    base_cands = list(d[s_name][:cnt_take])
                    if amt in (60, 120) and idx == 2 and min_2x[s_i] and len(base_cands) > 1:
                        for cand in min_2x[s_i]:
                            if cand not in base_cands:
                                base_cands[-1] = cand
                                break
                    c3_full_suits[s_name] = ", ".join(base_cands)
                else:
                    c3_full_suits[s_name] = ""

            c3_by_amt[str(amt)].append({
                "id": idx,
                "direction": d["name"],
                "price": amt,
                "layout": "×".join(str(x) for x in c_s) + " (טופס 4 מלא – סדרה 1 ריקה)",
                "note": note_txt or ("שילוב מוגבר" if amt == 120 else ""),
                "suits": c3_full_suits
            })

    return {
        "updated_at": st.get("updated_at") or _il_today_str(),
        "rav_by_amount": rav_by_amt,
        "c3_by_amount": c3_by_amt,
        "c2_pairs": st.get("c2_pairs", [])
    }
    
    # === VIP BLOCK 4 ===
@vip_bp.route("/api/vip-methods", methods=["POST"])
def get_vip_methods():
    payload = request.get_json(silent=True) or {}
    if str(payload.get("code", "")).strip() != VIP_ACCESS_CODE:
        return jsonify({"ok": False, "error": "קוד גישה שגוי"}), 403
    return jsonify({"ok": True, "amounts": VIP_AMOUNTS, "data": build_daily_vip()})

@vip_bp.route("/api/vip-admin-verify", methods=["POST"])
def verify_admin_code():
    payload = request.get_json(silent=True) or {}
    if str(payload.get("admin_code", "")).strip() != VIP_ADMIN_CODE:
        return jsonify({"ok": False, "error": "קוד גישה שגוי"}), 403
    return jsonify({"ok": True})

@vip_bp.route("/api/vip-admin-update", methods=["POST"])
def admin_update_vip():
    global VIP_STATE_CACHE
    payload = request.get_json(silent=True) or {}
    if str(payload.get("admin_code", "")).strip() != VIP_ADMIN_CODE:
        return jsonify({"ok": False, "error": "קוד ניהול מנהלת שגוי"}), 403
    tickets = parse_automat_tokens(str(payload.get("automats", "")).strip())
    if len(tickets) < 2:
        return jsonify({"ok": False, "error": "יש להזין לפחות 2 צירופים של 4 קלפים (לדוגמה: 1010JQ - QK810)"}), 400
    new_state = analyze_tickets_to_vip(tickets)
    VIP_STATE_CACHE = new_state
    try:
        with open(LOCAL_VIP_FILE, "w", encoding="utf-8") as f:
            json.dump(new_state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    saved_gh = _gh_save(GITHUB_VIP_PATH, new_state, f"Update daily VIP ({new_state['updated_at']})")
    return jsonify({"ok": True, "updated_at": new_state["updated_at"], "parsed_count": len(tickets), "saved_cloud": saved_gh, "amounts": VIP_AMOUNTS, "data": build_daily_vip()})
    
