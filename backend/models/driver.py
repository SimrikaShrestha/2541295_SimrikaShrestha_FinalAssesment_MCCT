from dataclasses import dataclass

from backend.models.user import User


@dataclass
class Driver(User):
    car_number: str = ""
    license_plate: str = ""
    role: str = "driver"