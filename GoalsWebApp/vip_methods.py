## === BLOCK 1: VIP SETUP & ACCESS CODE ===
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
## === END BLOCK 1 ===
## === BLOCK 2: DAILY VIP METHODS ===
DAILY_VIP_METHODS = {
    "updated_at": "13.12.2026",
    "rav_chance": [
        {
            "id": 1,
            "price": 10,
            "layout": "1×1×2×1",
            "suits": {
                "תלתן": "K",
                "יהלום": "8",
                "לב": "Q, J (חיזוק ×2)",
                "עלה": "10",
            },
        },
        {
            "id": 2,
            "price": 20,
            "layout": "1×1×2×2",
            "suits": {
                "תלתן": "K",
                "יהלום": "8",
                "לב": "Q, J (חיזוק ×2)",
                "עלה": "10, 9 (חיזוק ×2)",
            },
        },
        {
            "id": 3,
            "price": 40,
            "layout": "2×1×2×2",
            "suits": {
                "תלתן": "K, A (חיזוק ×2)",
                "יהלום": "8",
                "לב": "Q, J (חיזוק ×2)",
                "עלה": "10, 9 (חיזוק ×2)",
            },
        },
        {
            "id": 4,
            "price": 120,
            "layout": "2×2×2×3",
            "suits": {
                "תלתן": "K, A (חיזוק ×2)",
                "יהלום": "8, 7 (חיזוק ×2)",
                "לב": "Q, J (חיזוק ×2)",
                "עלה": "10, 9, A (חיזוק ×3)",
            },
        },
    ],
    "chance_3": [
        {
            "id": 1,
            "price": 10,
            "layout": "1×1×2",
            "suits": {
                "תלתן": "K",
                "יהלום": "8",
                "לב": "Q, J (חיזוק ×2)",
            },
        },
        {
            "id": 2,
            "price": 15,
            "layout": "1×1×3",
            "suits": {
                "תלתן": "K",
                "יהלום": "8",
                "לב": "Q, J, 10 (חיזוק ×3)",
            },
        },
        {
            "id": 3,
            "price": 30,
            "layout": "1×2×3",
            "suits": {
                "תלתן": "K",
                "יהלום": "8, 7 (חיזוק ×2)",
                "לב": "Q, J, 10 (חיזוק ×3)",
            },
        },
        {
            "id": 4,
            "price": 40,
            "layout": "2×2×2",
            "suits": {
                "תלתן": "K, A (חיזוק ×2)",
                "יהלום": "8, 7 (חיזוק ×2)",
                "לב": "Q, J (חיזוק ×2)",
            },
        },
    ],
}
## === END BLOCK 2 ===
## === BLOCK 3: VIP API ROUTE ===
@vip_bp.route(
    "/api/vip-methods",
    methods=["POST"],
)
def get_vip_methods():
    payload = (
        request.get_json(silent=True)
        or {}
    )
    code = str(
        payload.get("code", "")
    ).strip()
    if code != VIP_ACCESS_CODE:
        return jsonify({
            "ok": False,
            "error": "קוד גישה שגוי",
        }), 403
    return jsonify({
        "ok": True,
        "amounts": VIP_AMOUNTS,
        "data": DAILY_VIP_METHODS,
    })
## === END BLOCK 3 ===
