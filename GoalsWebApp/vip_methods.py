# === BLOCK 1 ===
import os, re, json, base64, requests
from datetime import datetime, timedelta, timezone
from itertools import combinations, permutations
from flask import Blueprint, jsonify, request

vip_bp = Blueprint("vip_bp", __name__)
VIP_ACCESS_CODE = os.environ.get("VIP_ACCESS_CODE", "909011")
VIP_ADMIN_CODE = os.environ.get("VIP_ADMIN_CODE", "5010")
VIP_AMOUNTS = [30, 45, 60, 120]
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "efratlavie/mabul-shearim").strip()
GITHUB_VIP_PATH = "vip_daily_data.json"
LOCAL_VIP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vip_daily_data.json")

RAV_SHAPES = {30: (3, 2, 1, 1), 45: (3, 3, 1, 1), 60: (3, 2, 2, 1), 120: (4, 3, 2, 1)}
C3_SHAPES = {30: (3, 2, 1), 45: (3, 3, 1), 60: (4, 3, 1), 120: (6, 4, 1)}
C3_FIXED_EMPTY_SUIT = None
METHODS_PER_AMOUNT = {30: 3, 45: 3, 60: 2, 120: 2}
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
            {"name": "כיוון א' (מוביל) – באנקרים מובילים במיקום (3+ פעמים) + צירוף חוזר", "עלה": ["10", "Q", "A", "K"], "לב": ["Q", "A", "10", "9"], "יהלום": ["Q", "10", "7", "9"], "תלתן": ["Q", "7", "10", "K"]},
            {"name": "כיוון ב' (הפוך/משלים) – באנקר משני + סדר הפוך + שיתוף 2x במיקום", "עלה": ["Q", "K", "9", "10"], "לב": ["A", "9", "J", "Q"], "יהלום": ["10", "7", "9", "Q"], "תלתן": ["7", "K", "8", "Q"]},
            {"name": "כיוון ג' (הצלבה מגוונת) – באנקרים + צירוף שלישי + חיזוק 2x", "עלה": ["10", "A", "8", "Q"], "לב": ["Q", "10", "K", "A"], "יהלום": ["Q", "A", "K", "10"], "תלתן": ["Q", "10", "A", "7"]},
        ],
        "c2_pairs": [
            {"id": 1, "title": "צמד #1 (הכי חוזר באוטומטים)", "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)", "suits": {"עלה": "10", "לב": "Q"}},
            {"id": 2, "title": "צמד #2 (רצף מוביל חזק)", "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)", "suits": {"עלה": "10", "לב": "A"}},
            {"id": 3, "title": "צמד #3 (צמד סיום חוזר)", "positions": "מיקום 3 (♦️ יהלום) + מיקום 4 (♣️ תלתן)", "suits": {"יהלום": "Q", "תלתן": "7"}},
        ],
    }
    # === BLOCK 2 ===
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

# === VIP automat analysis: position-specific statistics ===
def parse_automat_tokens(raw_text):
    # Accept compact tickets (AKQJ), spaced cards (A K Q J), or comma/dash/newline
    # separated input. Do not silently drop an invalid or incomplete ticket.
    tickets, pending = [], []
    for token in re.split(r"[\s,\-–—;/|]+", raw_text.upper().strip()):
        if not token:
            continue
        if not re.fullmatch(r"(?:10|[789JQKA])+", token):
            raise ValueError("נמצא ערך שאינו קלף תקין. יש להזין 7, 8, 9, 10, J, Q, K או A בלבד.")
        cards = re.findall(r"10|[789JQKA]", token)
        # Keep explicit compact-ticket boundaries, to detect a missing card.
        if len(cards) >= 4 and pending:
            raise ValueError("נמצא אוטומט חלקי. בכל אוטומט חייבים להיות ארבעה קלפים.")
        pending.extend(cards)
        while len(pending) >= 4:
            tickets.append(pending[:4])
            pending = pending[4:]
    if pending:
        raise ValueError("נמצא אוטומט חלקי. בכל אוטומט חייבים להיות ארבעה קלפים.")
    return tickets


def _ranked_cards(counts):
    # Ties remain deterministic. Zero appearances are always last.
    return sorted(ALL_CARDS, key=lambda c: (-counts.get(c, 0), ALL_CARDS.index(c)))


def analyze_tickets_to_vip(tickets):
    pos_counts = [{}, {}, {}, {}]
    pair_counts = {}
    full_combo_counts = {}
    for t in tickets:
        if len(t) != 4 or any(c not in ALL_CARDS for c in t):
            raise ValueError("בכל אוטומט חייבים להיות ארבעה קלפים תקינים.")
        for i, c in enumerate(t):
            pos_counts[i][c] = pos_counts[i].get(c, 0) + 1
        full_combo_counts[tuple(t)] = full_combo_counts.get(tuple(t), 0) + 1
        for i, j in combinations(range(4), 2):
            key = (i, j, t[i], t[j])
            pair_counts[key] = pair_counts.get(key, 0) + 1

    ranked_pos = [_ranked_cards(counts) for counts in pos_counts]
    high = [[c for c in ranked_pos[i] if pos_counts[i].get(c, 0) >= 3] for i in range(4)]
    cold = [[c for c in ranked_pos[i] if 1 <= pos_counts[i].get(c, 0) <= 2] for i in range(4)]
    exact_2x = [[c for c in ranked_pos[i] if pos_counts[i].get(c, 0) == 2] for i in range(4)]
    # Preserve the existing Chance-2 pair ordering and API format.
    top_pairs = sorted(pair_counts, key=lambda k: (-pair_counts[k], k[0], k[1]))
    suit_labels = ["מיקום 1 (♠️ עלה)", "מיקום 2 (♥️ לב)", "מיקום 3 (♦️ יהלום)", "מיקום 4 (♣️ תלתן)"]
    c2_list = []
    for i, j, c1, c2 in top_pairs[:4]:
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
        c2_list.append({"id": n + 1, "title": f"צמד #{n + 1} (מוביל לפי מיקום)",
                        "positions": "מיקום 1 (♠️ עלה) + מיקום 2 (♥️ לב)",
                        "suits": {"עלה": ranked_pos[0][n % 3], "לב": ranked_pos[1][n % 3]}})

    # Keep legacy keys so existing stored data and integrations stay compatible.
    profiles = _daily_profiles(pos_counts, pair_counts)
    dirs = [
        {"name": profile["name"], **{s: profile["ranked"][i][:] for i, s in enumerate(SUIT_KEYS)}}
        for profile in profiles
    ]
    return {
        "updated_at": _il_today_str(),
        "tickets_count": len(tickets),
        "pos_counts": pos_counts,
        "ranked_pos": ranked_pos,
        "high_repeat_3plus": high,
        "low_repeat_1_2x": cold,
        "min_repeat_2x": exact_2x,
        "directions": dirs,
        "c2_pairs": c2_list,
        "pair_counts": [[i, j, a, b, n] for (i, j, a, b), n in pair_counts.items()],
        "full_combo_counts": [[*cards, n] for cards, n in full_combo_counts.items()],
    }


DIRECTION_NAMES = (
    "כיוון א' – הצירוף היומי המוביל במיקומים המקוריים",
    "כיוון ב' – הצירוף היומי המשלים במיקומים המקוריים",
    "שילוב כיוונים א' וב'",
)


def _normalize_counts(st):
    original = st.get("pos_counts") or []
    return [
        {c: n for c, n in (original[i].items() if i < len(original) and isinstance(original[i], dict) else [])
         if c in ALL_CARDS and isinstance(n, int) and n > 0}
        for i in range(4)
    ]


def _read_pair_stats(st):
    result = {}
    for row in st.get("pair_counts") or []:
        if isinstance(row, list) and len(row) == 5:
            i, j, a, b, n = row
            if isinstance(i, int) and isinstance(j, int) and 0 <= i < j < 4 and a in ALL_CARDS and b in ALL_CARDS and isinstance(n, int) and n > 0:
                result[(i, j, a, b)] = n
    # Older saved states have only their top real pairs. Use these measured
    # counts until the next admin update supplies the complete pair table.
    if not result:
        for item in st.get("c2_pairs") or []:
            suits = item.get("suits", {})
            if not isinstance(suits, dict) or len(suits) != 2 or any(s not in SUIT_KEYS for s in suits):
                continue
            m = re.search(r"(\d+)x", str(item.get("title", "")))
            if not m:
                continue
            i, j = sorted(SUIT_KEYS.index(s) for s in suits)
            a, b = suits[SUIT_KEYS[i]], suits[SUIT_KEYS[j]]
            if a in ALL_CARDS and b in ALL_CARDS and int(m.group(1)) > 0:
                result[(i, j, a, b)] = int(m.group(1))
    return result


def _pair_support(pair_counts, i, card, anchors):
    return sum(
        pair_counts.get((i, j, card, other) if i < j else (j, i, other, card), 0)
        for j, other in anchors.items() if i != j
    )


def _daily_profile(pair, counts, pairs, name):
    core = {} if pair is None else {pair[0]: pair[2], pair[1]: pair[3]}
    anchor = dict(core)
    # The recurring pair is fixed to its exact suits. In the remaining suits
    # pick the local highest-frequency card; use co-occurrence only for ties.
    for i in range(4):
        if i not in core:
            anchor[i] = min(counts[i], key=lambda c: (-counts[i][c], -_pair_support(pairs, i, c, core), ALL_CARDS.index(c)))
    ordered = []
    cold = []
    for i in range(4):
        lead = anchor[i]
        ranked = [lead] + sorted((c for c in counts[i] if c != lead),
                                 key=lambda c: (-counts[i][c], -_pair_support(pairs, i, c, anchor), ALL_CARDS.index(c)))
        ordered.append(ranked)
        peak = max(counts[i].values())
        observed_nonprimary = [c for c in ranked[1:] if counts[i][c] < peak]
        rare = [c for c in observed_nonprimary if counts[i][c] <= 2]
        if not rare and observed_nonprimary:
            minimum = min(counts[i][c] for c in observed_nonprimary)
            rare = [c for c in observed_nonprimary if counts[i][c] == minimum]
        cold.append(sorted(rare, key=lambda c: (counts[i][c], -_pair_support(pairs, i, c, anchor), ALL_CARDS.index(c))))
    return {"name": name, "core": core, "pair": pair, "pair_count": pairs.get(pair, 0), "anchor": anchor, "ranked": ordered, "cold": cold}


def _daily_profiles(counts, pairs):
    # Compare actual joint occurrences first (same two cards in the same two
    # positions), not reversed rankings or artificially constructed pairs.
    valid = [p for p, n in pairs.items() if n > 0 and counts[p[0]].get(p[2], 0) >= n and counts[p[1]].get(p[3], 0) >= n]
    valid.sort(key=lambda p: (-pairs[p], -(counts[p[0]][p[2]] + counts[p[1]][p[3]]),
                              p[0], p[1], ALL_CARDS.index(p[2]), ALL_CARDS.index(p[3])))
    pair_a = valid[0] if valid else None
    a = _daily_profile(pair_a, counts, pairs, DIRECTION_NAMES[0])
    alternatives = [p for p in valid if p != pair_a]
    # Prefer an actual recurring alternative that changes at least one of the
    # four daily anchor cards; otherwise use the next measured pair.
    different = [p for p in alternatives if a["anchor"][p[0]] != p[2] or a["anchor"][p[1]] != p[3]]
    repeated_different = [p for p in different if pairs[p] >= 2]
    repeated = [p for p in alternatives if pairs[p] >= 2]
    second = repeated_different or repeated or different or alternatives
    pair_b = second[0] if second else pair_a
    b = _daily_profile(pair_b, counts, pairs, DIRECTION_NAMES[1])
    return [a, b]


def _public_profile(profile, counts):
    return {"direction": profile["name"],
            "repeated_pair": {SUIT_KEYS[i]: c for i, c in profile["core"].items()},
            "pair_count": profile["pair_count"],
            "primary_cards": {SUIT_KEYS[i]: c for i, c in profile["anchor"].items()},
            "cold_by_position": {s: {c: counts[i][c] for c in profile["cold"][i]} for i, s in enumerate(SUIT_KEYS)}}


def _layouts_for(mode, amount, counts, profile, alternate=None):
    base = RAV_SHAPES[amount] if mode == "rav" else C3_SHAPES[amount] + (0,)
    # Never invent a card that was not in the pasted automats.
    options = {shape for shape in permutations(base) if all(size <= len(counts[i]) for i, size in enumerate(shape))}
    if mode == "c3" and C3_FIXED_EMPTY_SUIT is not None:
        options = {shape for shape in options if shape[C3_FIXED_EMPTY_SUIT] == 0}
    core = profile["core"]
    def score(shape):
        fixed = [i for i, size in enumerate(shape) if size == 1]
        active = [i for i, size in enumerate(shape) if size]
        rare_count = min((counts[i][c] for i, size in enumerate(shape) if size >= 2 for c in profile["cold"][i]), default=999)
        alt_coverage = 0 if alternate is None else sum(
            shape[i] >= 2 and profile["anchor"][i] != c for i, c in alternate["core"].items()
        )
        # Protect the recurring combination and turn its strongest positions
        # into actual singleton bankers whenever the price pattern allows it.
        return (-sum(i in core for i in active), -sum(i in core for i in fixed),
                rare_count > 2, rare_count, -alt_coverage, -sum(counts[i][profile["anchor"][i]] for i in fixed),
                -sum(counts[i][profile["anchor"][i]] for i in active), shape)
    return sorted(options, key=score)


def _make_method(shape, counts, pairs, profile, mode, amount, idx, direction_idx, used_cold, alternate=None):
    anchors = profile["anchor"]
    picked = [[] for _ in range(4)]
    possible_cold = []
    protected_alt = {}
    for i, size in enumerate(shape):
        if not size:
            continue
        lead = anchors[i]
        ranked = profile["ranked"][i][1:]
        # In the third (blended) method, include a genuine companion from the
        # second daily direction if it differs and there is reinforcement room.
        if alternate is not None and i in alternate["core"]:
            other = alternate["core"][i]
            if other != lead and other in ranked:
                ranked = [other] + [c for c in ranked if c != other]
                if size >= 2:
                    protected_alt[i] = other
        picked[i] = [lead] + ranked[:size - 1]
        if size >= 2:
            possible_cold.extend((i, c) for c in profile["cold"][i])
    designated_cold = None
    if possible_cold:
        def replacement(i, c):
            if c in picked[i]:
                return None
            # Prefer replacing a regular reinforcement, not a core card from B.
            indices = [j for j in range(1, len(picked[i])) if picked[i][j] != protected_alt.get(i)]
            return indices[-1] if indices else len(picked[i]) - 1
        def cold_score(item):
            i, c = item
            replace = replacement(i, c)
            loses_alt = replace is not None and picked[i][replace] == protected_alt.get(i)
            return (counts[i][c] > 2, loses_alt, counts[i][c], item in used_cold,
                    -_pair_support(pairs, i, c, profile["core"]), i, ALL_CARDS.index(c))
        i, c = min(possible_cold, key=cold_score)
        replace = replacement(i, c)
        if replace is not None:
            picked[i][replace] = c  # never replace a banker or the direction anchor
        designated_cold = (i, c)

    suits = {s: ", ".join(picked[i]) for i, s in enumerate(SUIT_KEYS)}
    selected_counts = {s: {c: counts[i][c] for c in picked[i]} for i, s in enumerate(SUIT_KEYS)}
    bankers = {s: picked[i][0] for i, s in enumerate(SUIT_KEYS) if shape[i] == 1}
    primary_cards = {SUIT_KEYS[i]: anchors[i] for i in range(4) if shape[i]}
    cold_cards = {SUIT_KEYS[i]: [c for c in picked[i][1:] if c in profile["cold"][i]]
                  for i in range(4) if any(c in profile["cold"][i] for c in picked[i][1:])}
    note = DIRECTION_NAMES[direction_idx - 1]
    if profile["core"]:
        note += " • צירוף יומי: " + ", ".join(f"{SUIT_KEYS[i]} {c}" for i, c in profile["core"].items() if shape[i])
        if all(shape[i] for i in profile["core"]):
            note += f" ({profile['pair_count']}x יחד באוטומטים)"
    if bankers:
        note += " • באנקרים: " + ", ".join(f"{s} {c} ({selected_counts[s][c]}x)" for s, c in bankers.items())
    if designated_cold:
        ci, cc = designated_cold
        note += f" | חיזוק קר: {SUIT_KEYS[ci]} {cc} ({counts[ci][cc]}x)"
    else:
        note += " | אין קלף קר מובחן מתאים בפריסה זו"
    layout = "×".join(str(n) for n in shape if n)
    if mode == "c3":
        layout += " (טופס 4 מלא – סדרה 1 ריקה)"
    return {"id": idx, "direction": DIRECTION_NAMES[direction_idx - 1], "price": amount, "layout": layout,
            "note": note, "suits": suits, "bankers": bankers, "primary_cards": primary_cards,
            "selected_counts": selected_counts, "cold_cards": cold_cards,
            "daily_pair": {SUIT_KEYS[i]: c for i, c in profile["core"].items()},
            "daily_pair_count": profile["pair_count"]}, designated_cold


def _build_amount_methods(mode, amount, counts, pairs, profiles):
    # Exactly two daily directions are derived once from the automat data.
    # The optional third slip is a blend, not a third independent analysis.
    a, b = profiles
    plan = [(a, None), (b, None)]
    if METHODS_PER_AMOUNT[amount] == 3:
        plan.append((a, b))
    result, fingerprints, used_cold = [], set(), set()
    for direction_idx, (profile, alt) in enumerate(plan, 1):
        layouts = _layouts_for(mode, amount, counts, profile, alt)
        for shape in layouts:
            slip, designated = _make_method(shape, counts, pairs, profile, mode, amount, len(result) + 1, direction_idx, used_cold, alt)
            fingerprint = tuple(tuple(sorted(slip["selected_counts"][s])) for s in SUIT_KEYS)
            if fingerprint in fingerprints:
                continue
            fingerprints.add(fingerprint)
            if designated:
                used_cold.add(designated)
            result.append(slip)
            break
    return result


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
    counts = _normalize_counts(st)
    pairs = _read_pair_stats(st)
    if not all(counts):
        # No actual automats: don't present invented historical frequencies.
        return {"updated_at": st.get("updated_at") or _il_today_str(), "rav_by_amount": {}, "c3_by_amount": {},
                "c2_pairs": st.get("c2_pairs", []), "tickets_count": 0, "analysis_version": 2}
    profiles = _daily_profiles(counts, pairs)
    rav_by_amt, c3_by_amt = {}, {}
    for amt in VIP_AMOUNTS:
        rav_by_amt[str(amt)] = _build_amount_methods("rav", amt, counts, pairs, profiles)
        c3_by_amt[str(amt)] = _build_amount_methods("c3", amt, counts, pairs, profiles)
    return {"updated_at": st.get("updated_at") or _il_today_str(), "rav_by_amount": rav_by_amt,
            "c3_by_amount": c3_by_amt, "c2_pairs": st.get("c2_pairs", []),
            "daily_directions": [_public_profile(profile, counts) for profile in profiles],
            "tickets_count": st.get("tickets_count", sum(counts[0].values())), "analysis_version": 3}

from vip_subs_manager import register_vip_subs_routes
register_vip_subs_routes(vip_bp, build_daily_vip)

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
    try:
        tickets = parse_automat_tokens(str(payload.get("automats", "")).strip())
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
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
    
