import re
import hashlib
import random
from datetime import datetime, timedelta


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
FARE_RATE_PER_KM = 25.0


def estimate_trip(pickup: str, dropoff: str) -> tuple:
    """Return a stable, illustrative distance and fare for the entered route.

    No map/routing provider is configured, so the estimate is intentionally
    labelled approximate in the customer UI. It stays steady while editing the
    same route and uses the fixed NPR 25/km rate.
    """
    pickup = require_text(pickup, "Pickup location")
    dropoff = require_text(dropoff, "Drop-off location")
    if pickup.casefold() == dropoff.casefold():
        raise ValueError("Pickup and drop-off locations must be different.")
    seed = hashlib.sha256(
        "{}|{}".format(pickup.casefold(), dropoff.casefold()).encode("utf-8")
    ).digest()
    route_random = random.Random(int.from_bytes(seed[:8], "big"))
    distance_km = round(route_random.uniform(2.5, 38.0), 1)
    fare = round(distance_km * FARE_RATE_PER_KM, 2)
    return distance_km, fare


def require_text(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("{} is required.".format(label))
    return cleaned


def normalize_email(email: str) -> str:
    cleaned = require_text(email, "Email").lower()
    if not EMAIL_PATTERN.fullmatch(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


def validate_phone(phone: str) -> str:
    cleaned = require_text(phone, "Phone")
    digits = re.sub(r"\D", "", cleaned)
    if not 7 <= len(digits) <= 15:
        raise ValueError("Phone number must contain 7 to 15 digits.")
    return cleaned


def validate_password(password: str, label: str = "Password") -> str:
    meets_complexity = (
        len(password) >= 8
        and re.search(r"[A-Z]", password)
        and re.search(r"[a-z]", password)
        and re.search(r"[0-9]", password)
        and re.search(r"[^A-Za-z0-9\s]", password)
    )
    if not meets_complexity:
        raise ValueError(
            "{} must be at least 8 characters and include an uppercase letter, "
            "a lowercase letter, a number, and a symbol (for example: @#$%^&*).".format(label)
        )
    return password


def parse_trip_datetime(
    booking_date, booking_time, now: datetime = None
) -> datetime:
    try:
        if hasattr(booking_date, "isoformat") and not isinstance(booking_date, str):
            date_text = booking_date.isoformat()
        else:
            date_text = str(booking_date).strip()
        if hasattr(booking_time, "strftime"):
            time_text = booking_time.strftime("%H:%M")
        elif isinstance(booking_time, timedelta):
            total_seconds = int(booking_time.total_seconds())
            hours, remainder = divmod(total_seconds, 3600)
            minutes = remainder // 60
            time_text = "{:02d}:{:02d}".format(hours, minutes)
        else:
            time_text = str(booking_time).strip()
            if ":" in time_text:
                parts = time_text.split(":")
                time_text = "{}:{}".format(parts[0], parts[1])
        trip_at = datetime.strptime("{} {}".format(date_text, time_text), "%Y-%m-%d %H:%M")
    except (AttributeError, ValueError):
        raise ValueError("Use date YYYY-MM-DD and time HH:MM (24-hour).")
    if trip_at.strftime("%Y-%m-%d %H:%M") != "{} {}".format(date_text, time_text):
        raise ValueError("Use date YYYY-MM-DD and time HH:MM (24-hour).")
    if now is not None and trip_at < now:
        raise ValueError("Booking date and time cannot be in the past.")
    return trip_at


def validate_trip_locations(pickup: str, dropoff: str) -> tuple:
    pickup = require_text(pickup, "Pickup location")
    dropoff = require_text(dropoff, "Drop-off location")
    if pickup.casefold() == dropoff.casefold():
        raise ValueError("Pickup and drop-off locations must be different.")
    return pickup, dropoff