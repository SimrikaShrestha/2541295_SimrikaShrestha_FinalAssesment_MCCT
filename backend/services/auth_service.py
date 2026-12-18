import pymysql

from database.db import connection_scope
from backend.models.admin import Admin
from backend.models.customer import Customer
from backend.models.driver import Driver
from backend.utils.security import hash_password, verify_password
from backend.utils.validators import (
    normalize_email,
    require_text,
    validate_password,
    validate_phone,
)


class AuthService:
    def __init__(self, db_path=None):
        self.db_path = db_path

    def register_customer(self, full_name, address, phone, email, password):
        full_name = require_text(full_name, "Full name")
        address = require_text(address, "Address")
        phone = validate_phone(phone)
        email = normalize_email(email)
        password = validate_password(password)

        try:
            with connection_scope(self.db_path) as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO users
                        (full_name, address, phone, email, password_hash, role)
                    VALUES (?, ?, ?, ?, ?, 'customer')
                    """,
                    (
                        full_name,
                        address,
                        phone,
                        email,
                        hash_password(password),
                    ),
                )
                user_id = cursor.lastrowid
        except pymysql.IntegrityError as error:
            if "email" in str(error).lower():
                raise ValueError("An account with this email already exists.") from error
            raise
        return Customer(user_id, full_name, email, phone, address)

    def register_driver(
        self, full_name, phone, email, password, car_number, license_plate
    ):
        full_name = require_text(full_name, "Full name")
        phone = validate_phone(phone)
        email = normalize_email(email)
        car_number = require_text(car_number, "Car number")
        license_plate = require_text(license_plate, "License plate")
        password = validate_password(password)

        try:
            with connection_scope(self.db_path) as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO users
                        (full_name, phone, email, password_hash, role,
                         car_number, license_plate)
                    VALUES (?, ?, ?, ?, 'driver', ?, ?)
                    """,
                    (
                        full_name,
                        phone,
                        email,
                        hash_password(password),
                        car_number,
                        license_plate,
                    ),
                )
                user_id = cursor.lastrowid
        except pymysql.IntegrityError as error:
            if "email" in str(error).lower():
                raise ValueError("An account with this email already exists.") from error
            raise
        return Driver(
            id=user_id,
            full_name=full_name,
            email=email,
            phone=phone,
            car_number=car_number,
            license_plate=license_plate,
        )

    def authenticate(self, email, password):
        email = normalize_email(email)
        with connection_scope(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE lower(email) = ? AND is_active = 1",
                (email,),
            ).fetchone()
        if row is None or not verify_password(password, row["password_hash"]):
            return None

        if not row["password_hash"].startswith("pbkdf2_sha256$"):
            with connection_scope(self.db_path) as connection:
                connection.execute(
                    "UPDATE users SET password_hash = ?, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE id = ? AND password_hash = ?",
                    (hash_password(password), row["id"], row["password_hash"]),
                )

        user_data = {
            "id": row["id"],
            "full_name": row["full_name"],
            "email": row["email"],
            "phone": row["phone"],
            "address": row["address"],
        }
        if row["role"] == "customer":
            return Customer(**user_data)
        if row["role"] == "driver":
            return Driver(
                **user_data,
                car_number=row["car_number"],
                license_plate=row["license_plate"],
            )
        return Admin(**user_data)

    def update_profile(self, user_id, full_name, address, phone):
        full_name = require_text(full_name, "Full name")
        address = require_text(address, "Address")
        phone = validate_phone(phone)
        with connection_scope(self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE users
                SET full_name = ?, address = ?, phone = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_active = 1
                """,
                (full_name, address, phone, user_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Account not found.")
        return self.get_user(user_id)

    def change_password(self, user_id, current_password, new_password, confirm_password):
        new_password = validate_password(new_password, "New password")
        if new_password != confirm_password:
            raise ValueError("New passwords do not match.")
        with connection_scope(self.db_path) as connection:
            row = connection.execute(
                "SELECT password_hash FROM users WHERE id = ? AND is_active = 1",
                (user_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Account not found.")
            if not verify_password(current_password, row["password_hash"]):
                raise ValueError("Current password is incorrect.")
            connection.execute(
                """
                UPDATE users
                SET password_hash = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (hash_password(new_password), user_id),
            )

    def get_user(self, user_id):
        with connection_scope(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
            ).fetchone()
        if row is None:
            raise ValueError("Account not found.")
        user_data = {
            "id": row["id"],
            "full_name": row["full_name"],
            "email": row["email"],
            "phone": row["phone"],
            "address": row["address"],
        }
        if row["role"] == "customer":
            return Customer(**user_data)
        if row["role"] == "driver":
            return Driver(
                **user_data,
                car_number=row["car_number"],
                license_plate=row["license_plate"],
            )
        return Admin(**user_data)