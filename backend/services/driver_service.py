import pymysql
from datetime import timedelta

from database.db import connection_scope
from backend.models.booking import Booking
from backend.models.driver import Driver
from backend.utils.security import hash_password
from backend.utils.validators import (
    normalize_email,
    require_text,
    validate_password,
    validate_phone,
)
from backend.utils.validators import parse_trip_datetime


class DriverService:
    def __init__(self, db_path=None):
        self.db_path = db_path

    def add_driver(
        self, admin_id, full_name, phone, email, password, car_number, license_plate
    ):
        full_name = require_text(full_name, "Full name")
        phone = validate_phone(phone)
        email = normalize_email(email)
        car_number = require_text(car_number, "Car number")
        license_plate = require_text(license_plate, "License plate")
        password = validate_password(password)

        try:
            with connection_scope(self.db_path) as connection:
                self._require_admin(connection, admin_id)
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
                driver_id = cursor.lastrowid
        except pymysql.IntegrityError as error:
            if "email" in str(error).lower():
                raise ValueError("An account with this email already exists.") from error
            raise
        return Driver(
            id=driver_id,
            full_name=full_name,
            email=email,
            phone=phone,
            car_number=car_number,
            license_plate=license_plate,
        )

    def list_drivers(self, admin_id):
        with connection_scope(self.db_path) as connection:
            self._require_admin(connection, admin_id)
            rows = connection.execute(
                """
                SELECT id, full_name, email, phone, address, car_number,
                       license_plate
                FROM users
                WHERE role = 'driver' AND is_active = 1
                ORDER BY full_name
                """
            ).fetchall()
        return [Driver(**dict(row)) for row in rows]

    def list_assigned_trips(self, driver_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, driver_id, "driver")
            rows = connection.execute(
                """
                  SELECT b.id, b.customer_id, b.driver_id,
                      b.pickup_location, b.dropoff_location,
                      b.booking_date, b.booking_time, b.status, b.fare,
                      b.created_at, b.updated_at, b.distance_km,
                      c.full_name AS customer_name,
                       c.phone AS customer_phone,
                       d.full_name AS driver_name
                FROM bookings b
                JOIN users c ON c.id = b.customer_id
                LEFT JOIN users d ON d.id = b.driver_id
                WHERE b.driver_id = ? AND b.status != 'Cancelled'
                ORDER BY b.booking_date, b.booking_time
                """,
                (driver_id,),
            ).fetchall()
        return [Booking(**dict(row)) for row in rows]

    def list_available_bookings(self, driver_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, driver_id, "driver")
            rows = connection.execute(
                """
                  SELECT b.id, b.customer_id, b.driver_id,
                      b.pickup_location, b.dropoff_location,
                      b.booking_date, b.booking_time, b.status, b.fare,
                      b.created_at, b.updated_at, b.distance_km,
                      c.full_name AS customer_name,
                       c.phone AS customer_phone, '' AS driver_name
                FROM bookings b
                JOIN users c ON c.id = b.customer_id AND c.is_active = 1
                WHERE b.driver_id IS NULL AND b.status = 'Pending'
                  AND TIMESTAMP(b.booking_date, b.booking_time) >= CURRENT_TIMESTAMP
                ORDER BY b.booking_date, b.booking_time, b.id
                """
            ).fetchall()
        return [Booking(**dict(row)) for row in rows]

    def accept_booking(self, driver_id, booking_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, driver_id, "driver")
            connection.execute(
                "SELECT id FROM users WHERE id = ? FOR UPDATE", (driver_id,)
            ).fetchone()
            booking = connection.execute(
                """
                SELECT * FROM bookings
                WHERE id = ? AND driver_id IS NULL AND status = 'Pending'
                  AND TIMESTAMP(booking_date, booking_time) >= CURRENT_TIMESTAMP
                """,
                (booking_id,),
            ).fetchone()
            if booking is None:
                raise ValueError("This ride is no longer available to accept.")

            trip_at = parse_trip_datetime(
                booking["booking_date"], booking["booking_time"]
            )
            self._assert_driver_available(connection, driver_id, trip_at)
            cursor = connection.execute(
                """
                UPDATE bookings
                SET driver_id = ?, status = 'Assigned',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND driver_id IS NULL AND status = 'Pending'
                  AND TIMESTAMP(booking_date, booking_time) >= CURRENT_TIMESTAMP
                """,
                (driver_id, booking_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Another driver just accepted this ride.")
        return self._get_booking(booking_id)

    def _get_booking(self, booking_id):
        with connection_scope(self.db_path) as connection:
            row = connection.execute(
                """
                  SELECT b.id, b.customer_id, b.driver_id,
                      b.pickup_location, b.dropoff_location,
                      b.booking_date, b.booking_time, b.status, b.fare,
                      b.created_at, b.updated_at, b.distance_km,
                      c.full_name AS customer_name,
                       c.phone AS customer_phone, d.full_name AS driver_name
                FROM bookings b
                JOIN users c ON c.id = b.customer_id
                LEFT JOIN users d ON d.id = b.driver_id
                WHERE b.id = ?
                """,
                (booking_id,),
            ).fetchone()
        return Booking(**dict(row))

    def mark_trip_completed(self, driver_id, booking_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, driver_id, "driver")
            cursor = connection.execute(
                """
                UPDATE bookings
                SET status = 'Completed', updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND driver_id = ? AND status = 'Assigned'
                """,
                (booking_id, driver_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Assigned trip not found or already completed.")

    @staticmethod
    def _assert_driver_available(connection, driver_id, trip_at):
        rows = connection.execute(
            """
            SELECT booking_date, booking_time
            FROM bookings
            WHERE driver_id = ? AND status IN ('Assigned', 'Confirmed')
            """,
            (driver_id,),
        ).fetchall()
        trip_end = trip_at + timedelta(hours=1)
        for row in rows:
            assigned_start = parse_trip_datetime(
                row["booking_date"], row["booking_time"]
            )
            if trip_at < assigned_start + timedelta(hours=1) and assigned_start < trip_end:
                raise ValueError("You already have a trip scheduled at that time.")

    @staticmethod
    def _require_admin(connection, user_id):
        DriverService._require_role(connection, user_id, "admin")

    @staticmethod
    def _require_role(connection, user_id, role):
        row = connection.execute(
            "SELECT role, is_active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None or row["role"] != role or not row["is_active"]:
            raise PermissionError("An active {} account is required.".format(role))