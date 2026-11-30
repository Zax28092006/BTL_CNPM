import os

from flask_sqlalchemy import SQLAlchemy
from flask import Flask
from flask_login import LoginManager
from jinja2 import Undefined
app = Flask(__name__)
app.secret_key = "luxury-hotel-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL",
    "mysql+pymysql://root:Mck28092006@localhost/hoteldb?charset=utf8mb4",
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True

db = SQLAlchemy(app=app)
login = LoginManager(app=app)

len_password = 100

ROOM_CODES = ("301", "302", "303", "201", "202", "203", "101", "102", "103")


def _read_room_field(room, key, default=""):
    if room is None or isinstance(room, Undefined):
        return default
    if isinstance(room, dict):
        return room.get(key, default)
    return getattr(room, key, default)


@app.template_filter("room_number")
def room_number_filter(room):
    explicit = str(_read_room_field(room, "room_number", "") or "").strip()
    if explicit in ROOM_CODES:
        return explicit
    name_text = str(_read_room_field(room, "name", "") or "")
    for code in ROOM_CODES:
        if code in name_text:
            return code
    return ""


@app.template_filter("room_tier_key")
def room_tier_key_filter(room):
    rnum = room_number_filter(room)
    if rnum in ("301", "302", "303"):
        return "hang_a"
    if rnum in ("201", "202", "203"):
        return "hang_b"
    if rnum in ("101", "102", "103"):
        return "hang_c"

    raw_tier = (
        _read_room_field(room, "tier_key", None)
        or _read_room_field(room, "tier_code", None)
        or _read_room_field(room, "tier_label", None)
        or _read_room_field(room, "type_name", None)
        or _read_room_field(room, "name", "")
        or ""
    )
    text = str(raw_tier).strip().lower()
    if (
        "hang_a" in text
        or "hạng a" in text
        or "loại a" in text
        or "suite gia đình" in text
        or "family suite" in text
        or text == "a"
    ):
        return "hang_a"
    if "hang_b" in text or "hạng b" in text or "loại b" in text or "cao cấp" in text or text == "b":
        return "hang_b"
    if (
        "hang_c" in text
        or "hạng c" in text
        or "loại c" in text
        or "tiêu chuẩn" in text
        or "standard" in text
        or text == "c"
    ):
        return "hang_c"
    return ""


@app.template_filter("rooms_in_tier")
def rooms_in_tier_filter(items, tier_key):
    if not items:
        return []
    if tier_key == "other":
        return [
            item
            for item in items
            if room_tier_key_filter(item) not in ("hang_a", "hang_b", "hang_c")
        ]
    return [item for item in items if room_tier_key_filter(item) == tier_key]


@app.template_filter("format_vnd")
def format_vnd_filter(val):
    if val is None or isinstance(val, Undefined) or str(val).strip() == "":
        return ""
    try:
        num = float(val)
    except (TypeError, ValueError):
        return ""
    return "{:,.0f}".format(num).replace(",", ".") + "đ"


@app.template_filter("room_pricing")
def room_pricing_filter(item):
    if item is None or isinstance(item, Undefined):
        return {
            "is_reference": True,
            "has_price": False,
            "original_price": 0.0,
            "final_price": 0.0,
            "has_active_promo": False,
            "discount_percent": 0.0,
            "promo_name": "",
            "promo_cond": "",
            "savings_amount": 0.0,
            "raw_status": "",
        }
    is_ref = bool(_read_room_field(item, "is_reference", False))
    promo_raw = _read_room_field(item, "promotion", None)
    promo_obj = promo_raw if isinstance(promo_raw, dict) else {}

    raw_orig = None
    for key in ("original_price", "list_price", "base_price", "price"):
        val = _read_room_field(item, key, None)
        if val is not None:
            raw_orig = val
            break

    raw_final = None
    for key in ("final_price", "discounted_price"):
        val = _read_room_field(item, key, None)
        if val is not None:
            raw_final = val
            break
    if raw_final is None and "final_price" in promo_obj:
        raw_final = promo_obj.get("final_price")

    raw_pct = _read_room_field(item, "discount_percent", None)
    if raw_pct is None and "discount_percent" in promo_obj:
        raw_pct = promo_obj.get("discount_percent")

    raw_status = str(
        _read_room_field(item, "promotion_status", None)
        or promo_obj.get("status", "")
        or ""
    ).strip().lower()
    promo_name = str(
        _read_room_field(item, "promotion_name", None)
        or promo_obj.get("name", "")
        or ""
    ).strip()
    promo_cond = str(
        _read_room_field(item, "promotion_condition", None)
        or promo_obj.get("condition", None)
        or promo_obj.get("description", "")
        or ""
    ).strip()

    raw_savings = _read_room_field(item, "savings_amount", None)
    if raw_savings is None and "savings_amount" in promo_obj:
        raw_savings = promo_obj.get("savings_amount")

    orig_val = 0.0
    has_price = False
    if not is_ref and raw_orig is not None:
        try:
            orig_val = float(raw_orig)
            has_price = orig_val > 0
        except (TypeError, ValueError):
            has_price = False

    savings_val = 0.0
    if raw_savings is not None:
        try:
            parsed_sav = float(raw_savings)
            if parsed_sav > 0:
                savings_val = parsed_sav
        except (TypeError, ValueError):
            savings_val = 0.0

    final_val = orig_val
    pct_val = 0.0
    has_active_promo = False
    if has_price and raw_final is not None and raw_pct is not None:
        try:
            cand_final = float(raw_final)
            cand_pct = float(raw_pct)
            has_valid_final = 0 < cand_final < orig_val
            has_valid_pct = 0 < cand_pct <= 100
            status_allows = raw_status == "active" or (raw_status == "" and has_valid_final and has_valid_pct)
            if status_allows and has_valid_final and has_valid_pct:
                has_active_promo = True
                final_val = cand_final
                pct_val = cand_pct
        except (TypeError, ValueError):
            pass

    return {
        "is_reference": is_ref,
        "has_price": has_price,
        "original_price": orig_val,
        "final_price": final_val,
        "has_active_promo": has_active_promo,
        "discount_percent": pct_val,
        "promo_name": promo_name,
        "promo_cond": promo_cond,
        "savings_amount": savings_val,
        "raw_status": raw_status,
    }


STATUS_CHIP_MAP = {
    "available": {"label": "Còn phòng", "cls": "gl-chip--success"},
    "confirmed": {"label": "Đã xác nhận", "cls": "gl-chip--success"},
    "paid": {"label": "Đã thanh toán", "cls": "gl-chip--success"},
    "completed": {"label": "Hoàn tất", "cls": "gl-chip--success"},
    "active": {"label": "Hoạt động", "cls": "gl-chip--success"},
    "checked_in": {"label": "Đang thuê", "cls": "gl-chip--info"},
    "renting": {"label": "Đang thuê", "cls": "gl-chip--info"},
    "reserved": {"label": "Đã đặt", "cls": "gl-chip--booked"},
    "booked": {"label": "Đã đặt", "cls": "gl-chip--booked"},
    "maintenance": {"label": "Bảo trì", "cls": "gl-chip--warning"},
    "pending": {"label": "Chờ xử lý", "cls": "gl-chip--warning"},
    "manual_confirmation": {"label": "Chờ lễ tân xác nhận", "cls": "gl-chip--warning"},
    "needs_confirmation": {"label": "Chờ lễ tân xác nhận", "cls": "gl-chip--warning"},
    "cần xác nhận": {"label": "Chờ lễ tân xác nhận", "cls": "gl-chip--warning"},
    "low_availability": {"label": "Còn ít phòng", "cls": "gl-chip--warning"},
    "unpaid": {"label": "Chưa thanh toán", "cls": "gl-chip--danger"},
    "locked": {"label": "Đã khóa", "cls": "gl-chip--danger"},
    "full": {"label": "Hết phòng", "cls": "gl-chip--danger"},
    "unavailable": {"label": "Hết phòng", "cls": "gl-chip--danger"},
    "cancelled": {"label": "Đã hủy", "cls": "gl-chip--danger"},
    "canceled": {"label": "Đã hủy", "cls": "gl-chip--danger"},
    "checked_out": {"label": "Đã trả phòng", "cls": "gl-chip--neutral"},
}


@app.template_filter("status_chip_meta")
def status_chip_meta_filter(raw_state):
    if raw_state is None or isinstance(raw_state, Undefined):
        return {"label": "", "cls": "gl-chip--neutral"}
    key = str(raw_state).strip().lower()
    if key in STATUS_CHIP_MAP:
        return STATUS_CHIP_MAP[key]
    return {"label": str(raw_state).strip(), "cls": "gl-chip--neutral"}
