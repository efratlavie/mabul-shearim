# === BLOCK 1 ===
import os, re, json, base64, requests
from datetime import datetime, timedelta, timezone
from itertools import combinations, permutations, product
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
C3_SHAPES = {30: (3, 2, 1), 45: (3, 3, 1), 60: (4, 3, 1), 120: (4, 3, 2)}
MAX_CARDS_PER_ROW = 4
C3_FIXED_EMPTY_SUIT = None
METHODS_PER_AMOUNT = {30: 2, 45: 2, 60: 2, 120: 2}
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
)
COLD_MAX = 2
REPEATED_PAIR_MIN = 2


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
        if j == i + 1 and n >= REPEATED_PAIR_MIN and counts[i].get(a, 0) >= n and counts[j].get(b, 0) >= n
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
        # 1 and 2 observations are optional cold reinforcement candidates.
        # There is no absolute minimum count for a primary/alternative card.
        rare = [c for c in order[1:] if 1 <= counts[i][c] <= COLD_MAX]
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
    # Direction B: the next most frequent actually observed card, even when
    # its frequency is only 1 or 2. No absolute hot threshold is applied.
    b = dict(a)
    for i in range(4):
        alternatives = [c for c in _hot_rank(counts, adjacent, i, b) if c != a[i]]
        if alternatives:
            b[i] = alternatives[0]
    return [_profile(DIRECTION_NAMES[0], a, counts, adjacent),
            _profile(DIRECTION_NAMES[1], b, counts, adjacent)]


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
            "ranked_by_position": {s: {c: counts[i][c] for c in profile["ranked"][i]} for i, s in enumerate(SUIT_KEYS)},
            "hot_by_position": {s: {c: counts[i][c] for c in profile["ranked"][i]} for i, s in enumerate(SUIT_KEYS)},
            "cold_by_position": {s: {c: counts[i][c] for c in profile["cold"][i]} for i, s in enumerate(SUIT_KEYS)}}


def _method_cost(shape):
    cost = 5
    for size in shape:
        if size:
            cost *= size
    return cost


def _layouts_for(mode, amount, counts):
    base = RAV_SHAPES[amount] if mode == "rav" else C3_SHAPES[amount] + (0,)
    options = {
        shape for shape in permutations(base)
        if all(0 <= size <= MAX_CARDS_PER_ROW and size <= len(counts[i]) for i, size in enumerate(shape))
        and _method_cost(shape) == amount
        and sum(size > 0 for size in shape) == (4 if mode == "rav" else 3)
    }
    if mode == "c3" and C3_FIXED_EMPTY_SUIT is not None:
        options = {shape for shape in options if shape[C3_FIXED_EMPTY_SUIT] == 0}
    return sorted(options)


def _candidate_rows(shape, counts, adjacent, profile):
    """Generate legal, position-preserving options with cold reinforcement.

    A lead is always the highest (A) or next-highest (B) observed card.
    Only a secondary selection may be exchanged for measured adjacent support.
    """
    base = [profile["ranked"][i][:size] for i, size in enumerate(shape)]
    true_cold = [(i, c) for i, size in enumerate(shape) if size >= 2
                 for c in profile["cold"][i]]
    relative = [(i, c) for i, size in enumerate(shape) if size >= 2
                for c in profile["relative"][i]]
    reserves = true_cold or relative or [None]
    seen = set()
    # Consider all observed repeated adjacent pairs. Track the strongest
    # tier separately to reward its variety rather than mere weak pairs.
    strongest = max(adjacent.values(), default=0)
    threshold = max(REPEATED_PAIR_MIN, (strongest * 3 + 3) // 4)
    targets = sorted(adjacent, key=lambda p: (-adjacent[p], p))
    for reserve in reserves:
        rows = [r[:] for r in base]
        if reserve:
            i, c = reserve
            if c not in rows[i]:
                rows[i][-1] = c
        for target in [None] + targets:
            option = [r[:] for r in rows]
            if target:
                i, j, a, b = target
                for pos, card in ((i, a), (j, b)):
                    if card in option[pos]:
                        continue
                    eligible = [k for k in range(1, len(option[pos]))
                                if (pos, option[pos][k]) != reserve]
                    if not eligible:
                        break
                    k = min(eligible, key=lambda k: (counts[pos][option[pos][k]], -k))
                    # Allow a small, proportional loss in positional support
                    # for a real strong pair, but never replace the lead or cold.
                    loss = counts[pos][option[pos][k]] - counts[pos][card]
                    if loss > max(2, 0.40 * max(counts[pos].values())):
                        break
                    option[pos][k] = card
                else:
                    pass
                if a not in option[i] or b not in option[j]:
                    continue
            signature = tuple(frozenset(r) for r in option)
            fingerprint = (signature, reserve)
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            actual_cold = reserve is not None and counts[reserve[0]][reserve[1]] <= COLD_MAX
            present = {p: n for p, n in adjacent.items()
                       if p[2] in signature[p[0]] and p[3] in signature[p[1]]}
            strong = {p: n for p, n in present.items() if n >= threshold}
            bankers = tuple((i, r[0]) for i, r in enumerate(option) if len(r) == 1)
            total = sum(counts[i][c] for i, r in enumerate(option) for c in r)
            bank_total = sum(counts[i][c] for i, c in bankers)
            yield {
                "rows": option, "signature": signature, "shape": shape,
                "reserve": reserve, "actual_cold": actual_cold, "pairs": present,
                "strong_pairs": strong, "bankers": bankers,
                "empty": next((i for i, r in enumerate(option) if not r), None),
                "score": total + 0.35 * bank_total,
            }


def _select_diverse_candidate(pool, history, other_history, earlier_same_price, scale):
    """Balance positional evidence with diversity across the entire mode."""
    if not pool:
        return None
    # Exclude identical selected sets before choosing a cold reinforcement.
    forbidden = {c["signature"] for c in earlier_same_price}
    pool = [c for c in pool if c["signature"] not in forbidden]
    if not pool:
        return None
    # If a genuine cold reinforcement is possible at this price, require it.
    if any(c["actual_cold"] for c in pool):
        pool = [c for c in pool if c["actual_cold"]]
    elif any(c["reserve"] for c in pool):
        pool = [c for c in pool if c["reserve"]]
    top = max(c["score"] for c in pool)
    # Constrain diversity to candidates near the best positional score.
    # With fewer automats, all penalties shrink along with the evidence.
    pool = [c for c in pool if top - c["score"] <= max(2.0, 10.0 * scale)]
    if any(c["pairs"] for c in pool):
        pool = [c for c in pool if c["pairs"]]
    pair_use, banker_use, row_use, empty_use, cold_use, layout_use = {}, {}, {}, {}, {}, {}
    for old in history:
        for pair in old["strong_pairs"]:
            pair_use[pair] = pair_use.get(pair, 0) + 1
        for banker in old["bankers"]:
            banker_use[banker] = banker_use.get(banker, 0) + 1
        for i, row in enumerate(old["signature"]):
            if row:
                row_use[(i, row)] = row_use.get((i, row), 0) + 1
        empty_use[old["empty"]] = empty_use.get(old["empty"], 0) + 1
        cold_use[old["reserve"]] = cold_use.get(old["reserve"], 0) + 1
        layout_use[old["shape"]] = layout_use.get(old["shape"], 0) + 1
    def similarity(candidate, old):
        overlap = sum(len(a & b) for a, b in zip(candidate["signature"], old["signature"]))
        smaller = min(sum(candidate["shape"]), sum(old["shape"]))
        return overlap / smaller
    def key(c):
        # Prefer actual distinct position sets, not mere changes of card order.
        # Nested methods (only adding a card to an older form) are discouraged.
        worst = max((similarity(c, old) for old in history), default=0)
        other = max((similarity(c, old) for old in other_history), default=0)
        exact_rows = sum(row_use.get((i, row), 0) * (1.25 if len(row) > 1 else 0.5)
                         for i, row in enumerate(c["signature"]) if row)
        bank_reuse = sum(banker_use.get(b, 0) for b in c["bankers"])
        pair_reuse = sum(pair_use.get(p, 0) for p in c["strong_pairs"])
        best_pair = max(c["pairs"].values(), default=0)
        fresh_pair = max((n for p, n in c["strong_pairs"].items() if not pair_use.get(p)), default=0)
        same_price_overlap = max((similarity(c, old) for old in earlier_same_price), default=0)
        same_blank = c["empty"] is not None and any(c["empty"] == old["empty"] for old in earlier_same_price)
        diversity = (7.0 * worst + 1.0 * other + 4.0 * same_price_overlap
                     + 1.5 * exact_rows + 1.5 * bank_reuse + 1.3 * pair_reuse
                     + 1.6 * layout_use.get(c["shape"], 0)
                     + (1.4 * empty_use.get(c["empty"], 0) if c["empty"] is not None else 0)
                     + 7.0 * same_blank + 0.75 * cold_use.get(c["reserve"], 0))
        # A strong measured pair is a secondary bonus, not a replacement for
        # independent positional frequency. A cold card is already reserved.
        value = (top - c["score"]) + scale * diversity - 0.65 * best_pair - 0.9 * fresh_pair
        return (value, -c["score"], -best_pair, c["shape"],
                tuple(tuple(ALL_CARDS.index(card) for card in row) for row in c["rows"]),
                c["reserve"] or (-1, ""))
    return min(pool, key=key)


def _format_diverse_method(candidate, profile, counts, mode, amount, idx, history):
    picked = candidate["rows"]
    shape = candidate["shape"]
    reserved = candidate["reserve"]
    designated_cold = reserved if candidate["actual_cold"] else None
    relative_low = reserved if reserved and not designated_cold else None
    # Prefer rotating among the strongest measured pairs actually included.
    present = candidate["strong_pairs"] or candidate["pairs"]
    if candidate.get("locked_pair") is not None:
        pair = candidate["locked_pair"]
        pair_count = candidate["pairs"][pair]
    elif present:
        used = [old.get("featured_pair") for old in history]
        pair = min(present, key=lambda p: (used.count(p), -present[p], p))
        pair_count = present[pair]
    else:
        pair, pair_count = None, 0
    candidate["featured_pair"] = pair
    if any(len(row) > MAX_CARDS_PER_ROW or len(row) != shape[i] or len(set(row)) != len(row)
           for i, row in enumerate(picked)) or _method_cost(shape) != amount:
        raise ValueError("פריסת שיטת VIP אינה תקינה.")
    if sum(bool(row) for row in picked) != (4 if mode == "rav" else 3):
        raise ValueError("מספר הסדרות בשיטת VIP אינו תקין.")
    suits = {s: ", ".join(picked[i]) for i, s in enumerate(SUIT_KEYS)}
    selected_counts = {s: {c: counts[i][c] for c in picked[i]} for i, s in enumerate(SUIT_KEYS)}
    bankers = {s: picked[i][0] for i, s in enumerate(SUIT_KEYS) if shape[i] == 1}
    primary_cards = {SUIT_KEYS[i]: picked[i][0] for i in range(4) if shape[i]}
    cold_cards = {s: [c for c in picked[i] if counts[i][c] <= COLD_MAX]
                  for i, s in enumerate(SUIT_KEYS) if any(counts[i][c] <= COLD_MAX for c in picked[i])}
    hot_cards = {s: {c: counts[i][c] for c in picked[i] if (i, c) != reserved}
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
            "daily_pair": measured_pair, "daily_pair_count": pair_count}


def _build_amount_methods(mode, amount, counts, pairs, profiles, history=None, other_history=None):
    if history is None:
        history = []
    if other_history is None:
        other_history = []
    adjacent = _adjacent_stats(counts, pairs)
    shapes = _layouts_for(mode, amount, counts)
    scale = max(0.1, sum(counts[0].values()) / 60.0)
    result, chosen = [], []
    for profile in profiles[:METHODS_PER_AMOUNT[amount]]:
        pool = [candidate for shape in shapes
                for candidate in _candidate_rows(shape, counts, adjacent, profile)]
        candidate = _select_diverse_candidate(pool, history, other_history, chosen, scale)
        if candidate is not None:
            result.append(_format_diverse_method(candidate, profile, counts, mode, amount, len(result) + 1, history))
            chosen.append(candidate)
            history.append(candidate)
    return result


# One optional pair-conditioned strategy for EVERY mode and price. It runs
# alongside the original independent positional generator (which remains
# intact as a fallback); no card or closing sequence is hardcoded.
PAIR_BANK_MIN = 3


def _read_full_counts(state, counts):
    """Only use complete, internally consistent historical ticket counts."""
    full = {}
    check = [{}, {}, {}, {}]
    for row in state.get("full_combo_counts") or []:
        if (not isinstance(row, list) or len(row) != 5
                or any(c not in ALL_CARDS for c in row[:4])
                or type(row[4]) is not int or row[4] <= 0):
            return {}
        cards, n = tuple(row[:4]), row[4]
        full[cards] = full.get(cards, 0) + n
        for i, c in enumerate(cards):
            check[i][c] = check[i].get(c, 0) + n
    return full if full and check == counts else {}


def _group_masks(group):
    """Bit masks count actual historical observations, including repeats."""
    masks = [{}, {}, {}, {}]
    offset = 0
    for ticket, n in group:
        bits = ((1 << n) - 1) << offset
        offset += n
        for pos, c in enumerate(ticket):
            masks[pos][c] = masks[pos].get(c, 0) | bits
    return masks, (1 << offset) - 1


def _conditional_pair_candidate(pair, n, mode, amount, counts, adjacent, full):
    i, j, a, b = pair
    matching = [(t, k) for t, k in full.items() if t[i] == a and t[j] == b]
    if sum(k for _, k in matching) != n:
        return None
    conditional = [{}, {}, {}, {}]
    for t, k in matching:
        for pos, c in enumerate(t):
            conditional[pos][c] = conditional[pos].get(c, 0) + k
    free = [pos for pos in range(4) if pos not in (i, j)]
    support_min = max(2, (n + 1) // 2)
    allowed = [list(counts[pos]) for pos in range(4)]
    allowed[i] = [a] + [c for c in counts[i] if c != a and counts[i][c] >= 3
                         and adjacent.get((i, j, c, b), 0) >= support_min]
    allowed[j] = [b] + [c for c in counts[j] if c != b and counts[j][c] >= 3
                         and adjacent.get((i, j, a, c), 0) >= support_min]

    # Preserve the earlier positional-hot principle: in every other ACTIVE
    # row, at least one of the two leading frequency ranks must be present.
    # Ties at the second-highest rank are not arbitrarily excluded.
    hot = []
    for pos in range(4):
        ranked = sorted(counts[pos].values(), reverse=True)
        cutoff = ranked[min(1, len(ranked) - 1)]
        hot.append({c for c, k in counts[pos].items() if k >= cutoff})

    def rank(pos, c):
        return (-conditional[pos].get(c, 0), -counts[pos][c], ALL_CARDS.index(c))
    # True cold cards remain optional in a non-pair row. A relative cold
    # card must have been seen with the chosen pair and be below the leader.
    true_cold = {(pos, c) for pos in free for c, k in counts[pos].items()
                 if k <= COLD_MAX and k < max(counts[pos].values())}
    relative = [(pos, c) for pos in free for c in conditional[pos]
                if counts[pos][c] < max(counts[pos].values())]
    rare_count = min((counts[pos][c] for pos, c in relative), default=None)
    rare = true_cold | {p for p in relative if counts[p[0]][p[1]] == rare_count}

    shapes = set(_layouts_for(mode, amount, counts))
    if mode == "rav" and amount == 60:
        shapes.update(s for s in permutations((4, 3, 1, 1))
                      if all(s[pos] <= len(counts[pos]) for pos in range(4)))
    reinforced = [(t, k) for t, k in full.items()
                  if ((t[i] == a and t[j] != b and t[j] in allowed[j])
                      or (t[j] == b and t[i] != a and t[i] in allowed[i]))]
    matching_masks, all_matching = _group_masks(matching)
    extra_masks, all_extra = _group_masks(reinforced)
    best, best_key = None, None

    for shape in sorted(shapes):
        # Chance 3 must leave exactly one row empty, never either pair row.
        if not shape[i] or not shape[j] or any(shape[pos] > len(allowed[pos]) for pos in range(4)):
            continue
        options = []
        for pos, size in enumerate(shape):
            anchor = a if pos == i else b if pos == j else None
            if anchor is not None:
                opts = [(anchor,) + rest for rest in combinations(
                    [c for c in allowed[pos] if c != anchor], size - 1)]
            else:
                opts = list(combinations(sorted(allowed[pos], key=lambda c: rank(pos, c)), size))
            row_options = []
            for row in opts:
                if size and pos in free and not hot[pos].intersection(row):
                    continue
                mm = all_matching if not size else 0
                em = all_extra if not size else 0
                for c in row:
                    mm |= matching_masks[pos].get(c, 0)
                    em |= extra_masks[pos].get(c, 0)
                if not mm:
                    continue
                cold = [c for c in row[1:] if (pos, c) in rare]
                rc = min(cold, key=lambda c: (counts[pos][c], ALL_CARDS.index(c))) if cold else None
                row_options.append((row, mm, em,
                                    sum(conditional[pos].get(c, 0) for c in row) if pos in free else 0,
                                    sum(counts[pos][c] for c in row), rc))
            if not row_options:
                break
            options.append(row_options)
        if len(options) != 4:
            continue
        for choice in product(*options):
            coverage = (choice[0][1] & choice[1][1] & choice[2][1] & choice[3][1]).bit_count()
            if not coverage:
                continue
            extra = (choice[0][2] & choice[1][2] & choice[2][2] & choice[3][2]).bit_count()
            marginal = sum(x[3] for x in choice)
            total = sum(x[4] for x in choice)
            reserve_options = [(pos, x[5]) for pos, x in enumerate(choice) if x[5] is not None]
            reserve = min(reserve_options, key=lambda p: (counts[p[0]][p[1]], p[0], ALL_CARDS.index(p[1]))) if reserve_options else None
            double = shape[i] == shape[j] == 1
            # First preserve observed coverage. Then genuine reinforcement,
            # conditional support, a cold card when possible, and the actual
            # global positional frequency. All are historical evidence.
            key = (-coverage, -extra, -double, -marginal, -bool(reserve), -total,
                   shape, tuple(tuple(ALL_CARDS.index(c) for c in x[0]) for x in choice))
            if best_key is None or key < best_key:
                rows = [list(x[0]) for x in choice]
                sets = tuple(frozenset(r) for r in rows)
                present = {p: cnt for p, cnt in adjacent.items()
                           if p[2] in sets[p[0]] and p[3] in sets[p[1]]}
                best_key = key
                best = {"rows": rows, "signature": sets, "shape": shape,
                        "reserve": reserve, "actual_cold": bool(reserve and counts[reserve[0]][reserve[1]] <= COLD_MAX),
                        "pairs": present, "strong_pairs": present, "locked_pair": pair,
                        "conditional_coverage": coverage, "conditional_total": n,
                        "reinforced_coverage": extra, "positional_score": total,
                        "bankers": tuple((pos, r[0]) for pos, r in enumerate(rows) if len(r) == 1),
                        "empty": next((pos for pos, r in enumerate(rows) if not r), None)}
    return best


def _conditional_methods(mode, amount, original, counts, pairs, full, history, other_history):
    """Choose two evidence-based directions, retaining the original fallback."""
    if not full:
        return original
    adjacent = _adjacent_stats(counts, pairs)
    targets = sorted((p for p, n in adjacent.items() if n >= PAIR_BANK_MIN),
                     key=lambda p: (-adjacent[p], -(counts[p[0]][p[2]] + counts[p[1]][p[3]]), p))
    pool = []
    for p in targets:
        candidate = _conditional_pair_candidate(p, adjacent[p], mode, amount, counts, adjacent, full)
        if candidate:
            pool.append(candidate)
        # Enough choices for cross-price diversity; do not spend time on
        # weaker pairs once six legal candidates are available.
        if len(pool) >= 6:
            break
    if not pool:
        return original
    # Only compare near-leading actual pairs, but permit similarly strong
    # alternative positions rather than repeating one daily pair everywhere.
    strongest = max(c["conditional_total"] for c in pool)
    pool = [c for c in pool if c["conditional_total"] >= max(PAIR_BANK_MIN, (3 * strongest + 3) // 4)]
    scale = max(0.1, sum(counts[0].values()) / 60.0)
    result, signatures, chosen_pairs, chosen = [], set(), set(), []
    def similarity(a, b):
        overlap = sum(len(x & y) for x, y in zip(a["signature"], b["signature"]))
        size = min(sum(a["shape"]), sum(b["shape"]))
        return overlap / max(1, size)
    def score(c):
        p = c["locked_pair"]
        d = sum(old.get("locked_pair") == p for old in history)
        overlap = max((similarity(c, old) for old in history), default=0)
        other = max((similarity(c, old) for old in other_history), default=0)
        same_price = max((similarity(c, old) for old in chosen), default=0)
        blank_repeat = c["empty"] is not None and any(c["empty"] == old["empty"] for old in chosen)
        bankers = sum(sum(b in old["bankers"] for b in c["bankers"]) for old in history)
        same_rows = sum(sum(bool(row) and row == old["signature"][pos] for pos, row in enumerate(c["signature"])) for old in history)
        diversity = (3.6 * d + 3.5 * overlap + 0.6 * other + 3.0 * same_price
                     + 0.7 * bankers + 0.55 * same_rows + 5.0 * blank_repeat)
        # Frequency of the pair and positional cards remain central.
        # Diversity and cold reinforcement are secondary, not invented data.
        strength = (3.0 * c["conditional_total"] + 1.8 * c["conditional_coverage"]
                    + 0.7 * c["reinforced_coverage"] + 0.20 * c["positional_score"]
                    + scale * (0.7 if c["actual_cold"] else 0.25 if c["reserve"] else 0))
        return (-strength + scale * diversity, -c["conditional_total"],
                -c["conditional_coverage"], -c["positional_score"], p, c["shape"])
    while len(result) < METHODS_PER_AMOUNT[amount]:
        eligible = [c for c in pool if c["signature"] not in signatures and c["locked_pair"] not in chosen_pairs]
        if not eligible:
            break
        candidate = min(eligible, key=score)
        p = candidate["locked_pair"]
        idx = len(result) + 1
        double = candidate["shape"][p[0]] == candidate["shape"][p[1]] == 1
        label = f"כיוון {'א' if idx == 1 else 'ב'}' – " + ("באנקר כפול לפי צמד חוזר" if double else "צמד חוזר עם חיזוק במיקום")
        method = _format_diverse_method(candidate, {"name": label}, counts, mode, amount, idx, [])
        method["pair_conditioned"] = True
        method["double_banker"] = double
        method["conditional_coverage"] = candidate["conditional_coverage"]
        method["conditional_total"] = candidate["conditional_total"]
        method["reinforced_coverage"] = candidate["reinforced_coverage"]
        method["note"] += f" | כיסוי בפועל: {candidate['conditional_coverage']} מתוך {candidate['conditional_total']} אוטומטים עם הצמד"
        if candidate["reinforced_coverage"]:
            method["note"] += f" | חיזוק תואם: {candidate['reinforced_coverage']} אוטומטים נוספים"
        result.append(method)
        signatures.add(candidate["signature"])
        chosen_pairs.add(p)
        chosen.append(candidate)
    # The original independent-hot algorithm remains intact. Use its
    # distinct forms when conditional support cannot fill both directions.
    for method in original:
        if len(result) == METHODS_PER_AMOUNT[amount]:
            break
        sig = tuple(frozenset(method["selected_counts"][s]) for s in SUIT_KEYS)
        if sig not in signatures:
            result.append({**method, "id": len(result) + 1})
            signatures.add(sig)
    return result


def _remember_methods(methods, history):
    for method in methods:
        rows = tuple(frozenset(method["selected_counts"][s]) for s in SUIT_KEYS)
        pair = None
        if method.get("pair_conditioned"):
            info = list(method["daily_pair"].items())
            pair = (SUIT_KEYS.index(info[0][0]), SUIT_KEYS.index(info[1][0]), info[0][1], info[1][1])
        history.append({"signature": rows, "shape": tuple(map(len, rows)),
                        "bankers": tuple((i, next(iter(r))) for i, r in enumerate(rows) if len(r) == 1),
                        "empty": next((i for i, r in enumerate(rows) if not r), None),
                        "locked_pair": pair})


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
                "c2_pairs": st.get("c2_pairs", []), "tickets_count": 0, "analysis_version": 9}
    profiles = _daily_profiles(counts, pairs)
    adjacent = _adjacent_stats(counts, pairs)
    rav_by_amt, c3_by_amt = {}, {}
    # Remember forms across prices (separate type histories plus cross-type
    # comparison), rebuilt deterministically from the current daily data.
    rav_history, c3_history = [], []
    for amt in VIP_AMOUNTS:
        rav_by_amt[str(amt)] = _build_amount_methods("rav", amt, counts, pairs, profiles, rav_history, c3_history)
        c3_by_amt[str(amt)] = _build_amount_methods("c3", amt, counts, pairs, profiles, c3_history, rav_history)
    # Add the same optional conditional strategy for EVERY amount and mode.
    # Separate history remembers actual final methods across all prices.
    full = _read_full_counts(st, counts)
    final_rav_history, final_c3_history = [], []
    if full:
        for amt in VIP_AMOUNTS:
            rav_by_amt[str(amt)] = _conditional_methods("rav", amt, rav_by_amt[str(amt)], counts, pairs, full, final_rav_history, final_c3_history)
            _remember_methods(rav_by_amt[str(amt)], final_rav_history)
            c3_by_amt[str(amt)] = _conditional_methods("c3", amt, c3_by_amt[str(amt)], counts, pairs, full, final_c3_history, final_rav_history)
            _remember_methods(c3_by_amt[str(amt)], final_c3_history)
    return {"updated_at": st.get("updated_at") or _il_today_str(), "rav_by_amount": rav_by_amt,
            "c3_by_amount": c3_by_amt, "c2_pairs": st.get("c2_pairs", []),
            "daily_directions": [_public_profile(profile, counts, adjacent) for profile in profiles],
            "tickets_count": st.get("tickets_count", sum(counts[0].values())), "analysis_version": 9}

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
    
