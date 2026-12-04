"""Tes kode pemulihan password (lupa password)."""

from app.security import (
    generate_recovery_code,
    hash_password,
    normalize_recovery_code,
    verify_password,
)


def test_format_kode_pemulihan_mudah_dibaca():
    code = generate_recovery_code()
    assert code.startswith("SF-")
    assert len(code) == 12
    assert code[3:7].isalnum() and code[8:].isalnum()
    assert "0" not in code and "O" not in code
    assert "1" not in code and "I" not in code and "L" not in code


def test_normalisasi_kode_menerima_spasi_dan_huruf_kecil():
    assert normalize_recovery_code(" sf-7k2m-9qx4 ") == "7K2M9QX4"
    assert normalize_recovery_code("7k2m9qx4") == "7K2M9QX4"
    assert normalize_recovery_code("SF 7K2M 9QX4") == "7K2M9QX4"


def test_hash_kode_bisa_diverifikasi_tapi_tidak_menyimpan_teks_asli():
    code = generate_recovery_code()
    stored = hash_password(normalize_recovery_code(code))
    assert code not in stored
    assert verify_password(normalize_recovery_code(code), stored)
    assert not verify_password(normalize_recovery_code("SF-AAAA-BBBB"), stored)


def test_kode_baru_selalu_berbeda():
    codes = {generate_recovery_code() for _ in range(50)}
    assert len(codes) == 50
