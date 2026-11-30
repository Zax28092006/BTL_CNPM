import os

from flask_sqlalchemy import SQLAlchemy
from flask import Flask
from flask_login import LoginManager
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
    if room is None:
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
