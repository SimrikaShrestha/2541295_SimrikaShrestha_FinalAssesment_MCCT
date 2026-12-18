import os
import tempfile
import unittest
from datetime import datetime
from datetime import date, timedelta
from pathlib import Path

# Keep the test database isolated from production credentials.
os.environ.setdefault("DEFAULT_ADMIN_PASSWORD", "Test-admin1!")

from database.db import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_ADMIN_PASSWORD,
    connection_scope,
    initialize_database,
)
from database.db import _migrate_existing_schema
from backend.services.auth_service import AuthService
from backend.services.booking_service import BookingService
from backend.services.driver_service import DriverService
from backend.utils.validators import FARE_RATE_PER_KM, estimate_trip


class BookingServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.sqlite3"
        initialize_database(self.database_path)
        self.auth = AuthService(self.database_path)
        self.admin = self.auth.authenticate(
            DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD
        )
        self.customer = self.auth.register_customer(
            "Customer One",
            "Customer Address",
            "9812345678",
            "customer@example.com",
            "Customer-pass1!",
        )
        self.other_customer = self.auth.register_customer(
            "Customer Two",
            "Second Address",
            "9812345679",
            "other@example.com",
            "Customer-pass1!",
        )
        self.driver = DriverService(self.database_path).add_driver(
            self.admin.id,
            "Driver One",
            "9812345680",
            "driver@example.com",
            "Driver-pass1!",
            "Cab 12",
            "BAA-1234",
        )
        self.clock = lambda: datetime(2026, 12, 12, 12, 0)
        self.bookings = BookingService(self.database_path, clock=self.clock)

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_booking(self, time="09:30"):
        return self.bookings.create_booking(
            self.customer.id,
            "Maple Street",
            "Central Station",
            "2026-12-14",
            time,
            18.5,
        )

    def test_rejects_invalid_and_past_trip_times(self):
        with self.assertRaisesRegex(ValueError, "cannot be in the past"):
            self.bookings.create_booking(
                self.customer.id,
                "Maple Street",
                "Central Station",
                "2026-12-12",
                "11:00",
            )
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            self.bookings.create_booking(
                self.customer.id,
                "Maple Street",
                "Central Station",
                "14/12/2026",
                "09:30",
            )

    def test_rejects_non_finite_and_out_of_range_fares(self):
        for fare in (-1, float("nan"), float("inf"), "100000000"):
            with self.subTest(fare=fare):
                with self.assertRaisesRegex(ValueError, "Fare must be"):
                    self.bookings._validate_fare(fare)

        distance_km, expected_fare = estimate_trip("Maple Street", "Central Station")
        booking = self.bookings.create_booking(
            self.customer.id,
            "Maple Street",
            "Central Station",
            "2026-12-14",
            "09:30",
            "99999999.99",
        )
        self.assertEqual(booking.distance_km, distance_km)
        self.assertEqual(booking.fare, expected_fare)

    def test_route_estimate_is_stable_and_validates_distinct_locations(self):
        first = estimate_trip("Maple Street", "Central Station")
        repeated = estimate_trip(" maple street ", "central station")
        another_route = estimate_trip("Airport", "Central Station")

        self.assertEqual(first, repeated)
        self.assertNotEqual(first, another_route)
        self.assertGreater(first[0], 0)
        self.assertGreater(first[1], 0)
        self.assertEqual(first[1], round(first[0] * FARE_RATE_PER_KM, 2))
        with self.assertRaisesRegex(ValueError, "must be different"):
            estimate_trip("Same place", " same place ")

    def test_new_customer_booking_appears_in_customer_booking_list(self):
        booking = self.create_booking()

        listed = self.bookings.list_customer_bookings(self.customer.id)

        self.assertEqual([item.id for item in listed], [booking.id])
        self.assertEqual(listed[0].pickup_location, "Maple Street")
        self.assertEqual(listed[0].status, "Pending")

    def test_driver_cannot_be_assigned_overlapping_trips(self):
        first = self.create_booking()
        second = self.create_booking()
        self.bookings.assign_driver(self.admin.id, first.id, self.driver.id)

        with self.assertRaisesRegex(ValueError, "already has a trip"):
            self.bookings.assign_driver(self.admin.id, second.id, self.driver.id)

        adjacent = self.create_booking("10:30")
        self.bookings.assign_driver(self.admin.id, adjacent.id, self.driver.id)

    def test_updating_assigned_trip_rechecks_driver_overlap(self):
        first = self.create_booking()
        blocking = self.create_booking("11:00")
        self.bookings.assign_driver(self.admin.id, first.id, self.driver.id)
        self.bookings.assign_driver(self.admin.id, blocking.id, self.driver.id)

        with self.assertRaisesRegex(ValueError, "already has a trip"):
            self.bookings.update_booking(
                first.id,
                self.customer.id,
                "Maple Street",
                "Central Station",
                "2026-12-14",
                "10:30",
            )
        unchanged = self.bookings.get_booking(first.id, self.customer.id)
        self.assertEqual(unchanged.booking_time, "09:30")

    def test_cancelled_trip_does_not_block_driver(self):
        cancelled = self.create_booking()
        next_booking = self.create_booking()
        self.bookings.assign_driver(self.admin.id, cancelled.id, self.driver.id)
        self.bookings.cancel_booking(cancelled.id, self.customer.id)
        assigned = self.bookings.assign_driver(
            self.admin.id, next_booking.id, self.driver.id
        )
        self.assertEqual(assigned.driver_id, self.driver.id)
        self.assertEqual(assigned.status, "Assigned")

    def test_customer_cannot_view_or_change_another_customers_booking(self):
        booking = self.create_booking()
        with self.assertRaisesRegex(ValueError, "not found"):
            self.bookings.get_booking(booking.id, self.other_customer.id)
        with self.assertRaisesRegex(ValueError, "not found"):
            self.bookings.cancel_booking(booking.id, self.other_customer.id)

    def test_only_assigned_driver_can_complete_trip(self):
        booking = self.create_booking()
        self.bookings.assign_driver(self.admin.id, booking.id, self.driver.id)
        driver_service = DriverService(self.database_path)
        driver_service.mark_trip_completed(self.driver.id, booking.id)
        self.assertEqual(
            self.bookings.list_all_bookings(self.admin.id)[0].status, "Completed"
        )
        with self.assertRaisesRegex(ValueError, "not found"):
            driver_service.mark_trip_completed(self.driver.id, booking.id)

    def test_schema_migration_repairs_legacy_status_check_before_completion(self):
        booking = self.create_booking()
        pending = self.bookings.create_booking(
            self.customer.id,
            "Airport",
            "Central Station",
            "2026-12-15",
            "12:30",
            fare=1,
            distance_km=1,
        )
        self.bookings.assign_driver(self.admin.id, booking.id, self.driver.id)
        with connection_scope(self.database_path) as connection:
            connection.execute(
                "UPDATE bookings SET fare = 1 WHERE id = ?", (pending.id,)
            )
            check = connection.execute(
                """
                SELECT CONSTRAINT_NAME
                FROM information_schema.TABLE_CONSTRAINTS
                WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
                  AND CONSTRAINT_TYPE = 'CHECK' AND CONSTRAINT_NAME = 'chk_status'
                """
            ).fetchone()
            if check:
                connection.execute("ALTER TABLE bookings DROP CHECK chk_status")
            connection.execute(
                "ALTER TABLE bookings ADD CONSTRAINT chk_status CHECK "
                "(status IN ('pending', 'assigned', 'cancelled'))"
            )
            _migrate_existing_schema(connection.cursor())

        DriverService(self.database_path).mark_trip_completed(
            self.driver.id, booking.id
        )
        completed = self.bookings.get_booking(booking.id, self.customer.id)
        self.assertEqual(completed.status, "Completed")
        repriced = self.bookings.get_booking(pending.id, self.customer.id)
        self.assertEqual(
            repriced.fare, round(repriced.distance_km * FARE_RATE_PER_KM, 2)
        )

    def test_driver_accepts_ride_and_receives_full_customer_fare(self):
        future_date = (date.today() + timedelta(days=3)).isoformat()
        booking = self.bookings.create_booking(
            self.customer.id,
            "Maple Street",
            "Central Station",
            future_date,
            "09:30",
            40.00,
            12.5,
        )
        service = DriverService(self.database_path)

        self.assertIn(booking.id, [ride.id for ride in service.list_available_bookings(self.driver.id)])
        accepted = service.accept_booking(self.driver.id, booking.id)

        self.assertEqual(accepted.status, "Assigned")
        self.assertEqual(accepted.driver_id, self.driver.id)
        self.assertEqual(accepted.distance_km, booking.distance_km)
        customer_view = self.bookings.get_booking(booking.id, self.customer.id)
        self.assertEqual(accepted.fare, customer_view.fare)
        self.assertEqual(accepted.distance_km, customer_view.distance_km)
        self.assertEqual(
            accepted.fare, round(accepted.distance_km * FARE_RATE_PER_KM, 2)
        )
        self.assertNotIn(booking.id, [ride.id for ride in service.list_available_bookings(self.driver.id)])
        self.assertIn(booking.id, [ride.id for ride in service.list_assigned_trips(self.driver.id)])

    def test_driver_cannot_accept_ride_that_overlaps_existing_trip(self):
        future_date = (date.today() + timedelta(days=4)).isoformat()
        first = self.bookings.create_booking(
            self.customer.id, "A", "B", future_date, "09:00", 20.0
        )
        second = self.bookings.create_booking(
            self.customer.id, "C", "D", future_date, "09:30", 20.0
        )
        service = DriverService(self.database_path)
        service.accept_booking(self.driver.id, first.id)

        with self.assertRaisesRegex(ValueError, "already have a trip"):
            service.accept_booking(self.driver.id, second.id)


if __name__ == "__main__":
    unittest.main()