import hashlib
import os
import tempfile
import unittest
from pathlib import Path

# Keep the test database isolated from production credentials.
os.environ.setdefault("DEFAULT_ADMIN_PASSWORD", "Test-admin1!")

from database.db import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_ADMIN_PASSWORD,
    LEGACY_ADMIN_EMAIL,
    connection_scope,
    initialize_database,
)
from backend.models.admin import Admin
from backend.models.customer import Customer
from backend.models.driver import Driver
from backend.services.auth_service import AuthService
from backend.utils.security import verify_password


class AuthServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.sqlite3"
        initialize_database(self.database_path)
        self.auth = AuthService(self.database_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_customer_registration_and_case_insensitive_login(self):
        customer = self.auth.register_customer(
            "Simi Shrestha",
            "Central Kathmandu",
            "+977 9812345678",
            "Simi@example.com",
            "Secure-pass1!",
        )

        self.assertIsInstance(customer, Customer)
        self.assertEqual(customer.email, "simi@example.com")
        self.assertIsInstance(self.auth.authenticate("SIMI@example.com", "Secure-pass1!"), Customer)
        self.assertIsNone(self.auth.authenticate("simi@example.com", "wrong-pass"))

    def test_registration_rejects_duplicate_email_and_invalid_phone(self):
        self.auth.register_customer(
            "First Customer", "Address", "9812345678", "same@example.com", "Secure-pass1!"
        )
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.auth.register_customer(
                "Second Customer",
                "Address",
                "9812345679",
                "SAME@example.com",
                "Secure-pass1!",
            )
        with self.assertRaisesRegex(ValueError, "7 to 15 digits"):
            self.auth.register_customer(
                "Third Customer", "Address", "555-014", "third@example.com", "Secure-pass1!"
            )

    def test_registration_rejects_password_missing_required_character_types(self):
        weak_passwords = (
            "lowercase1!",  # Missing uppercase
            "UPPERCASE1!",  # Missing lowercase
            "NoNumber!!",  # Missing number
            "NoSymbol12",  # Missing symbol
            "Ab1!xyz",  # Fewer than 8 characters
        )
        for index, password in enumerate(weak_passwords):
            with self.subTest(password=password):
                with self.assertRaisesRegex(ValueError, "uppercase.*lowercase.*number.*symbol"):
                    self.auth.register_customer(
                        "Test Customer",
                        "Address",
                        "9812345600",
                        "weak{}@example.com".format(index),
                        password,
                    )

    def test_driver_can_register_and_authenticate_with_driver_role(self):
        driver = self.auth.register_driver(
            "Driver One",
            "9812345680",
            "driver@example.com",
            "Driver-pass1!",
            "Cab 12",
            "BAA-1234",
        )

        self.assertIsInstance(driver, Driver)
        self.assertEqual(driver.role, "driver")
        self.assertIsInstance(
            self.auth.authenticate("driver@example.com", "Driver-pass1!"), Driver
        )

    def test_default_admin_has_salted_password_hash(self):
        admin = self.auth.authenticate(DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD)
        self.assertIsInstance(admin, Admin)
        self.assertTrue(verify_password(DEFAULT_ADMIN_PASSWORD, self._admin_hash()))
        self.assertFalse(verify_password("wrong", self._admin_hash()))

    def test_legacy_scrypt_password_is_verified_and_upgraded(self):
        password = "Legacy-customer-pass1!"
        salt = b"legacy-salt-12345"
        legacy_hash = "scrypt${}${}".format(
            salt.hex(),
            hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt,
                n=2**14,
                r=8,
                p=1,
                dklen=32,
            ).hex(),
        )
        customer = self.auth.register_customer(
            "Legacy Customer",
            "Address",
            "9812345678",
            "legacy@example.com",
            password,
        )
        with connection_scope(self.database_path) as connection:
            connection.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (legacy_hash, customer.id),
            )

        authenticated = self.auth.authenticate("legacy@example.com", password)

        self.assertIsInstance(authenticated, Customer)
        self.assertTrue(self._password_hash(customer.id).startswith("pbkdf2_sha256$"))
        self.assertIsNone(self.auth.authenticate("legacy@example.com", "wrong-pass"))

    def test_existing_default_admin_is_migrated(self):
        with connection_scope(self.database_path) as connection:
            connection.execute(
                "UPDATE users SET email = ? WHERE lower(email) = ?",
                (LEGACY_ADMIN_EMAIL, DEFAULT_ADMIN_EMAIL),
            )

        initialize_database(self.database_path)

        self.assertIsInstance(
            self.auth.authenticate(DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD),
            Admin,
        )
        self.assertIsNone(self.auth.authenticate(LEGACY_ADMIN_EMAIL, "Admin@123"))

    def test_profile_and_password_can_be_updated(self):
        customer = self.auth.register_customer(
            "Profile Customer",
            "Old Address",
            "9812345678",
            "profile@example.com",
            "Original-pass1!",
        )
        updated = self.auth.update_profile(
            customer.id, "Updated Customer", "New Address", "9812345679"
        )
        self.assertEqual(updated.full_name, "Updated Customer")
        self.assertEqual(updated.address, "New Address")

        with self.assertRaisesRegex(ValueError, "New password.*uppercase"):
            self.auth.change_password(
                customer.id, "Original-pass1!", "weakpassword", "weakpassword"
            )

        self.auth.change_password(
            customer.id, "Original-pass1!", "New-password1!", "New-password1!"
        )
        self.assertIsNone(self.auth.authenticate("profile@example.com", "Original-pass1!"))
        self.assertIsNotNone(self.auth.authenticate("profile@example.com", "New-password1!"))

    def _admin_hash(self):
        with connection_scope(self.database_path) as connection:
            return connection.execute(
                "SELECT password_hash FROM users WHERE email = ?",
                (DEFAULT_ADMIN_EMAIL,),
            ).fetchone()[0]

    def _password_hash(self, user_id):
        with connection_scope(self.database_path) as connection:
            return connection.execute(
                "SELECT password_hash FROM users WHERE id = ?", (user_id,)
            ).fetchone()[0]


if __name__ == "__main__":
    unittest.main()