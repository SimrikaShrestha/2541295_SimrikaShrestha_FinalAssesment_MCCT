import os
import re
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from backend.utils.security import hash_password
from backend.utils.validators import FARE_RATE_PER_KM, estimate_trip


def _load_local_environment():
    env_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if not os.path.isfile(env_file):
        return
    with open(env_file, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


_load_local_environment()

DATABASE_NAME = os.environ.get("MYSQL_DATABASE", "taxi_booking")
MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD")
DEFAULT_ADMIN_EMAIL = "admin@gmail.com"
DEFAULT_ADMIN_PASSWORD = os.environ.get("DEFAULT_ADMIN_PASSWORD")
LEGACY_ADMIN_EMAIL = "admin@cabdesk.com"


def _database_name(db_path=None):
    if db_path is None:
        return DATABASE_NAME
    name = re.sub(r"[^a-zA-Z0-9_]", "_", str(db_path).lower())
    return ("test_" + name)[-64:].strip("_")


def _server_connection():
    if MYSQL_PASSWORD is None:
        raise RuntimeError("Set the MYSQL_PASSWORD environment variable before starting the app.")
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8mb4",
        autocommit=False,
    )


def get_connection(db_path=None):
    database_name = _database_name(db_path)

    connection = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=database_name,
        charset="utf8mb4",
        cursorclass=MySQLDictCursor,
        autocommit=False,
    )

    original_cursor = connection.cursor

    def adapted_cursor(*args, **kwargs):
        cursor = original_cursor(*args, **kwargs)
        original_execute = cursor.execute

        def execute(sql, params=None):
            return original_execute(sql.replace("?", "%s"), params)

        cursor.execute = execute
        return cursor

    def execute(sql, params=None):
        cursor = adapted_cursor()
        cursor.execute(sql, params)
        return cursor

    connection.cursor = adapted_cursor
    connection.execute = execute
    return connection


@contextmanager
def connection_scope(db_path=None):
    connection = get_connection(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _column_names(cursor, table_name):
    cursor.execute("SHOW COLUMNS FROM `{}`".format(table_name))
    return {row["Field"] for row in cursor.fetchall()}


def _add_missing_columns(cursor, table_name, columns):
    existing = _column_names(cursor, table_name)
    for column_name, definition in columns.items():
        if column_name not in existing:
            cursor.execute(
                "ALTER TABLE `{}` ADD COLUMN `{}` {}".format(
                    table_name, column_name, definition
                )
            )
            existing.add(column_name)
    return existing


def _migrate_existing_schema(cursor):
    """Bring older app tables up to date without dropping existing records."""
    user_columns = _add_missing_columns(
        cursor,
        "users",
        {
            "full_name": "VARCHAR(255) NOT NULL DEFAULT ''",
            "address": "VARCHAR(255) NOT NULL DEFAULT ''",
            "phone": "VARCHAR(50) NOT NULL DEFAULT ''",
            "email": "VARCHAR(255) NOT NULL DEFAULT ''",
            "password_hash": "VARCHAR(255) NOT NULL DEFAULT ''",
            "role": "VARCHAR(16) NOT NULL DEFAULT 'customer'",
            "is_active": "TINYINT NOT NULL DEFAULT 1",
            "car_number": "VARCHAR(255) NOT NULL DEFAULT ''",
            "license_plate": "VARCHAR(255) NOT NULL DEFAULT ''",
            "created_at": "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP",
            "updated_at": "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
        },
    )
    cursor.execute("ALTER TABLE users MODIFY COLUMN email VARCHAR(255) NOT NULL")
    cursor.execute("UPDATE users SET phone = '' WHERE phone IS NULL")
    cursor.execute("UPDATE users SET address = '' WHERE address IS NULL")
    cursor.execute("ALTER TABLE users MODIFY COLUMN phone VARCHAR(50) NOT NULL DEFAULT ''")
    cursor.execute("ALTER TABLE users MODIFY COLUMN address VARCHAR(255) NOT NULL DEFAULT ''")

    if "name" in user_columns:
        cursor.execute(
            "UPDATE users SET full_name = name "
            "WHERE (full_name IS NULL OR full_name = '') AND name IS NOT NULL"
        )
    if "pw_hash" in user_columns:
        cursor.execute(
            "UPDATE users SET password_hash = pw_hash "
            "WHERE (password_hash IS NULL OR password_hash = '') "
            "AND pw_hash IS NOT NULL"
        )
        cursor.execute(
            "ALTER TABLE users MODIFY COLUMN pw_hash VARCHAR(255) NULL DEFAULT NULL"
        )
    if "name" in user_columns:
        cursor.execute(
            "ALTER TABLE users MODIFY COLUMN name VARCHAR(60) NULL DEFAULT NULL"
        )

    booking_columns = _add_missing_columns(
        cursor,
        "bookings",
        {
            "customer_id": "INTEGER NOT NULL DEFAULT 0",
            "driver_id": "INTEGER NULL",
            "pickup_location": "VARCHAR(255) NOT NULL DEFAULT ''",
            "dropoff_location": "VARCHAR(255) NOT NULL DEFAULT ''",
            "booking_date": "DATE NULL",
            "booking_time": "TIME NULL",
            "status": "VARCHAR(16) NOT NULL DEFAULT 'Pending'",
            "fare": "DECIMAL(10,2) NOT NULL DEFAULT 0.00",
            "distance_km": "DECIMAL(7,2) NOT NULL DEFAULT 0.00",
            "created_at": "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP",
            "updated_at": "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
        },
    )

    if "pickup" in booking_columns:
        cursor.execute(
            "UPDATE bookings SET pickup_location = pickup "
            "WHERE (pickup_location IS NULL OR pickup_location = '') AND pickup IS NOT NULL"
        )
    if "dropoff" in booking_columns:
        cursor.execute(
            "UPDATE bookings SET dropoff_location = dropoff "
            "WHERE (dropoff_location IS NULL OR dropoff_location = '') AND dropoff IS NOT NULL"
        )
    if "trip_date" in booking_columns:
        cursor.execute(
            "UPDATE bookings SET booking_date = STR_TO_DATE(trip_date, '%Y-%m-%d') "
            "WHERE booking_date IS NULL AND trip_date IS NOT NULL AND trip_date != ''"
        )
    if "trip_time" in booking_columns:
        cursor.execute(
            "UPDATE bookings SET booking_time = STR_TO_DATE(trip_time, '%H:%i') "
            "WHERE booking_time IS NULL AND trip_time IS NOT NULL AND trip_time != ''"
        )
        cursor.execute(
            "ALTER TABLE bookings MODIFY COLUMN trip_time CHAR(5) NULL DEFAULT NULL"
        )
    for column_name, definition in (
        ("pickup", "VARCHAR(120) NULL DEFAULT NULL"),
        ("dropoff", "VARCHAR(120) NULL DEFAULT NULL"),
        ("trip_date", "CHAR(10) NULL DEFAULT NULL"),
    ):
        if column_name in booking_columns:
            cursor.execute(
                "ALTER TABLE bookings MODIFY COLUMN `{}` {}".format(
                    column_name, definition
                )
            )

    cursor.execute(
        "UPDATE bookings SET status = CASE LOWER(status) "
        "WHEN 'pending' THEN 'Pending' WHEN 'assigned' THEN 'Assigned' "
        "WHEN 'confirmed' THEN 'Confirmed' WHEN 'completed' THEN 'Completed' "
        "WHEN 'cancelled' THEN 'Cancelled' ELSE status END"
    )
    cursor.execute(
        "ALTER TABLE bookings MODIFY COLUMN status "
        "VARCHAR(16) NOT NULL DEFAULT 'Pending'"
    )

    # Legacy installations may have a restrictive check that allows only the
    # original three states. Replace it with the complete workflow states.
    cursor.execute(
        """
        SELECT CONSTRAINT_NAME
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
          AND CONSTRAINT_TYPE = 'CHECK' AND CONSTRAINT_NAME = 'chk_status'
        """
    )
    if cursor.fetchone():
        cursor.execute("ALTER TABLE bookings DROP CHECK chk_status")
    cursor.execute(
        """
        SELECT CONSTRAINT_NAME
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
          AND CONSTRAINT_TYPE = 'CHECK' AND CONSTRAINT_NAME = 'chk_status'
        """
    )
    if not cursor.fetchone():
        cursor.execute(
            "ALTER TABLE bookings ADD CONSTRAINT chk_status CHECK "
            "(status IN ('Pending', 'Assigned', 'Confirmed', 'Completed', 'Cancelled'))"
        )

    # Fill missing distances for legacy rides, then apply the current rate only
    # to open, unaccepted offers. Accepted and historical fares remain intact.
    cursor.execute(
        "SELECT id, pickup_location, dropoff_location FROM bookings "
        "WHERE distance_km = 0 AND pickup_location != '' AND dropoff_location != ''"
    )
    for booking in cursor.fetchall():
        try:
            distance_km, _estimated_fare = estimate_trip(
                booking["pickup_location"], booking["dropoff_location"]
            )
        except ValueError:
            continue
        cursor.execute(
            "UPDATE bookings SET distance_km = %s WHERE id = %s AND distance_km = 0",
            (distance_km, booking["id"]),
        )
    cursor.execute(
        """
        UPDATE bookings
        SET fare = ROUND(distance_km * %s, 2)
        WHERE status = 'Pending' AND driver_id IS NULL AND distance_km > 0
        """,
        (FARE_RATE_PER_KM,),
    )

    cursor.execute(
        "SELECT COUNT(*) AS missing FROM bookings "
        "WHERE booking_date IS NULL OR booking_time IS NULL"
    )
    if cursor.fetchone()["missing"]:
        raise RuntimeError(
            "Existing bookings contain invalid or missing trip dates/times. "
            "Correct those rows before restarting the app."
        )
    cursor.execute("ALTER TABLE bookings MODIFY booking_date DATE NOT NULL")
    cursor.execute("ALTER TABLE bookings MODIFY booking_time TIME NOT NULL")

    cursor.execute("SHOW INDEX FROM users")
    user_indexes = cursor.fetchall()
    index_names = {row["Key_name"] for row in user_indexes}
    email_has_unique_index = any(
        row["Column_name"] == "email" and not row["Non_unique"]
        for row in user_indexes
    )
    if not email_has_unique_index:
        cursor.execute(
            "SELECT COUNT(*) AS duplicates FROM ("
            "SELECT LOWER(email) FROM users GROUP BY LOWER(email) HAVING COUNT(*) > 1"
            ") AS duplicate_emails"
        )
        if cursor.fetchone()["duplicates"] == 0:
            cursor.execute("ALTER TABLE users ADD UNIQUE KEY uq_users_email (email)")
    for index_name, statement in (
        ("idx_users_role", "CREATE INDEX idx_users_role ON users (role)"),
        ("idx_users_email", "CREATE INDEX idx_users_email ON users (email)"),
    ):
        if index_name not in index_names:
            cursor.execute(statement)

    cursor.execute("SHOW INDEX FROM bookings")
    booking_indexes = {row["Key_name"] for row in cursor.fetchall()}
    for index_name, statement in (
        ("idx_bookings_customer", "CREATE INDEX idx_bookings_customer ON bookings (customer_id)"),
        ("idx_bookings_driver", "CREATE INDEX idx_bookings_driver ON bookings (driver_id)"),
        (
            "idx_bookings_schedule",
            "CREATE INDEX idx_bookings_schedule ON bookings (booking_date, booking_time, status)",
        ),
    ):
        if index_name not in booking_indexes:
            cursor.execute(statement)


def initialize_database(db_path=None) -> None:
    if not DEFAULT_ADMIN_PASSWORD:
        raise RuntimeError(
            "Set DEFAULT_ADMIN_PASSWORD to a strong admin password before initializing the database."
        )
    database_name = _database_name(db_path)
    with _server_connection() as server:
        with server.cursor() as cursor:
            if db_path is not None:
                cursor.execute("DROP DATABASE IF EXISTS `{}`".format(database_name))
            cursor.execute(
                "CREATE DATABASE IF NOT EXISTS `{}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci".format(
                    database_name
                )
            )
        server.commit()

    with pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=database_name,
        charset="utf8mb4",
        cursorclass=MySQLDictCursor,
        autocommit=False,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTO_INCREMENT,
                    full_name VARCHAR(255) NOT NULL,
                    address VARCHAR(255) NOT NULL DEFAULT '',
                    phone VARCHAR(50) NOT NULL DEFAULT '',
                    email VARCHAR(255) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    role ENUM('customer', 'driver', 'admin') NOT NULL,
                    is_active TINYINT NOT NULL DEFAULT 1,
                    car_number VARCHAR(255) NOT NULL DEFAULT '',
                    license_plate VARCHAR(255) NOT NULL DEFAULT '',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_users_email (email),
                    INDEX idx_users_role (role),
                    INDEX idx_users_email (email)
                ) ENGINE=InnoDB
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTO_INCREMENT,
                    customer_id INTEGER NOT NULL,
                    driver_id INTEGER NULL,
                    pickup_location VARCHAR(255) NOT NULL,
                    dropoff_location VARCHAR(255) NOT NULL,
                    booking_date DATE NOT NULL,
                    booking_time TIME NOT NULL,
                    status ENUM('Pending', 'Assigned', 'Confirmed', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Pending',
                    fare DECIMAL(10,2) NOT NULL DEFAULT 0.00,
                    distance_km DECIMAL(7,2) NOT NULL DEFAULT 0.00,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (customer_id) REFERENCES users(id),
                    FOREIGN KEY (driver_id) REFERENCES users(id),
                    INDEX idx_bookings_customer (customer_id),
                    INDEX idx_bookings_driver (driver_id),
                    INDEX idx_bookings_schedule (booking_date, booking_time, status)
                ) ENGINE=InnoDB
                """
            )

            _migrate_existing_schema(cursor)

            legacy_admin = cursor.execute(
                "SELECT id FROM users WHERE LOWER(email) = %s AND role = 'admin'",
                (LEGACY_ADMIN_EMAIL,),
            )
            legacy_admin = cursor.fetchone()
            cursor.execute(
                "SELECT id, role FROM users WHERE LOWER(email) = %s",
                (DEFAULT_ADMIN_EMAIL,),
            )
            default_account = cursor.fetchone()

            if legacy_admin is not None:
                if default_account is not None and default_account["id"] != legacy_admin["id"]:
                    if default_account["role"] != "admin":
                        raise ValueError("{} is already used by a non-admin account.".format(DEFAULT_ADMIN_EMAIL))
                    cursor.execute(
                        "UPDATE users SET password_hash = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                        (hash_password(DEFAULT_ADMIN_PASSWORD), default_account["id"]),
                    )
                else:
                    cursor.execute(
                        "UPDATE users SET email = %s, password_hash = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                        (DEFAULT_ADMIN_EMAIL, hash_password(DEFAULT_ADMIN_PASSWORD), legacy_admin["id"]),
                    )
            elif default_account is None:
                cursor.execute(
                    "INSERT INTO users "
                    "(full_name, address, phone, email, password_hash, role) "
                    "VALUES (%s, '', '', %s, %s, 'admin')",
                    (
                        "System Admin",
                        DEFAULT_ADMIN_EMAIL,
                        hash_password(DEFAULT_ADMIN_PASSWORD),
                    ),
                )
            elif default_account["role"] != "admin":
                raise ValueError(
                    "{} is already used by a non-admin account.".format(
                        DEFAULT_ADMIN_EMAIL
                    )
                )
        connection.commit()


class MySQLRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            if key < 0:
                key = len(self) + key
            return list(self.values())[key]
        return super().__getitem__(key)


class MySQLDictCursor(DictCursor):
    def _conv_row(self, data):
        if self.description is None:
            return MySQLRow()
        columns = [column[0] for column in self.description]
        return MySQLRow(zip(columns, data))
