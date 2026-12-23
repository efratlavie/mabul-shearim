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
    "כיוון א' – הקלפים החמים ביותר בכל מיקום",
    "כיוון ב' – חמים חלופיים לפי אותו מיקום",
    "שילוב כיוונים א' וב' לפי שכיחות במיקום",
)
HOT_MIN = 3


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
    # Older saved states have only their top real pairs. Use the measured
    # counts that are available; an update supplies the complete pair table.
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


def _adjacent_stats(counts, pairs):
    # Only adjacent original positions, and only genuine repeated pairs.
    # Nonadjacent pairs remain available to the existing Chance 2 category.
    return {
        (i, j, a, b): n for (i, j, a, b), n in pairs.items()
        if j == i + 1 and n >= HOT_MIN and counts[i].get(a, 0) >= n and counts[j].get(b, 0) >= n
    }


def _adjacent_support(pairs, i, card, anchors):
    return sum(
        pairs.get((i, j, card, other) if i < j else (j, i, other, card), 0)
        for j, other in anchors.items() if abs(i - j) == 1
    )


def _hot_rank(counts, adjacent, position, anchors):
    # Positional count is ALWAYS the primary sort key. A repeated neighbor
    # only breaks a tie; it never makes a lower-count card become hotter.
    return sorted(counts[position], key=lambda c: (
        -counts[position][c], -_adjacent_support(adjacent, position, c, anchors), ALL_CARDS.index(c)
    ))


def _profile(name, anchors, counts, adjacent):
    ranked, cold, relative = [], [], []
    for i in range(4):
        lead = anchors[i]
        order = [lead] + [c for c in _hot_rank(counts, adjacent, i, anchors) if c != lead]
        ranked.append(order)
        # 1 and 2 observations are the real cold class. 3+ is always hot.
        rare = [c for c in order[1:] if 1 <= counts[i][c] < HOT_MIN]
        cold.append(sorted(rare, key=lambda c: (counts[i][c], -_adjacent_support(adjacent, i, c, anchors), ALL_CARDS.index(c))))
        lower = [c for c in order[1:] if counts[i][c] < max(counts[i].values())]
        least = min((counts[i][c] for c in lower), default=None)
        relative.append([c for c in lower if counts[i][c] == least])
    return {"name": name, "anchor": anchors, "ranked": ranked, "cold": cold, "relative": relative}


def _daily_profiles(counts, pairs):
    adjacent = _adjacent_stats(counts, pairs)
    # Direction A: actual highest individual count in each of the four rows.
    a = {i: _ranked_cards(counts[i])[0] for i in range(4)}
    for i in range(4):
        a[i] = _hot_rank(counts, adjacent, i, a)[0]
    # Direction B: the next observed hot card (3+), independently in each
    # row. Where no alternative hot card exists, retain A's leader.
    b = dict(a)
    for i in range(4):
        alternatives = [c for c in _hot_rank(counts, adjacent, i, b) if c != a[i] and counts[i][c] >= HOT_MIN]
        if alternatives:
            b[i] = alternatives[0]
    return [_profile(DIRECTION_NAMES[0], a, counts, adjacent),
            _profile(DIRECTION_NAMES[1], b, counts, adjacent)]


def _blended_profile(profiles, counts, adjacent):
    a, b = profiles
    anchors = dict(a["anchor"])
    alternatives = [i for i in range(4) if a["anchor"][i] != b["anchor"][i]]
    # Keep most of the leading direction; introduce one or two independently
    # hot alternatives with the smallest frequency loss.
    alternatives.sort(key=lambda i: (counts[i][a["anchor"][i]] - counts[i][b["anchor"][i]], i))
    for i in alternatives[:max(1, len(alternatives) // 2)]:
        anchors[i] = b["anchor"][i]
    return _profile(DIRECTION_NAMES[2], anchors, counts, adjacent)


def _best_present_pair(picked, adjacent):
    found = [(p, n) for p, n in adjacent.items() if p[2] in picked[p[0]] and p[3] in picked[p[1]]]
    return min(found, key=lambda entry: (-entry[1], entry[0][0], ALL_CARDS.index(entry[0][2]), ALL_CARDS.index(entry[0][3]))) if found else (None, 0)


def _public_profile(profile, counts, adjacent):
    # Keep the existing HTML's optional pair summary compatible. This pair is
    # only reported when the two independently ranked primary cards are both
    # an actual frequent adjacent pair; it does not determine the anchors.
    rows = [[profile["anchor"][i]] for i in range(4)]
    p, n = _best_present_pair(rows, adjacent)
    return {"direction": profile["name"],
            "repeated_pair": {} if p is None else {SUIT_KEYS[p[0]]: p[2], SUIT_KEYS[p[1]]: p[3]},
            "pair_count": n,
            "primary_cards": {SUIT_KEYS[i]: c for i, c in profile["anchor"].items()},
            "primary_counts": {SUIT_KEYS[i]: counts[i][c] for i, c in profile["anchor"].items()},
            "hot_by_position": {s: {c: counts[i][c] for c in profile["ranked"][i] if counts[i][c] >= HOT_MIN} for i, s in enumerate(SUIT_KEYS)},
            "cold_by_position": {s: {c: counts[i][c] for c in profile["cold"][i]} for i, s in enumerate(SUIT_KEYS)}}


def _layouts_for(mode, amount, counts):
    base = RAV_SHAPES[amount] if mode == "rav" else C3_SHAPES[amount] + (0,)
    options = {shape for shape in permutations(base) if all(size <= len(counts[i]) for i, size in enumerate(shape))}
    if mode == "c3" and C3_FIXED_EMPTY_SUIT is not None:
        options = {shape for shape in options if shape[C3_FIXED_EMPTY_SUIT] == 0}
    return sorted(options)


def _reinforce_adjacent(picked, counts, adjacent, designated_cold):
    # A repeatedly co-occurring adjacent pair is a secondary reinforcement.
    # Never replace a lead card, banker, or reserved cold card. Only insert
    # independently hot cards (3+). Prefer the least loss of hot frequency.
    current, current_count = _best_present_pair(picked, adjacent)
    if current is not None:
        return current, current_count
    choices = []
    for (i, j, a, b), n in adjacent.items():
        replacements = []
        for pos, card in ((i, a), (j, b)):
            if card in picked[pos]:
                continue
            if len(picked[pos]) <= 1 or counts[pos].get(card, 0) < HOT_MIN:
                break
            eligible = [idx for idx in range(1, len(picked[pos])) if (pos, picked[pos][idx]) != designated_cold]
            if not eligible:
                break
            idx = min(eligible, key=lambda k: (counts[pos][picked[pos][k]], -k))
            replacements.append((pos, idx, card))
        else:
            loss = sum(max(0, counts[pos][picked[pos][idx]] - counts[pos][card]) for pos, idx, card in replacements)
            choices.append(((loss, len(replacements), -n, i, j, ALL_CARDS.index(a), ALL_CARDS.index(b)), (i,j,a,b), n, replacements))
    if choices:
        _, p, n, replacements = min(choices, key=lambda entry: entry[0])
        for pos, idx, card in replacements:
            picked[pos][idx] = card
        return p, n
    return None, 0


def _make_method(shape, counts, adjacent, profile, mode, amount, idx, used_cold):
    anchors = profile["anchor"]
    picked = [[] for _ in range(4)]
    for i, size in enumerate(shape):
        if size:
            picked[i] = profile["ranked"][i][:size]
    possible_cold = [(i, c) for i, size in enumerate(shape) if size >= 2 for c in profile["cold"][i]]
    designated_cold = None
    relative_low = None
    candidates = possible_cold
    if not candidates:
        candidates = [(i, c) for i, size in enumerate(shape) if size >= 2 for c in profile["relative"][i]]
    if candidates:
        # Lowest positive frequency first; reuse only after all equally cold
        # choices have been considered. Never discard the primary or banker.
        i, c = min(candidates, key=lambda item: (counts[item[0]][item[1]], item in used_cold, item[0], ALL_CARDS.index(item[1])))
        if c not in picked[i]:
            replace = min(range(1, len(picked[i])), key=lambda k: (counts[i][picked[i][k]], -k))
            picked[i][replace] = c
        if counts[i][c] < HOT_MIN:
            designated_cold = (i, c)
        else:
            relative_low = (i, c)
    pair, pair_count = _reinforce_adjacent(picked, counts, adjacent, designated_cold or relative_low)
    # All pairs are measured in exactly the adjacent original locations.
    suits = {s: ", ".join(picked[i]) for i, s in enumerate(SUIT_KEYS)}
    selected_counts = {s: {c: counts[i][c] for c in picked[i]} for i, s in enumerate(SUIT_KEYS)}
    bankers = {s: picked[i][0] for i, s in enumerate(SUIT_KEYS) if shape[i] == 1}
    primary_cards = {SUIT_KEYS[i]: anchors[i] for i in range(4) if shape[i]}
    cold_cards = {s: [c for c in picked[i] if counts[i][c] < HOT_MIN]
                  for i, s in enumerate(SUIT_KEYS) if any(counts[i][c] < HOT_MIN for c in picked[i])}
    hot_cards = {s: {c: counts[i][c] for c in picked[i] if counts[i][c] >= HOT_MIN}
                 for i, s in enumerate(SUIT_KEYS)}
    note = profile["name"]
    if bankers:
        note += " • באנקרים: " + ", ".join(f"{s} {c} ({selected_counts[s][c]}x)" for s, c in bankers.items())
    if designated_cold:
        ci, cc = designated_cold
        note += f" | קר: {SUIT_KEYS[ci]} {cc} ({counts[ci][cc]}x)"
    elif relative_low:
        ci, cc = relative_low
        note += f" | חיזוק נמוך יחסית: {SUIT_KEYS[ci]} {cc} ({counts[ci][cc]}x; אין קלף מתאים של 1–2 הופעות)"
    else:
        note += " | אין קלף קר מובחן מתאים בפריסה זו"
    measured_pair = {} if pair is None else {SUIT_KEYS[pair[0]]: pair[2], SUIT_KEYS[pair[1]]: pair[3]}
    if pair:
        note += " | צמד צמוד חוזר: " + ", ".join(f"{s} {c}" for s, c in measured_pair.items()) + f" ({pair_count}x יחד)"
    layout = "×".join(str(n) for n in shape if n)
    if mode == "c3":
        layout += " (טופס 4 מלא – סדרה 1 ריקה)"
    return {"id": idx, "direction": profile["name"], "price": amount, "layout": layout,
            "note": note, "suits": suits, "bankers": bankers, "primary_cards": primary_cards,
            "selected_counts": selected_counts, "hot_cards": hot_cards, "cold_cards": cold_cards,
            "cold_reinforcement": {} if designated_cold is None else {SUIT_KEYS[designated_cold[0]]: designated_cold[1]},
            "relative_reinforcement": {} if relative_low is None else {SUIT_KEYS[relative_low[0]]: relative_low[1]},
            "daily_pair": measured_pair, "daily_pair_count": pair_count}, designated_cold


def _method_score(slip, shape, counts, profile, designated_cold):
    all_selected = [(i, c, n) for i, s in enumerate(SUIT_KEYS) for c, n in slip["selected_counts"][s].items()]
    actual_cold = designated_cold is not None
    banker_counts = [counts[i][profile["anchor"][i]] for i, size in enumerate(shape) if size == 1]
    # First allow a real cold reinforcement, then favor genuine hot bankers
    # and the strength of the individual positions. Adjacent support is a
    # further preference, never the source of the bankers.
    return (not actual_cold,
            -sum(n >= HOT_MIN for n in banker_counts),
            -sum(banker_counts),
            -sum(n >= HOT_MIN for _, _, n in all_selected),
            -sum(counts[i][profile["anchor"][i]] for i, size in enumerate(shape) if size),
            not bool(slip["daily_pair_count"]),
            -sum(n for _, _, n in all_selected),
            -slip["daily_pair_count"], shape)


def _build_amount_methods(mode, amount, counts, pairs, profiles):
    adjacent = _adjacent_stats(counts, pairs)
    plan = list(profiles)
    if METHODS_PER_AMOUNT[amount] == 3:
        plan.append(_blended_profile(profiles, counts, adjacent))
    result, fingerprints, used_cold = [], set(), set()
    for profile in plan:
        candidates = []
        for shape in _layouts_for(mode, amount, counts):
            slip, designated = _make_method(shape, counts, adjacent, profile, mode, amount, len(result) + 1, used_cold)
            fingerprint = tuple(tuple(sorted(slip["selected_counts"][s])) for s in SUIT_KEYS)
            if fingerprint not in fingerprints:
                candidates.append((_method_score(slip, shape, counts, profile, designated), slip, designated, fingerprint))
        if candidates:
            _, slip, designated, fingerprint = min(candidates, key=lambda item: item[0])
            fingerprints.add(fingerprint)
            if designated:
                used_cold.add(designated)
            result.append(slip)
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
                "c2_pairs": st.get("c2_pairs", []), "tickets_count": 0, "analysis_version": 4}
    profiles = _daily_profiles(counts, pairs)
    adjacent = _adjacent_stats(counts, pairs)
    rav_by_amt, c3_by_amt = {}, {}
    for amt in VIP_AMOUNTS:
        rav_by_amt[str(amt)] = _build_amount_methods("rav", amt, counts, pairs, profiles)
        c3_by_amt[str(amt)] = _build_amount_methods("c3", amt, counts, pairs, profiles)
    return {"updated_at": st.get("updated_at") or _il_today_str(), "rav_by_amount": rav_by_amt,
            "c3_by_amount": c3_by_amt, "c2_pairs": st.get("c2_pairs", []),
            "daily_directions": [_public_profile(profile, counts, adjacent) for profile in profiles],
            "tickets_count": st.get("tickets_count", sum(counts[0].values())), "analysis_version": 4}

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
    
