from decimal import Decimal, InvalidOperation
from datetime import datetime, timedelta

from database.db import connection_scope
from backend.models.booking import Booking
from backend.utils.validators import estimate_trip, parse_trip_datetime, validate_trip_locations


class BookingService:
    def __init__(self, db_path=None, clock=datetime.now):
        self.db_path = db_path
        self.clock = clock

    def create_booking(
        self,
        customer_id,
        pickup_location,
        dropoff_location,
        booking_date,
        booking_time,
        fare=0.0,
        distance_km=0.0,
    ):
        """Create a booking using the server's canonical route quote.

        ``fare`` and ``distance_km`` remain accepted for compatibility with
        older callers, but are deliberately recalculated from the route.
        """
        pickup, dropoff = validate_trip_locations(pickup_location, dropoff_location)
        parse_trip_datetime(booking_date, booking_time, self.clock())
        # Recalculate on the service side so caller-supplied/stale UI values
        # can never create a different fare or distance for the same route.
        distance_km, fare = estimate_trip(pickup, dropoff)
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, customer_id, "customer")
            cursor = connection.execute(
                """
                INSERT INTO bookings
                    (customer_id, pickup_location, dropoff_location,
                     booking_date, booking_time, fare, distance_km)
                 VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer_id,
                    pickup,
                    dropoff,
                    booking_date.strip(),
                    booking_time.strip(),
                    self._validate_fare(fare),
                    self._validate_distance(distance_km),
                ),
            )
            booking_id = cursor.lastrowid
        return self.get_booking(booking_id, customer_id)

    def list_customer_bookings(self, customer_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, customer_id, "customer")
            rows = connection.execute(
                self._booking_query()
                + """
                WHERE b.customer_id = ?
                ORDER BY b.booking_date DESC, b.booking_time DESC, b.id DESC
                """,
                (customer_id,),
            ).fetchall()
        return [Booking(**dict(row)) for row in rows]

    def get_booking(self, booking_id, customer_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, customer_id, "customer")
            row = connection.execute(
                self._booking_query()
                + "WHERE b.id = ? AND b.customer_id = ?",
                (booking_id, customer_id),
            ).fetchone()
        if row is None:
            raise ValueError("Booking not found.")
        return Booking(**dict(row))

    def update_booking(
        self,
        booking_id,
        customer_id,
        pickup_location,
        dropoff_location,
        booking_date,
        booking_time,
        fare=None,
    ):
        pickup, dropoff = validate_trip_locations(pickup_location, dropoff_location)
        trip_at = parse_trip_datetime(booking_date, booking_time, self.clock())
        distance_km, new_fare = estimate_trip(pickup, dropoff)
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, customer_id, "customer")
            existing = connection.execute(
                "SELECT * FROM bookings WHERE id = ? AND customer_id = ?",
                (booking_id, customer_id),
            ).fetchone()
            if existing is None:
                raise ValueError("Booking not found.")
            if existing["status"] in ("Cancelled", "Completed"):
                raise ValueError("Cancelled or completed bookings cannot be changed.")
            if existing["driver_id"] is not None:
                self._assert_driver_available(
                    connection,
                    existing["driver_id"],
                    trip_at,
                    booking_id,
                )
            connection.execute(
                """
                UPDATE bookings
                SET pickup_location = ?, dropoff_location = ?, booking_date = ?,
                    booking_time = ?, fare = ?, distance_km = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND customer_id = ?
                """,
                (
                    pickup,
                    dropoff,
                    booking_date.strip(),
                    booking_time.strip(),
                    new_fare,
                    distance_km,
                    booking_id,
                    customer_id,
                ),
            )
        return self.get_booking(booking_id, customer_id)

    def cancel_booking(self, booking_id, customer_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, customer_id, "customer")
            cursor = connection.execute(
                """
                UPDATE bookings
                SET status = 'Cancelled', updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND customer_id = ?
                  AND status NOT IN ('Cancelled', 'Completed')
                """,
                (booking_id, customer_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Booking not found or cannot be cancelled.")
        return self.get_booking(booking_id, customer_id)

    def list_all_bookings(self, admin_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, admin_id, "admin")
            rows = connection.execute(
                self._booking_query()
                + "ORDER BY b.booking_date, b.booking_time, b.id"
            ).fetchall()
        return [Booking(**dict(row)) for row in rows]

    def customer_summary(self, customer_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, customer_id, "customer")
            row = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN status IN ('Pending', 'Assigned', 'Confirmed')
                           THEN 1 ELSE 0 END) AS upcoming,
                       SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed,
                       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled
                FROM bookings WHERE customer_id = ?
                """,
                (customer_id,),
            ).fetchone()
            next_trip = connection.execute(
                self._booking_query()
                + """
                WHERE b.customer_id = ?
                  AND b.status IN ('Pending', 'Assigned', 'Confirmed')
                ORDER BY b.booking_date, b.booking_time LIMIT 1
                """,
                (customer_id,),
            ).fetchone()
        return {
            "total": row["total"] or 0,
            "upcoming": row["upcoming"] or 0,
            "completed": row["completed"] or 0,
            "cancelled": row["cancelled"] or 0,
            "next_trip": Booking(**dict(next_trip)) if next_trip else None,
        }

    def admin_summary(self, admin_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, admin_id, "admin")
            stats = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
                       (SELECT COUNT(*) FROM users
                        WHERE role = 'driver' AND is_active = 1) AS drivers,
                       (SELECT COUNT(*) FROM users
                        WHERE role = 'customer' AND is_active = 1) AS customers
                FROM bookings
                """
            ).fetchone()
            daily = connection.execute(
                """
                SELECT DATE(created_at) AS day, COUNT(*) AS total
                FROM bookings
                WHERE DATE(created_at) >= CURDATE() - INTERVAL 6 DAY
                GROUP BY DATE(created_at)
                ORDER BY day
                """
            ).fetchall()
        return {
            "total": stats["total"] or 0,
            "pending": stats["pending"] or 0,
            "drivers": stats["drivers"] or 0,
            "customers": stats["customers"] or 0,
            "daily": {row["day"]: row["total"] for row in daily},
        }

    def assign_driver(self, admin_id, booking_id, driver_id):
        with connection_scope(self.db_path) as connection:
            self._require_role(connection, admin_id, "admin")
            booking = connection.execute(
                "SELECT * FROM bookings WHERE id = ?", (booking_id,)
            ).fetchone()
            if booking is None:
                raise ValueError("Booking not found.")
            if booking["status"] in ("Cancelled", "Completed"):
                raise ValueError("Cancelled or completed trips cannot be assigned.")
            self._require_role(connection, driver_id, "driver")
            trip_at = parse_trip_datetime(
                booking["booking_date"], booking["booking_time"]
            )
            self._assert_driver_available(connection, driver_id, trip_at, booking_id)
            connection.execute(
                """
                UPDATE bookings
                SET driver_id = ?, status = 'Assigned',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (driver_id, booking_id),
            )
        return self._get_admin_booking(booking_id)

    def _get_admin_booking(self, booking_id):
        with connection_scope(self.db_path) as connection:
            row = connection.execute(
                self._booking_query() + "WHERE b.id = ?", (booking_id,)
            ).fetchone()
        return Booking(**dict(row))

    @staticmethod
    def _booking_query():
        return """

            SELECT b.id, b.customer_id, b.driver_id,
                   b.pickup_location, b.dropoff_location,
                   b.booking_date, b.booking_time, b.status, b.fare,
                   b.created_at, b.updated_at, b.distance_km,
                   c.full_name AS customer_name,
                   c.phone AS customer_phone,
                   COALESCE(d.full_name, '') AS driver_name
            FROM bookings b
            JOIN users c ON c.id = b.customer_id
            LEFT JOIN users d ON d.id = b.driver_id
            """

    @staticmethod
    def _require_role(connection, user_id, role):
        row = connection.execute(
            "SELECT role, is_active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None or row["role"] != role or not row["is_active"]:
            raise PermissionError("An active {} account is required.".format(role))

    @staticmethod
    def _validate_fare(fare):
        try:
            fare = Decimal(str(fare)).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Fare must be between 0 and 99999999.99.")
        if not fare.is_finite() or not Decimal("0") <= fare <= Decimal("99999999.99"):
            raise ValueError("Fare must be between 0 and 99999999.99.")
        return float(fare)

    @staticmethod
    def _validate_distance(distance_km):
        try:
            distance_km = Decimal(str(distance_km)).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Estimated distance must be between 0 and 99999.99 km.")
        if not distance_km.is_finite() or not Decimal("0") <= distance_km <= Decimal("99999.99"):
            raise ValueError("Estimated distance must be between 0 and 99999.99 km.")
        return float(distance_km)

    @staticmethod
    def _assert_driver_available(connection, driver_id, trip_at, exclude_id=None):
        rows = connection.execute(
            """
            SELECT id, booking_date, booking_time
            FROM bookings
            WHERE driver_id = ? AND status != 'Cancelled'
              AND (? IS NULL OR id != ?)
            """,
            (driver_id, exclude_id, exclude_id),
        ).fetchall()
        trip_end = trip_at + timedelta(hours=1)
        for row in rows:
            other_start = parse_trip_datetime(
                row["booking_date"], row["booking_time"]
            )
            other_end = other_start + timedelta(hours=1)
            if trip_at < other_end and other_start < trip_end:
                raise ValueError("This driver already has a trip at that time.")