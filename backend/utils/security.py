import hashlib
import hmac
import os


_ITERATIONS = 200_000
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    salt = os.urandom(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        _ITERATIONS, salt.hex(), digest.hex()
    )


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        parts = encoded_hash.split("$")
        if len(parts) == 3 and parts[0] == "scrypt":
            algorithm, salt_hex, digest_hex = parts
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
            actual = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt,
                n=2**14,
                r=8,
                p=1,
                dklen=len(expected),
                maxmem=64 * 1024 * 1024,
            )
            return hmac.compare_digest(actual, expected)
        if len(parts) == 3:
            algorithm, salt_hex, digest_hex = parts
            iterations = _ITERATIONS
            salt = salt_hex.encode("utf-8")
        else:
            algorithm, iterations, salt_hex, digest_hex = parts
            salt = bytes.fromhex(salt_hex)
        if algorithm != "pbkdf2_sha256":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            int(iterations),
        )
    except (AttributeError, TypeError, ValueError):
        return False
    return hmac.compare_digest(actual, expected)