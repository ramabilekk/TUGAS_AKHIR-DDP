"""Local authentication and password hashing helpers for SakuPintar."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from typing import Optional, Tuple

from src import database as db

# ==============================================================================
# MODUL: src/auth.py
# Deskripsi: Menangani keamanan autentikasi lokal multi-pengguna:
#            - Hashing kata sandi dengan PBKDF2-HMAC-SHA256 + salt acak 16 byte
#            - Verifikasi aman terhadap timing attack (hmac.compare_digest)
#            - Validasi & alur Registrasi, Login, dan Ubah Kata Sandi
# Catatan konsep DDP: Tidak ada fungsi rekursif; seluruh validasi memakai
#            percabangan (if) dan ekspresi reguler (regex).
# ==============================================================================

# Jumlah iterasi PBKDF2 untuk memperlambat serangan brute-force
_PBKDF2_ITERATIONS = 120_000
# Pola regex username: hanya huruf, angka, titik, underscore, atau strip (3-32 karakter)
_USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


# Menghasilkan hash kata sandi beserta salt acak (atau memakai salt lama saat verifikasi)
def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    )
    return dk.hex(), salt_hex


# Memverifikasi kecocokan kata sandi input terhadap hash & salt di database
# hmac.compare_digest dipakai agar waktu perbandingan konstan (anti timing-attack)
def verify_password(password: str, password_hash: str, salt: str) -> bool:
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, password_hash)


# Fitur Registrasi: validasi input, cek duplikasi username, hash password, lalu simpan user
# Mengembalikan tuple (berhasil: bool, pesan: str, data_user: dict | None)
def register_user(
    username: str,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> Tuple[bool, str, Optional[dict]]:
    # Normalisasi input agar konsisten (hapus spasi tepi, huruf kecil untuk username/email)
    clean_user = username.strip().lower()
    clean_name = full_name.strip()
    clean_email = email.strip().lower()

    # Validasi berurutan dengan early-return jika ada syarat tidak terpenuhi
    if not _USERNAME_REGEX.match(clean_user):
        return False, "Username harus 3–32 karakter (huruf, angka, titik, garis bawah, atau strip).", None
    if len(clean_name) < 2:
        return False, "Nama lengkap minimal 2 karakter.", None
    if len(password) < 6:
        return False, "Kata sandi minimal 6 karakter.", None
    if password != confirm_password:
        return False, "Konfirmasi kata sandi tidak cocok.", None

    # Pastikan username belum dipakai pengguna lain
    if db.get_user_by_username(clean_user) is not None:
        return False, f"Username '@{clean_user}' sudah terdaftar. Silakan gunakan username lain.", None

    # Hash kata sandi dengan salt unik baru, lalu buat record user + 4 dompet default
    pwd_hash, salt = hash_password(password)
    user = db.create_user(
        username=clean_user,
        full_name=clean_name,
        email=clean_email,
        password_hash=pwd_hash,
        password_salt=salt,
    )
    return True, "Akun berhasil dibuat! Selamat datang di SakuPintar.", user


# Fitur Login: mencari user berdasarkan username lalu mencocokkan hash kata sandi
def authenticate_user(username: str, password: str) -> Tuple[bool, str, Optional[dict]]:
    clean_user = username.strip().lower()
    if not clean_user or not password:
        return False, "Masukkan username dan kata sandi.", None

    user = db.get_user_by_username(clean_user)
    if user is None:
        return False, "Username tidak ditemukan.", None

    if not verify_password(password, user["password_hash"], user["password_salt"]):
        return False, "Kata sandi salah. Silakan coba lagi.", None

    return True, f"Selamat datang kembali, {user['full_name']}!", user


# Fitur Ubah Kata Sandi: verifikasi sandi lama, validasi sandi baru, lalu simpan hash baru
def change_user_password(
    user_id: int,
    old_password: str,
    new_password: str,
    confirm_password: str,
) -> Tuple[bool, str]:
    user = db.get_user_by_id(user_id)
    if user is None:
        return False, "Pengguna tidak ditemukan."
    if not verify_password(old_password, user["password_hash"], user["password_salt"]):
        return False, "Kata sandi lama tidak sesuai."
    if len(new_password) < 6:
        return False, "Kata sandi baru minimal 6 karakter."
    if new_password != confirm_password:
        return False, "Konfirmasi kata sandi baru tidak cocok."

    pwd_hash, salt = hash_password(new_password)
    db.update_user_password(user_id, pwd_hash, salt)
    return True, "Kata sandi berhasil diperbarui."
