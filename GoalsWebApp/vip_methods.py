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
C3_SHAPES = {30: (3, 2, 1), 45: (3, 3, 1), 60: (3, 2, 2), 120: (4, 3, 2)}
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
            {"name": "כיוון א' – העוגנים החזקים + צירוף חוזר מוביל", "עלה": ["10", "Q", "A", "K"], "לב": ["Q", "A", "10", "9"], "יהלום": ["Q", "10", "7", "9"], "תלתן": ["Q", "7", "10", "K"]},
            {"name": "כיוון ב' – צירופים חוזרים + חיזוק קלף מפתיע (2x במיקום)", "עלה": ["K", "9", "J", "8"], "לב": ["10", "J", "8", "7"], "יהלום": ["8", "K", "J", "A"], "תלתן": ["A", "8", "J", "9"]},
            {"name": "כיוון ג' – פריסת עומק של מובילי ביניים + חיזוק 2x", "עלה": ["9", "A", "7", "K"], "לב": ["9", "8", "K", "7"], "יהלום": ["9", "A", "8", "K"], "תלתן": ["9", "10", "8", "J"]},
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
def _pick_distinct(primary_list, fallback_list, exclude_set, count=4):
    res = []
    for c in primary_list:
        if c not in exclude_set and c not in res:
            res.append(c)
        if len(res) == count:
            return res
    for c in fallback_list:
        if c not in res:
            res.append(c)
        if len(res) == count:
            return res
    return res[:count]

def analyze_tickets_to_vip(tickets):
    pos_counts = [{}, {}, {}, {}]
    pair_counts = {}
    full_combo_counts = {}

    for t in tickets:
        for i in range(4):
            pos_counts[i][t[i]] = pos_counts[i].get(t[i], 0) + 1
        full_combo_counts[tuple(t)] = full_combo_counts.get(tuple(t), 0) + 1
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

    top_full_combos = sorted(full_combo_counts.keys(), key=lambda k: (-full_combo_counts[k], k))
    top_pairs = sorted(pair_counts.keys(), key=lambda k: (-pair_counts[k], k[0], k[1]))

    dir1 = {"name": "כיוון א' – העוגנים החזקים + צירוף חוזר מוביל"}
    for i, sk in enumerate(SUIT_KEYS):
        base_a = []
        if top_full_combos and full_combo_counts[top_full_combos[0]] >= 2:
            base_a.append(top_full_combos[0][i])
        for c in ranked_pos[i]:
            if c not in base_a:
                base_a.append(c)
            if len(base_a) == 4:
                break
        dir1[sk] = base_a

    dir2 = {"name": "כיוון ב' – צירופים חוזרים + חיזוק קלף שעלה פעמיים במיקום (2x)"}
    for i, sk in enumerate(SUIT_KEYS):
        used_in_a = set(dir1[sk][:2])
        cand_b = []
        if len(top_full_combos) >= 2 and full_combo_counts[top_full_combos[1]] >= 2:
            c_alt = top_full_combos[1][i]
            if c_alt not in cand_b:
                cand_b.append(c_alt)
        for r2 in min_repeat_2x[i]:
            if r2 not in cand_b:
                cand_b.append(r2)
                break
        dir2[sk] = _pick_distinct(cand_b + ranked_pos[i][1:], ranked_pos[i], used_in_a, 4)

    dir3 = {"name": "כיוון ג' – פריסת עומק מגוונת + חיזוק חזרה מינימלית (2x)"}
    for i, sk in enumerate(SUIT_KEYS):
        used_in_ab = {dir1[sk][0], dir2[sk][0]}
        cand_c = []
        if len(min_repeat_2x[i]) >= 2:
            cand_c.append(min_repeat_2x[i][1])
        elif min_repeat_2x[i]:
            cand_c.append(min_repeat_2x[i][0])
        deep_pool = ranked_pos[i][2:] + ranked_pos[i][:2]
        dir3[sk] = _pick_distinct(cand_c + deep_pool, ranked_pos[i], used_in_ab, 4)

    dirs = [dir1, dir2, dir3]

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
    # === VIP BLOCK 3 & 4 ===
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

    suit_scores = [sum(pos_counts[i].values()) if pos_counts[i] else (10 - i) for i in range(4)]
    top_card_scores = [max(pos_counts[i].values()) if pos_counts[i] else (10 - i) for i in range(4)]
    ranked_suits_idx = sorted(range(4), key=lambda i: (-top_card_scores[i], -suit_scores[i], i))
    active_c3_suits = set(ranked_suits_idx[:3])

    rav_by_amt, c3_by_amt = {}, {}
    for amt in VIP_AMOUNTS:
        r_base = list(RAV_SHAPES[amt])
        c_base = list(C3_SHAPES[amt])
        rav_by_amt[str(amt)], c3_by_amt[str(amt)] = [], []
        active_dirs = dirs[:2] if amt in (60, 120) else dirs[:3]

        for idx, d in enumerate(active_dirs, 1):
            r_s = r_base[:]
            for _ in range(idx - 1):
                r_s.append(r_s.pop(0))

            sp_list = list(d["עלה"][:r_s[0]])
            he_list = list(d["לב"][:r_s[1]])
            di_list = list(d["יהלום"][:r_s[2]])
            cl_list = list(d["תלתן"][:r_s[3]])

            note_txt = ""
            if idx >= 2:
                added_2x = []
                suit_lists = [sp_list, he_list, di_list, cl_list]
                for s_i in range(4):
                    for cand in min_2x[s_i]:
                        if cand not in suit_lists[s_i] and len(suit_lists[s_i]) > 1:
                            suit_lists[s_i][-1] = cand
                            added_2x.append(f"{SUIT_KEYS[s_i]} {cand}")
                            break
                if added_2x:
                    note_txt = "חיזוק קלף שעלה פעמיים במיקום (2x): " + " • ".join(added_2x[:3])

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

            c_s = c_base[:]
            for _ in range(idx - 1):
                c_s.append(c_s.pop(0))

            c3_full_suits = {"עלה": "", "לב": "", "יהלום": "", "תלתן": ""}
            c3_counts_iter = iter(c_s)
            for s_i in range(4):
                s_name = SUIT_KEYS[s_i]
                if s_i in active_c3_suits:
                    cnt_take = next(c3_counts_iter, 1)
                    base_cands = list(d[s_name][:cnt_take])
                    if idx >= 2 and min_2x[s_i] and len(base_cands) > 1:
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
                "note": note_txt or ("שילוב 24 צירופים מוגבר" if amt == 120 else ""),
                "suits": c3_full_suits
            })

    return {
        "updated_at": st.get("updated_at") or _il_today_str(),
        "rav_by_amount": rav_by_amt,
        "c3_by_amount": c3_by_amt,
        "c2_pairs": st.get("c2_pairs", [])
    }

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
    
