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
    "updated_at": "",
    "rav_chance": [],
    "chance_3": [],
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
