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
        "high_repeat_3plus": [[], [], [], []],
        "low_repeat_1_2x": [[], [], [], []],
        "directions": [
            {"name": "כיוון א' – באנקרים מובילים במיקום (3–6+ פעמים) + צירוף חוזר", "עלה": ["10", "Q", "A", "K"], "לב": ["Q", "A", "10", "9"], "יהלום": ["Q", "10", "7", "9"], "תלתן": ["Q", "7", "10", "K"]},
            {"name": "כיוון ב' – כיוון הפוך משלים + באנקר משני + שיתוף 2x במיקום", "עלה": ["Q", "K", "9", "10"], "לב": ["A", "9", "J", "Q"], "יהלום": ["10", "7", "9", "Q"], "תלתן": ["7", "K", "8", "Q"]},
            {"name": "כיוון ג' – הצלבת עומק (באנקר מיקום + צירוף שלישי + 2x)", "עלה": ["10", "A", "8", "Q"], "לב": ["Q", "10", "K", "A"], "יהלום": ["Q", "A", "K", "10"], "תלתן": ["Q", "10", "A", "7"]},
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
    high_repeat_3plus = [[], [], [], []]
    low_repeat_2x = [[], [], [], []]

    for i in range(4):
        ordered = sorted(
            pos_counts[i].keys(),
            key=lambda c: (-pos_counts[i][c], ALL_CARDS.index(c) if c in ALL_CARDS else 99)
        )
        for c in ALL_CARDS:
            if c not in ordered:
                ordered.append(c)
        ranked_pos.append(ordered)

        # הבאנקרים החזקים במיקום (3, 4, 5, 6+ פעמים)
        strong = [c for c in ordered if pos_counts[i].get(c, 0) >= 3]
        if not strong:
            strong = ordered[:2]
        high_repeat_3plus[i] = strong

        # הרף התחתון המבוקש: קלפים שעלו פעמיים (2x) באותו מיקום
        exact_2x = [c for c in ordered if pos_counts[i].get(c, 0) == 2]
        if not exact_2x:
            exact_2x = [c for c in reversed(ordered) if pos_counts[i].get(c, 0) >= 2][:2]
        low_repeat_2x[i] = exact_2x

    top_full_combos = sorted(full_combo_counts.keys(), key=lambda k: (-full_combo_counts[k], k))
    top_pairs = sorted(pair_counts.keys(), key=lambda k: (-pair_counts[k], k[0], k[1]))
        dir1 = {"name": "כיוון א' (מוביל) – באנקרים מובילים במיקום (3–6+ פעמים) + צירוף חוזר"}
    for i, sk in enumerate(SUIT_KEYS):
        arr = []
        for c in high_repeat_3plus[i]:
            if c not in arr:
                arr.append(c)
        if top_full_combos and full_combo_counts[top_full_combos[0]] >= 2:
            if top_full_combos[0][i] not in arr:
                arr.append(top_full_combos[0][i])
        for c in ranked_pos[i]:
            if c not in arr:
                arr.append(c)
            if len(arr) == 4:
                break
        dir1[sk] = arr

    dir2 = {"name": "כיוון ב' (הפוך/משלים) – באנקר משני + סדר הפוך + שיתוף 2x במיקום"}
    for i, sk in enumerate(SUIT_KEYS):
        arr = []
        rev_strong = list(reversed(high_repeat_3plus[i]))
        for c in rev_strong:
            if c not in arr:
                arr.append(c)
        for r_card in low_repeat_2x[i]:
            if r_card not in arr:
                arr.append(r_card)
                break
        if len(top_full_combos) >= 2 and full_combo_counts[top_full_combos[1]] >= 2:
            if top_full_combos[1][i] not in arr:
                arr.append(top_full_combos[1][i])
        for c in reversed(ranked_pos[i]):
            if c not in arr:
                arr.append(c)
            if len(arr) == 4:
                break
        dir2[sk] = arr

    dir3 = {"name": "כיוון ג' (הצלבה מגוונת) – באנקרים + צירוף שלישי + חיזוק 2x"}
    for i, sk in enumerate(SUIT_KEYS):
        arr = []
        for c in high_repeat_3plus[i]:
            if c not in arr:
                arr.append(c)
        if len(low_repeat_2x[i]) >= 2 and low_repeat_2x[i][1] not in arr:
            arr.append(low_repeat_2x[i][1])
        elif low_repeat_2x[i] and low_repeat_2x[i][0] not in arr:
            arr.append(low_repeat_2x[i][0])
        if len(top_full_combos) >= 3 and top_full_combos[2][i] not in arr:
            arr.append(top_full_combos[2][i])
        for c in ranked_pos[i]:
            if c not in arr:
                arr.append(c)
            if len(arr) == 4:
                break
        dir3[sk] = arr

    dirs = [dir1, dir2, dir3]

    suit_labels = ["מיקום 1 (♠️ עלה)", "מיקום 2 (♥️ לב)", "מיקום 3 (♦️ יהלום)", "מיקום 4 (♣️ תלתן)"]
    c2_list = []
    for (i, j, c1, c2) in top_pairs[:4]:
        cnt = pair_counts[(i, j, c1, c2)]
        tag = f"חזרה חזקה במיקום ({cnt}x)" if cnt >= 3 else ("חזרה מינימלית (2x)" if cnt == 2 else "הופעה בודדת (1x)")
        c2_list.append({
            "id": len(c2_list) + 1,
            "title": f"צמד #{len(c2_list) + 1} ({tag})",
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
        "high_repeat_3plus": high_repeat_3plus,
        "low_repeat_1_2x": low_repeat_2x,
        "min_repeat_2x": low_repeat_2x,
        "directions": dirs,
        "c2_pairs": c2_list
    }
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
    low_2x_saved = st.get("low_repeat_1_2x") or st.get("min_repeat_2x") or [[], [], [], []]
    pos_counts = st.get("pos_counts") or [{}, {}, {}, {}]
    ranked_pos = st.get("ranked_pos") or [ALL_CARDS[:], ALL_CARDS[:], ALL_CARDS[:], ALL_CARDS[:]]

    bankers_by_pos = []
    for i in range(4):
        top_b = [c for c in ranked_pos[i] if pos_counts[i].get(c, 0) >= 3]
        if not top_b:
            top_b = ranked_pos[i][:2]
        bankers_by_pos.append(top_b)

    least_2x_by_pos = []
    for i in range(4):
        exact_2x = [c for c in ranked_pos[i] if pos_counts[i].get(c, 0) == 2]
        if not exact_2x:
            exact_2x = [c for c in reversed(ranked_pos[i]) if pos_counts[i].get(c, 0) >= 2][:2]
        if not exact_2x:
            exact_2x = [c for c in low_2x_saved[i] if pos_counts[i].get(c, 0) >= 2]
        least_2x_by_pos.append(exact_2x)

    suit_scores = [sum(pos_counts[i].values()) if pos_counts[i] else (10 - i) for i in range(4)]
    top_card_scores = [max(pos_counts[i].values()) if pos_counts[i] else (10 - i) for i in range(4)]
    ranked_suits_idx = sorted(range(4), key=lambda i: (-top_card_scores[i], -suit_scores[i], i))

    def _fill_with_bankers_and_2x(base_list, target_len, suit_idx, method_idx, reverse_order=False):
        res = []
        banker_pool = list(reversed(bankers_by_pos[suit_idx])) if reverse_order else list(bankers_by_pos[suit_idx])
        for b_card in banker_pool:
            if b_card not in res:
                res.append(b_card)
            if len(res) == target_len:
                return res[:target_len]

        dir_pool = list(reversed(base_list)) if reverse_order else list(base_list)
        for c in dir_pool:
            if c not in res:
                res.append(c)
            if len(res) == target_len:
                break

        if target_len >= 3 and least_2x_by_pos[suit_idx]:
            pool_2x = least_2x_by_pos[suit_idx]
            shifted_2x = pool_2x[(method_idx - 1) % len(pool_2x):] + pool_2x[:(method_idx - 1) % len(pool_2x)]
            for cand in shifted_2x:
                if cand not in res and cand not in bankers_by_pos[suit_idx]:
                    res[-1] = cand
                    break

        fallback_pool = list(reversed(ranked_pos[suit_idx])) if reverse_order else ranked_pos[suit_idx]
        for fb in fallback_pool:
            if len(res) >= target_len:
                break
            if fb not in res:
                res.append(fb)
        return res[:target_len]

    rav_by_amt, c3_by_amt = {}, {}
    for amt in VIP_AMOUNTS:
        r_base = list(RAV_SHAPES[amt])
        c_base = list(C3_SHAPES[amt])
        rav_by_amt[str(amt)], c3_by_amt[str(amt)] = [], []
        active_dirs = dirs[:2] if amt in (60, 120) else dirs[:3]

        for idx, d in enumerate(active_dirs, 1):
            r_s = r_base[:]
            if idx == 2:
                r_s = list(reversed(r_base))
            elif idx == 3:
                r_s = r_base[1:] + r_base[:1]

            is_reverse_dir = (idx == 2)
            suit_lists = []
            banker_summary = []
            added_2x_notes = []

            for s_i in range(4):
                s_name = SUIT_KEYS[s_i]
                filled = _fill_with_bankers_and_2x(d[s_name], r_s[s_i], s_i, idx, reverse_order=is_reverse_dir)
                suit_lists.append(filled)

                lead_card = filled[0]
                lead_cnt = pos_counts[s_i].get(lead_card, 0)
                if lead_cnt >= 3:
                    banker_summary.append(f"{s_name} {lead_card} ({lead_cnt}x)")

                if r_s[s_i] >= 3 and pos_counts[s_i].get(filled[-1], 0) == 2:
                    added_2x_notes.append(f"{s_name} {filled[-1]} (2x)")

            dir_badge = "כיוון א' (מוביל)" if idx == 1 else ("כיוון ב' (הפוך/משלים)" if idx == 2 else "כיוון ג' (הצלבה)")
            note_txt = f"{dir_badge}"
            if banker_summary:
                note_txt += " • באנקרים במיקום: " + ", ".join(banker_summary[:3])
            if added_2x_notes:
                note_txt += " | שיתוף 2x: " + ", ".join(added_2x_notes[:2])

            rav_by_amt[str(amt)].append({
                "id": idx,
                "direction": d["name"],
                "price": amt,
                "layout": "×".join(str(x) for x in r_s),
                "note": note_txt,
                "suits": {
                    "עלה": ", ".join(suit_lists[0]),
                    "לב": ", ".join(suit_lists[1]),
                    "יהלום": ", ".join(suit_lists[2]),
                    "תלתן": ", ".join(suit_lists[3])
                }
            })

            c_s = list(reversed(c_base)) if idx == 2 else (c_base[1:] + c_base[:1] if idx == 3 else c_base[:])
            active_c3_suits = set(ranked_suits_idx[1:4]) if idx == 2 else set(ranked_suits_idx[:3])

            c3_full_suits = {"עלה": "", "לב": "", "יהלום": "", "תלתן": ""}
            c3_counts_iter = iter(c_s)
            for s_i in range(4):
                s_name = SUIT_KEYS[s_i]
                if s_i in active_c3_suits:
                    cnt_take = next(c3_counts_iter, 1)
                    filled_c3 = _fill_with_bankers_and_2x(d[s_name], cnt_take, s_i, idx, reverse_order=is_reverse_dir)
                    c3_full_suits[s_name] = ", ".join(filled_c3)

            c3_by_amt[str(amt)].append({
                "id": idx,
                "direction": d["name"],
                "price": amt,
                "layout": "×".join(str(x) for x in c_s) + " (טופס 4 מלא – סדרה 1 ריקה)",
                "note": note_txt,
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
    
