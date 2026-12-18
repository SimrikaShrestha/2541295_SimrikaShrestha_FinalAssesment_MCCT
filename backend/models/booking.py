from dataclasses import dataclass
from datetime import timedelta


@dataclass
class Booking:
    id: int
    customer_id: int
    driver_id: int
    pickup_location: str
    dropoff_location: str
    booking_date: str
    booking_time: str
    status: str
    fare: float
    customer_name: str = ""
    customer_phone: str = ""
    driver_name: str = ""
    created_at: str = ""
    updated_at: str = ""
    distance_km: float = 0.0

    def __post_init__(self):
        if hasattr(self.booking_date, "isoformat"):
            self.booking_date = self.booking_date.isoformat()
        if isinstance(self.booking_time, timedelta):
            total_seconds = int(self.booking_time.total_seconds())
            hours, remainder = divmod(total_seconds, 3600)
            minutes = remainder // 60
            self.booking_time = "{:02d}:{:02d}".format(hours, minutes)
        elif hasattr(self.booking_time, "strftime"):
            self.booking_time = self.booking_time.strftime("%H:%M")
        elif ":" in str(self.booking_time):
            parts = str(self.booking_time).split(":")
            self.booking_time = "{}:{}".format(parts[0], parts[1])
        if hasattr(self.fare, "__float__"):
            self.fare = float(self.fare)
        if hasattr(self.distance_km, "__float__"):
            self.distance_km = float(self.distance_km)