from dataclasses import dataclass

from backend.models.user import User


@dataclass
class Admin(User):
    role: str = "admin"