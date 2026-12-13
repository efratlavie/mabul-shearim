## === BLOCK 1: VIP SETUP & DIRECTIONS ===
import os
from flask import Blueprint, jsonify, request

vip_bp = Blueprint("vip_bp", __name__)

VIP_ACCESS_CODE = os.environ.get(
    "VIP_ACCESS_CODE", "909011"
)

VIP_AMOUNTS = [
    10, 15, 20, 30, 40,
    45, 60, 80, 90, 120,
]

UPDATED_AT = "13.12.2026"

DIRECTIONS = [
    {
        "name": "כיוון א' – מובילים",
        "עלה": ["J", "K", "A"],
        "לב": ["A", "Q", "7"],
        "יהלום": ["8", "9", "7"],
        "תלתן": ["9", "K", "Q"],
    },
    {
        "name": "כיוון ב' – קינגים ועשיריות",
        "עלה": ["K", "10", "J"],
        "לב": ["A", "7", "8"],
        "יהלום": ["9", "Q", "8"],
        "תלתן": ["K", "10", "9"],
    },
    {
        "name": "כיוון ג' – אסים ומלכות",
        "עלה": ["A", "Q", "K"],
        "לב": ["Q", "7", "A"],
        "יהלום": ["7", "Q", "9"],
        "תלתן": ["Q", "7", "9"],
    },
    {
        "name": "כיוון ד' – תשיעיות וספרות",
        "עלה": ["9", "7", "10"],
        "לב": ["8", "7", "A"],
        "יהלום": ["8", "10", "7"],
        "תלתן": ["9", "8", "7"],
    },
]
## === END BLOCK 1 ===

## === BLOCK 2: BUILD METHODS BY AMOUNT ===
RAV_SHAPES = {
    10:  (2, 1, 1, 1),
    15:  (3, 1, 1, 1),
    20:  (2, 2, 1, 1),
    30:  (3, 2, 1, 1),
    40:  (2, 2, 2, 1),
    45:  (3, 3, 1, 1),
    60:  (3, 2, 2, 1),
    80:  (2, 2, 2, 2),
    90:  (3, 3, 2, 1),
    120: (3, 2, 2, 2),
}

C3_SHAPES = {
    10:  (2, 1, 1),
    15:  (3, 1, 1),
    20:  (2, 2, 1),
    30:  (3, 2, 1),
    40:  (2, 2, 2),
    45:  (3, 3, 1),
    60:  (3, 2, 2),
    80:  (2, 2, 2),
    90:  (3, 3, 2),
    120: (3, 3, 2),
}

def build_daily_vip():
    rav_by_amt = {}
    c3_by_amt = {}
    for amt in VIP_AMOUNTS:
        r_shape = RAV_SHAPES[amt]
        c_shape = C3_SHAPES[amt]
        rav_by_amt[str(amt)] = []
        c3_by_amt[str(amt)] = []
        for idx, d in enumerate(DIRECTIONS, 1):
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
                "note": "כפול 2 לטופס" if amt == 80 else (
                    "שילוב מוגבר" if amt == 120 else ""
                ),
                "suits": c_suits,
            })
    return {
        "updated_at": UPDATED_AT,
        "rav_by_amount": rav_by_amt,
        "c3_by_amount": c3_by_amt,
    }
## === END BLOCK 2 ===

## === BLOCK 3: VIP API ROUTE ===
@vip_bp.route(
    "/api/vip-methods",
    methods=["POST"],
)
def get_vip_methods():
    payload = request.get_json(silent=True) or {}
    code = str(payload.get("code", "")).strip()
    if code != VIP_ACCESS_CODE:
        return jsonify({
            "ok": False,
            "error": "קוד גישה שגוי",
        }), 403
    return jsonify({
        "ok": True,
        "amounts": VIP_AMOUNTS,
        "data": build_daily_vip(),
    })
## === END BLOCK 3 ===
