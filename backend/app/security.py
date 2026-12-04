"""Hash password memakai PBKDF2 (stdlib, tanpa dependency tambahan)."""

import hashlib
import hmac
import re
import secrets

ROUNDS = 120_000

# Tanpa huruf/angka yang mirip (0/O, 1/I/L) supaya kode mudah diketik dari HP.
RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ROUNDS
    ).hex()
    return f"pbkdf2_sha256${ROUNDS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt, digest = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(rounds)
        ).hex()
        return hmac.compare_digest(candidate, digest)
    except (ValueError, TypeError):
        return False


def generate_recovery_code() -> str:
    """Kode pemulihan ramah dibaca, contoh: SF-7K2M-9QX4."""
    groups = [
        "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
        for _ in range(2)
    ]
    return "SF-" + "-".join(groups)


def normalize_recovery_code(value: str) -> str:
    """Buang spasi/tanda hubung dan prefix SF sebelum di-hash/diverifikasi."""
    cleaned = re.sub(r"[^A-Z0-9]", "", (value or "").upper())
    if cleaned.startswith("SF"):
        cleaned = cleaned[2:]
    return cleaned
