from dataclasses import dataclass

from backend.models.user import User


@dataclass
class Customer(User):
    role: str = "customer"