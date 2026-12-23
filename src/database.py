"""SQLite persistence layer for SakuPintar v3.0 (multi-user local storage)."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from src.models import (
    BudgetStrategy,
    DebtType,
    ExpenseCategory,
    PaymentMethod,
    SavingsGoalCategory,
    SubscriptionCycle,
    current_cycle_month_key,
    resolve_payday_cycle,
    shift_month_key,
)

# ==============================================================================
# MODUL: src/database.py
# Deskripsi: Lapisan persistensi database SQLite lokal (multi-pengguna).
#            Mengelola 13 tabel (users, expenses, monthly_budgets, wallets,
#            custom_wallets, cashflow_entries, savings_goals, savings_history,
#            recurring_templates, subscriptions, debts, net_worth_snapshots,
#            custom_categories), transaksi CRUD, kalkulasi Net Worth,
#            auto-log tagihan rutin, Backup/Restore JSON, dan pengisian Data Demo.
# Catatan konsep DDP: Tidak ada fungsi rekursif; iterasi data memakai for loop
#            dan seluruh query memakai parameter '?' (anti SQL injection).
# ==============================================================================

# Lokasi file SQLite default di root folder proyek
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "sakupintar.db"


# Mengembalikan path DB aktif (bisa di-override lewat env SAKUPINTAR_DB_PATH saat unit test)
def get_db_path() -> Path:
    env_path = os.environ.get("SAKUPINTAR_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


# Context manager koneksi SQLite: otomatis mengaktifkan Foreign Key, commit saat sukses,
# rollback jika terjadi error, dan selalu menutup koneksi di blok finally
@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(get_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create all SQLite tables if they do not exist."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                theme TEXT DEFAULT 'dark',
                language TEXT DEFAULT 'id',
                currency TEXT DEFAULT 'IDR',
                privacy_mode INTEGER DEFAULT 0,
                payday_start_day INTEGER DEFAULT 1,
                rollover_enabled INTEGER DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                amount INTEGER NOT NULL,
                category TEXT NOT NULL,
                custom_category TEXT DEFAULT '',
                payment_method TEXT NOT NULL,
                expense_date TEXT NOT NULL,
                month_key TEXT NOT NULL,
                note TEXT DEFAULT '',
                receipt_b64 TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS monthly_budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                month_key TEXT NOT NULL,
                monthly_income INTEGER NOT NULL DEFAULT 0,
                strategy TEXT NOT NULL DEFAULT 'BALANCED_50_30_20',
                savings_target INTEGER NOT NULL DEFAULT 0,
                needs_percent INTEGER NOT NULL DEFAULT 50,
                wants_percent INTEGER NOT NULL DEFAULT 30,
                savings_percent INTEGER NOT NULL DEFAULT 20,
                category_budgets_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, month_key),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS wallets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                payment_method TEXT NOT NULL,
                balance INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, payment_method),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS custom_wallets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                icon TEXT DEFAULT '🏦',
                balance INTEGER NOT NULL DEFAULT 0,
                note TEXT DEFAULT '',
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS cashflow_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                entry_type TEXT NOT NULL,
                title TEXT NOT NULL,
                amount INTEGER NOT NULL,
                target_wallet TEXT NOT NULL,
                source_wallet TEXT DEFAULT '',
                entry_date TEXT NOT NULL,
                month_key TEXT NOT NULL,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS savings_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                target_amount INTEGER NOT NULL,
                saved_amount INTEGER NOT NULL DEFAULT 0,
                category TEXT NOT NULL DEFAULT 'EMERGENCY',
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS savings_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                goal_id INTEGER NOT NULL,
                tx_type TEXT NOT NULL,
                amount INTEGER NOT NULL,
                note TEXT DEFAULT '',
                tx_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (goal_id) REFERENCES savings_goals(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS recurring_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                amount INTEGER NOT NULL,
                category TEXT NOT NULL DEFAULT 'BILLS',
                payment_method TEXT NOT NULL DEFAULT 'TRANSFER',
                due_day INTEGER NOT NULL DEFAULT 1,
                auto_log INTEGER NOT NULL DEFAULT 0,
                last_logged_month TEXT DEFAULT '',
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                amount INTEGER NOT NULL,
                billing_cycle TEXT NOT NULL DEFAULT 'MONTHLY',
                renewal_day INTEGER NOT NULL DEFAULT 1,
                category TEXT NOT NULL DEFAULT 'ENTERTAINMENT',
                payment_method TEXT NOT NULL DEFAULT 'QRIS',
                active INTEGER NOT NULL DEFAULT 1,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                person_name TEXT NOT NULL,
                debt_type TEXT NOT NULL DEFAULT 'OWED_TO_ME',
                amount INTEGER NOT NULL,
                due_date TEXT NOT NULL,
                settled INTEGER NOT NULL DEFAULT 0,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS net_worth_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                month_key TEXT NOT NULL,
                total_assets INTEGER NOT NULL DEFAULT 0,
                total_liabilities INTEGER NOT NULL DEFAULT 0,
                net_worth INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, month_key),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS custom_categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                parent_category TEXT NOT NULL DEFAULT 'OTHER',
                icon TEXT DEFAULT '🏷️',
                UNIQUE(user_id, name),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )


# Mengembalikan timestamp waktu saat ini dalam format ISO-8601 (hingga detik)
def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Users & Preferences (Manajemen Akun & Preferensi Pengguna)
# ---------------------------------------------------------------------------

# Membuat pengguna baru sekaligus menginisialisasi 4 dompet default bersaldo 0
def create_user(
    username: str,
    full_name: str,
    email: str,
    password_hash: str,
    password_salt: str,
) -> dict:
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO users (username, full_name, email, password_hash, password_salt, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (username, full_name, email, password_hash, password_salt, now),
        )
        user_id = cur.lastrowid
        # Initialize default 4 wallets (QRIS, CASH, TRANSFER, CARD)
        for pm in PaymentMethod:
            conn.execute(
                """
                INSERT OR IGNORE INTO wallets (user_id, payment_method, balance, updated_at)
                VALUES (?, ?, 0, ?)
                """,
                (user_id, pm.name, now),
            )
    return get_user_by_id(int(user_id))  # type: ignore[return-value]


# Mencari satu record pengguna berdasarkan username
def get_user_by_username(username: str) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None


# Mencari satu record pengguna berdasarkan ID primer
def get_user_by_id(user_id: int) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


# Memperbarui preferensi pengguna menggunakan whitelist kolom agar aman
# CATATAN BUG: Daftar 'allowed' di bawah menggunakan huruf kapital (mis. 'Theme', 'Currency'),
# sedangkan pemanggil di app.py / budget_view.py / settings_view.py mengirim huruf kecil
# (mis. theme=..., currency=...). Akibatnya dict 'updates' selalu kosong & perubahan tidak tersimpan!
def update_user_preferences(user_id: int, **kwargs: Any) -> dict:
    allowed = {
        "Full_Name",
        "Email",
        "Theme",
        "Language",
        "Currency",
        "Privacy_mode",
        "Payday_start_day",
        "Rollover_enabled",
    }
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if updates:
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [user_id]
        with get_conn() as conn:
            conn.execute(f"UPDATE users SET {cols} WHERE id = ?", vals)
    return get_user_by_id(user_id)  # type: ignore[return-value]


def update_user_password(user_id: int, password_hash: str, password_salt: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
            (password_hash, password_salt, user_id),
        )


# ---------------------------------------------------------------------------
# Expenses
# ---------------------------------------------------------------------------

# Menambah transaksi pengeluaran baru; jika deduct_wallet=True maka saldo dompet ikut dipotong
# memakai pola UPSERT (INSERT ... ON CONFLICT DO UPDATE) dan dijaga minimal 0 dengan MAX(0, ...)
def add_expense(
    user_id: int,
    title: str,
    amount: int,
    category: str,
    payment_method: str,
    expense_date: str,
    note: str = "",
    receipt_b64: str = "",
    custom_category: str = "",
    deduct_wallet: bool = True,
) -> int:
    clean_amount = max(1, int(amount))
    month_key = expense_date[:7]
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO expenses
            (user_id, title, amount, category, custom_category, payment_method, expense_date, month_key, note, receipt_b64, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title.strip()[:80],
                clean_amount,
                ExpenseCategory.from_key(category).name,
                custom_category.strip()[:40],
                PaymentMethod.from_key(payment_method).name,
                expense_date,
                month_key,
                note.strip()[:250],
                receipt_b64,
                now,
            ),
        )
        if deduct_wallet:
            conn.execute(
                """
                INSERT INTO wallets (user_id, payment_method, balance, updated_at)
                VALUES (?, ?, 0, ?)
                ON CONFLICT(user_id, payment_method) DO UPDATE SET
                    balance = MAX(0, balance - ?),
                    updated_at = ?
                """,
                (user_id, PaymentMethod.from_key(payment_method).name, now, clean_amount, now),
            )
        return int(cur.lastrowid)


# Mengubah detail transaksi pengeluaran; jika receipt_b64=None foto struk lama dipertahankan
# Catatan: fungsi ini belum menyesuaikan selisih saldo dompet saat nominal/metode diubah
def update_expense(
    user_id: int,
    expense_id: int,
    title: str,
    amount: int,
    category: str,
    payment_method: str,
    expense_date: str,
    note: str = "",
    receipt_b64: Optional[str] = None,
    custom_category: str = "",
) -> None:
    clean_amount = max(1, int(amount))
    month_key = expense_date[:7]
    with get_conn() as conn:
        if receipt_b64 is None:
            conn.execute(
                """
                UPDATE expenses
                SET title = ?, amount = ?, category = ?, custom_category = ?,
                    payment_method = ?, expense_date = ?, month_key = ?, note = ?
                WHERE id = ? AND user_id = ?
                """,
                (
                    title.strip()[:80],
                    clean_amount,
                    ExpenseCategory.from_key(category).name,
                    custom_category.strip()[:40],
                    PaymentMethod.from_key(payment_method).name,
                    expense_date,
                    month_key,
                    note.strip()[:250],
                    expense_id,
                    user_id,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE expenses
                SET title = ?, amount = ?, category = ?, custom_category = ?,
                    payment_method = ?, expense_date = ?, month_key = ?, note = ?, receipt_b64 = ?
                WHERE id = ? AND user_id = ?
                """,
                (
                    title.strip()[:80],
                    clean_amount,
                    ExpenseCategory.from_key(category).name,
                    custom_category.strip()[:40],
                    PaymentMethod.from_key(payment_method).name,
                    expense_date,
                    month_key,
                    note.strip()[:250],
                    receipt_b64,
                    expense_id,
                    user_id,
                ),
            )


# Menghapus transaksi; jika refund_wallet=True maka nominal dikembalikan ke saldo dompet terkait
def delete_expense(user_id: int, expense_id: int, refund_wallet: bool = False) -> None:
    with get_conn() as conn:
        if refund_wallet:
            row = conn.execute(
                "SELECT amount, payment_method FROM expenses WHERE id = ? AND user_id = ?",
                (expense_id, user_id),
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE wallets SET balance = balance + ?, updated_at = ? WHERE user_id = ? AND payment_method = ?",
                    (row["amount"], _now_iso(), user_id, row["payment_method"]),
                )
        conn.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user_id))


# Mengambil seluruh transaksi milik pengguna, diurutkan dari tanggal & ID terbaru
def list_expenses(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY expense_date DESC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


# Mengambil transaksi dalam rentang siklus gajian tertentu (mis. 25 Nov - 24 Des)
def list_expenses_in_cycle(user_id: int, month_key: str, payday_start_day: int = 1) -> List[dict]:
    cycle = resolve_payday_cycle(month_key, payday_start_day)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM expenses
            WHERE user_id = ? AND expense_date >= ? AND expense_date <= ?
            ORDER BY expense_date DESC, id DESC
            """,
            (user_id, cycle.start_date.isoformat(), cycle.end_date.isoformat()),
        ).fetchall()
        return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Custom Categories
# ---------------------------------------------------------------------------

def list_custom_categories(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM custom_categories WHERE user_id = ? ORDER BY name ASC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_custom_category(user_id: int, name: str, parent_category: str = "OTHER", icon: str = "🏷️") -> None:
    clean = name.strip()[:32]
    if not clean:
        return
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO custom_categories (user_id, name, parent_category, icon)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, clean, ExpenseCategory.from_key(parent_category).name, icon or "🏷️"),
        )


def delete_custom_category(user_id: int, cat_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM custom_categories WHERE id = ? AND user_id = ?", (cat_id, user_id))


# ---------------------------------------------------------------------------
# Monthly Budgets
# ---------------------------------------------------------------------------

def get_budget(user_id: int, month_key: str) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM monthly_budgets WHERE user_id = ? AND month_key = ?",
            (user_id, month_key),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["category_budgets"] = json.loads(d.get("category_budgets_json") or "{}")
        except json.JSONDecodeError:
            d["category_budgets"] = {}
        return d


def list_budgets(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM monthly_budgets WHERE user_id = ? ORDER BY month_key DESC",
            (user_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["category_budgets"] = json.loads(d.get("category_budgets_json") or "{}")
            except json.JSONDecodeError:
                d["category_budgets"] = {}
            out.append(d)
        return out


# Menyimpan atau memperbarui anggaran bulanan (UPSERT berdasarkan pasangan unik user_id + month_key)
# Peta plafon per kategori disimpan sebagai JSON string di kolom category_budgets_json
def upsert_budget(
    user_id: int,
    month_key: str,
    monthly_income: int,
    strategy: str,
    savings_target: int,
    needs_percent: int,
    wants_percent: int,
    savings_percent: int,
    category_budgets: Dict[str, int],
) -> dict:
    now = _now_iso()
    cat_json = json.dumps({k: max(0, int(v)) for k, v in category_budgets.items()})
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO monthly_budgets
            (user_id, month_key, monthly_income, strategy, savings_target, needs_percent, wants_percent, savings_percent, category_budgets_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, month_key) DO UPDATE SET
                monthly_income = excluded.monthly_income,
                strategy = excluded.strategy,
                savings_target = excluded.savings_target,
                needs_percent = excluded.needs_percent,
                wants_percent = excluded.wants_percent,
                savings_percent = excluded.savings_percent,
                category_budgets_json = excluded.category_budgets_json,
                updated_at = excluded.updated_at
            """,
            (
                user_id,
                month_key,
                max(0, int(monthly_income)),
                BudgetStrategy.from_key(strategy).name,
                max(0, int(savings_target)),
                int(needs_percent),
                int(wants_percent),
                int(savings_percent),
                cat_json,
                now,
            ),
        )
    return get_budget(user_id, month_key)  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Wallets, Custom Wallets & Cashflow
# ---------------------------------------------------------------------------

def get_wallet_balances(user_id: int) -> Dict[str, int]:
    now = _now_iso()
    with get_conn() as conn:
        for pm in PaymentMethod:
            conn.execute(
                "INSERT OR IGNORE INTO wallets (user_id, payment_method, balance, updated_at) VALUES (?, ?, 0, ?)",
                (user_id, pm.name, now),
            )
        rows = conn.execute(
            "SELECT payment_method, balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        return {r["payment_method"]: int(r["balance"]) for r in rows}


def set_wallet_balance(user_id: int, payment_method: str, balance: int) -> None:
    pm = PaymentMethod.from_key(payment_method).name
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO wallets (user_id, payment_method, balance, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, payment_method) DO UPDATE SET
                balance = excluded.balance,
                updated_at = excluded.updated_at
            """,
            (user_id, pm, max(0, int(balance)), now),
        )


def list_custom_wallets(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM custom_wallets WHERE user_id = ? ORDER BY id ASC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_custom_wallet(user_id: int, name: str, balance: int = 0, icon: str = "🏦", note: str = "") -> int:
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO custom_wallets (user_id, name, icon, balance, note, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, name.strip()[:40], icon or "🏦", max(0, int(balance)), note.strip()[:120], now),
        )
        return int(cur.lastrowid)


def update_custom_wallet_balance(user_id: int, wallet_id: int, balance: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE custom_wallets SET balance = ?, updated_at = ? WHERE id = ? AND user_id = ?",
            (max(0, int(balance)), _now_iso(), wallet_id, user_id),
        )


def delete_custom_wallet(user_id: int, wallet_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM custom_wallets WHERE id = ? AND user_id = ?", (wallet_id, user_id))


# Mencatat pemasukan baru ke cashflow_entries dan langsung menambah saldo dompet tujuan
def record_income(
    user_id: int,
    title: str,
    amount: int,
    target_wallet: str,
    entry_date: str,
    note: str = "",
) -> int:
    amt = max(1, int(amount))
    pm = PaymentMethod.from_key(target_wallet).name
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO cashflow_entries
            (user_id, entry_type, title, amount, target_wallet, source_wallet, entry_date, month_key, note, created_at)
            VALUES (?, 'INCOME', ?, ?, ?, '', ?, ?, ?, ?)
            """,
            (user_id, title.strip()[:60], amt, pm, entry_date, entry_date[:7], note.strip()[:120], now),
        )
        conn.execute(
            """
            INSERT INTO wallets (user_id, payment_method, balance, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, payment_method) DO UPDATE SET
                balance = balance + ?,
                updated_at = ?
            """,
            (user_id, pm, amt, now, amt, now),
        )
        return int(cur.lastrowid)


# Mencatat transfer antar dompet: membuat log TRANSFER lalu mengurangi dompet asal & menambah tujuan
def record_transfer(
    user_id: int,
    source_wallet: str,
    target_wallet: str,
    amount: int,
    entry_date: str,
    note: str = "",
) -> int:
    amt = max(1, int(amount))
    src_pm = PaymentMethod.from_key(source_wallet).name
    dst_pm = PaymentMethod.from_key(target_wallet).name
    now = _now_iso()
    title = f"{PaymentMethod.from_key(src_pm).label_id} → {PaymentMethod.from_key(dst_pm).label_id}"
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO cashflow_entries
            (user_id, entry_type, title, amount, target_wallet, source_wallet, entry_date, month_key, note, created_at)
            VALUES (?, 'TRANSFER', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title, amt, dst_pm, src_pm, entry_date, entry_date[:7], note.strip()[:120], now),
        )
        conn.execute(
            "UPDATE wallets SET balance = MAX(0, balance - ?), updated_at = ? WHERE user_id = ? AND payment_method = ?",
            (amt, now, user_id, src_pm),
        )
        conn.execute(
            "UPDATE wallets SET balance = balance + ?, updated_at = ? WHERE user_id = ? AND payment_method = ?",
            (amt, now, user_id, dst_pm),
        )
        return int(cur.lastrowid)


def list_cashflow(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM cashflow_entries WHERE user_id = ? ORDER BY entry_date DESC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_cashflow(user_id: int, entry_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM cashflow_entries WHERE id = ? AND user_id = ?", (entry_id, user_id))


# ---------------------------------------------------------------------------
# Savings Goals & History
# ---------------------------------------------------------------------------

def list_savings_goals(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM savings_goals WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_savings_goal(
    user_id: int,
    title: str,
    target_amount: int,
    saved_amount: int = 0,
    category: str = "EMERGENCY",
    note: str = "",
) -> int:
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO savings_goals (user_id, title, target_amount, saved_amount, category, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title.strip()[:60],
                max(1, int(target_amount)),
                max(0, int(saved_amount)),
                SavingsGoalCategory.from_key(category).name,
                note.strip()[:160],
                now,
            ),
        )
        goal_id = int(cur.lastrowid)
        if saved_amount > 0:
            conn.execute(
                """
                INSERT INTO savings_history (user_id, goal_id, tx_type, amount, note, tx_date, created_at)
                VALUES (?, ?, 'DEPOSIT', ?, 'Saldo awal', ?, ?)
                """,
                (user_id, goal_id, int(saved_amount), date.today().isoformat(), now),
            )
        return goal_id


# Menambah atau menarik dana dari Celengan Impian sekaligus mencatat riwayat di savings_history
def mutate_savings_goal(user_id: int, goal_id: int, amount: int, is_deposit: bool, note: str = "") -> None:
    amt = max(1, int(amount))
    now = _now_iso()
    tx_type = "DEPOSIT" if is_deposit else "WITHDRAW"
    with get_conn() as conn:
        row = conn.execute(
            "SELECT saved_amount FROM savings_goals WHERE id = ? AND user_id = ?",
            (goal_id, user_id),
        ).fetchone()
        if not row:
            return
        new_saved = int(row["saved_amount"]) + amt if is_deposit else max(0, int(row["saved_amount"]) - amt)
        conn.execute(
            "UPDATE savings_goals SET saved_amount = ? WHERE id = ? AND user_id = ?",
            (new_saved, goal_id, user_id),
        )
        conn.execute(
            """
            INSERT INTO savings_history (user_id, goal_id, tx_type, amount, note, tx_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, goal_id, tx_type, amt, note.strip()[:120], date.today().isoformat(), now),
        )


def delete_savings_goal(user_id: int, goal_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM savings_goals WHERE id = ? AND user_id = ?", (goal_id, user_id))


def list_savings_history(user_id: int, goal_id: Optional[int] = None) -> List[dict]:
    with get_conn() as conn:
        if goal_id is not None:
            rows = conn.execute(
                """
                SELECT h.*, g.title AS goal_title
                FROM savings_history h
                JOIN savings_goals g ON g.id = h.goal_id
                WHERE h.user_id = ? AND h.goal_id = ?
                ORDER BY h.tx_date DESC, h.id DESC
                """,
                (user_id, goal_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT h.*, g.title AS goal_title
                FROM savings_history h
                JOIN savings_goals g ON g.id = h.goal_id
                WHERE h.user_id = ?
                ORDER BY h.tx_date DESC, h.id DESC
                LIMIT 60
                """,
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Recurring Templates & Auto-Log
# ---------------------------------------------------------------------------

def list_recurring_templates(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM recurring_templates WHERE user_id = ? ORDER BY due_day ASC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_recurring_template(
    user_id: int,
    title: str,
    amount: int,
    category: str = "BILLS",
    payment_method: str = "TRANSFER",
    due_day: int = 1,
    auto_log: bool = False,
    note: str = "",
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO recurring_templates
            (user_id, title, amount, category, payment_method, due_day, auto_log, last_logged_month, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?)
            """,
            (
                user_id,
                title.strip()[:60],
                max(1, int(amount)),
                ExpenseCategory.from_key(category).name,
                PaymentMethod.from_key(payment_method).name,
                max(1, min(28, int(due_day))),
                1 if auto_log else 0,
                note.strip()[:160],
                _now_iso(),
            ),
        )
        return int(cur.lastrowid)


def toggle_recurring_auto_log(user_id: int, template_id: int, auto_log: bool) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE recurring_templates SET auto_log = ? WHERE id = ? AND user_id = ?",
            (1 if auto_log else 0, template_id, user_id),
        )


def delete_recurring_template(user_id: int, template_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM recurring_templates WHERE id = ? AND user_id = ?", (template_id, user_id))


def run_auto_log_recurring_bills(user_id: int, today: Optional[date] = None) -> List[str]:
    """Automatically log recurring bills whose due_day <= today.day and not yet logged this month."""
    ref = today or date.today()
    month_key = f"{ref.year:04d}-{ref.month:02d}"
    logged_titles: List[str] = []
    templates = list_recurring_templates(user_id)
    # Iterasi setiap template tagihan rutin; lewati yang nonaktif atau sudah dicatat bulan ini
    for tpl in templates:
        if not tpl.get("auto_log"):
            continue
        if tpl.get("last_logged_month") == month_key:
            continue
        if ref.day >= int(tpl.get("due_day", 1)):
            add_expense(
                user_id=user_id,
                title=tpl["title"],
                amount=int(tpl["amount"]),
                category=tpl["category"],
                payment_method=tpl["payment_method"],
                expense_date=ref.isoformat(),
                note=(tpl.get("note") or "") + " #rutin",
                deduct_wallet=True,
            )
            with get_conn() as conn:
                conn.execute(
                    "UPDATE recurring_templates SET last_logged_month = ? WHERE id = ? AND user_id = ?",
                    (month_key, tpl["id"], user_id),
                )
            logged_titles.append(tpl["title"])
    return logged_titles


# ---------------------------------------------------------------------------
# Subscriptions (v3.0)
# ---------------------------------------------------------------------------

def list_subscriptions(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM subscriptions WHERE user_id = ? ORDER BY active DESC, renewal_day ASC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_subscription(
    user_id: int,
    name: str,
    amount: int,
    billing_cycle: str = "MONTHLY",
    renewal_day: int = 1,
    category: str = "ENTERTAINMENT",
    payment_method: str = "QRIS",
    note: str = "",
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO subscriptions
            (user_id, name, amount, billing_cycle, renewal_day, category, payment_method, active, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                user_id,
                name.strip()[:60],
                max(1, int(amount)),
                SubscriptionCycle.from_key(billing_cycle).name,
                max(1, min(31, int(renewal_day))),
                ExpenseCategory.from_key(category).name,
                PaymentMethod.from_key(payment_method).name,
                note.strip()[:160],
                _now_iso(),
            ),
        )
        return int(cur.lastrowid)


def toggle_subscription_active(user_id: int, sub_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE subscriptions SET active = CASE WHEN active = 1 THEN 0 ELSE 1 END WHERE id = ? AND user_id = ?",
            (sub_id, user_id),
        )


def delete_subscription(user_id: int, sub_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM subscriptions WHERE id = ? AND user_id = ?", (sub_id, user_id))


# ---------------------------------------------------------------------------
# Debts / Receivables
# ---------------------------------------------------------------------------

def list_debts(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM debts WHERE user_id = ? ORDER BY settled ASC, due_date ASC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_debt(
    user_id: int,
    person_name: str,
    debt_type: str,
    amount: int,
    due_date: str,
    note: str = "",
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO debts (user_id, person_name, debt_type, amount, due_date, settled, note, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                user_id,
                person_name.strip()[:60],
                DebtType.from_key(debt_type).name,
                max(1, int(amount)),
                due_date,
                note.strip()[:160],
                _now_iso(),
            ),
        )
        return int(cur.lastrowid)


def toggle_debt_settled(user_id: int, debt_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE debts SET settled = CASE WHEN settled = 1 THEN 0 ELSE 1 END WHERE id = ? AND user_id = ?",
            (debt_id, user_id),
        )


def delete_debt(user_id: int, debt_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM debts WHERE id = ? AND user_id = ?", (debt_id, user_id))


# ---------------------------------------------------------------------------
# Net Worth Snapshots (v3.0)
# ---------------------------------------------------------------------------

# Menghitung ringkasan Kekayaan Bersih (Net Worth) secara real-time:
# Total Aset = (Dompet Utama + Dompet Kustom) + Celengan Impian + Piutang Belum Lunas
# Net Worth  = Total Aset - Utang Belum Lunas
def compute_current_net_worth(user_id: int) -> Dict[str, int]:
    wallets = get_wallet_balances(user_id)
    custom_wallets = list_custom_wallets(user_id)
    goals = list_savings_goals(user_id)
    debts = list_debts(user_id)

    wallet_total = sum(wallets.values()) + sum(int(w["balance"]) for w in custom_wallets)
    savings_total = sum(int(g["saved_amount"]) for g in goals)
    receivables = sum(int(d["amount"]) for d in debts if not d["settled"] and d["debt_type"] == DebtType.OWED_TO_ME.name)
    liabilities = sum(int(d["amount"]) for d in debts if not d["settled"] and d["debt_type"] == DebtType.I_OWE.name)

    total_assets = wallet_total + savings_total + receivables
    net_worth = total_assets - liabilities
    return {
        "wallet_total": wallet_total,
        "savings_total": savings_total,
        "receivables": receivables,
        "total_assets": total_assets,
        "total_liabilities": liabilities,
        "net_worth": net_worth,
    }


# Menyimpan potret (snapshot) kekayaan bersih per bulan agar dapat digambarkan sebagai grafik tren
def record_net_worth_snapshot(user_id: int, month_key: Optional[str] = None) -> Dict[str, int]:
    mk = month_key or date.today().strftime("%Y-%m")
    summary = compute_current_net_worth(user_id)
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO net_worth_snapshots (user_id, month_key, total_assets, total_liabilities, net_worth, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, month_key) DO UPDATE SET
                total_assets = excluded.total_assets,
                total_liabilities = excluded.total_liabilities,
                net_worth = excluded.net_worth,
                updated_at = excluded.updated_at
            """,
            (user_id, mk, summary["total_assets"], summary["total_liabilities"], summary["net_worth"], now),
        )
    return summary


def list_net_worth_snapshots(user_id: int) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM net_worth_snapshots WHERE user_id = ? ORDER BY month_key ASC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows][-12:]


# ---------------------------------------------------------------------------
# Backup, Restore & Demo Seeding
# ---------------------------------------------------------------------------

# Mengekspor seluruh data milik satu akun menjadi string JSON terformat rapi
def export_user_backup_json(user_id: int) -> str:
    payload = {
        "app": "SakuPintar-Streamlit",
        "version": "3.0",
        "exported_at": _now_iso(),
        "expenses": list_expenses(user_id),
        "budgets": list_budgets(user_id),
        "wallets": get_wallet_balances(user_id),
        "custom_wallets": list_custom_wallets(user_id),
        "cashflow": list_cashflow(user_id),
        "savings_goals": list_savings_goals(user_id),
        "recurring_templates": list_recurring_templates(user_id),
        "subscriptions": list_subscriptions(user_id),
        "debts": list_debts(user_id),
        "net_worth_snapshots": list_net_worth_snapshots(user_id),
        "custom_categories": list_custom_categories(user_id),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


# Memulihkan data akun dari string JSON (menghapus data lama user terlebih dahulu)
# Catatan bug: cashflow, net_worth_snapshots historis, custom_categories, savings_history,
# dan last_logged_month belum ikut diimpor kembali meski sudah dihapus dan diekspor.
def restore_user_backup_json(user_id: int, raw_json: str) -> Dict[str, int]:
    data = json.loads(raw_json)
    counts = {"expenses": 0, "budgets": 0, "savings_goals": 0, "subscriptions": 0, "debts": 0}
    with get_conn() as conn:
        for tbl in (
            "expenses",
            "monthly_budgets",
            "custom_wallets",
            "cashflow_entries",
            "savings_history",
            "savings_goals",
            "recurring_templates",
            "subscriptions",
            "debts",
            "net_worth_snapshots",
            "custom_categories",
        ):
            conn.execute(f"DELETE FROM {tbl} WHERE user_id = ?", (user_id,))

    for pm, bal in (data.get("wallets") or {}).items():
        set_wallet_balance(user_id, pm, int(bal))

    for cw in data.get("custom_wallets") or []:
        add_custom_wallet(user_id, cw.get("name", "Dompet"), int(cw.get("balance", 0)), cw.get("icon", "🏦"), cw.get("note", ""))

    for b in data.get("budgets") or []:
        cats = b.get("category_budgets") or {}
        if isinstance(cats, str):
            cats = json.loads(cats)
        upsert_budget(
            user_id,
            b["month_key"],
            int(b.get("monthly_income", 0)),
            b.get("strategy", "BALANCED_50_30_20"),
            int(b.get("savings_target", 0)),
            int(b.get("needs_percent", 50)),
            int(b.get("wants_percent", 30)),
            int(b.get("savings_percent", 20)),
            cats,
        )
        counts["budgets"] += 1

    for e in data.get("expenses") or []:
        add_expense(
            user_id,
            e.get("title", "Transaksi"),
            int(e.get("amount", 1)),
            e.get("category", "OTHER"),
            e.get("payment_method", "QRIS"),
            e.get("expense_date", date.today().isoformat()),
            e.get("note", ""),
            e.get("receipt_b64", ""),
            e.get("custom_category", ""),
            deduct_wallet=False,
        )
        counts["expenses"] += 1

    for g in data.get("savings_goals") or []:
        add_savings_goal(
            user_id,
            g.get("title", "Target"),
            int(g.get("target_amount", 100_000)),
            int(g.get("saved_amount", 0)),
            g.get("category", "OTHER"),
            g.get("note", ""),
        )
        counts["savings_goals"] += 1

    for r in data.get("recurring_templates") or []:
        add_recurring_template(
            user_id,
            r.get("title", "Tagihan"),
            int(r.get("amount", 50_000)),
            r.get("category", "BILLS"),
            r.get("payment_method", "TRANSFER"),
            int(r.get("due_day", 1)),
            bool(r.get("auto_log", False)),
            r.get("note", ""),
        )

    for s in data.get("subscriptions") or []:
        add_subscription(
            user_id,
            s.get("name", "Langganan"),
            int(s.get("amount", 50_000)),
            s.get("billing_cycle", "MONTHLY"),
            int(s.get("renewal_day", 1)),
            s.get("category", "ENTERTAINMENT"),
            s.get("payment_method", "QRIS"),
            s.get("note", ""),
        )
        counts["subscriptions"] += 1

    for d in data.get("debts") or []:
        debt_id = add_debt(
            user_id,
            d.get("person_name", "Rekan"),
            d.get("debt_type", "OWED_TO_ME"),
            int(d.get("amount", 50_000)),
            d.get("due_date", date.today().isoformat()),
            d.get("note", ""),
        )
        if d.get("settled"):
            toggle_debt_settled(user_id, debt_id)
        counts["debts"] += 1

    record_net_worth_snapshot(user_id)
    return counts


def seed_demo_data(user_id: int) -> None:
    """Populate realistic Indonesian personal finance sample data for quick exploration & demo."""
    from src.budget_engine import compose_budget

    today = date.today()
    curr_mk = current_cycle_month_key(1, today)
    prev_mk = shift_month_key(curr_mk, -1)
    prev2_mk = shift_month_key(curr_mk, -2)

    # Set wallets
    set_wallet_balance(user_id, "QRIS", 1_450_000)
    set_wallet_balance(user_id, "CASH", 620_000)
    set_wallet_balance(user_id, "TRANSFER", 6_850_000)
    set_wallet_balance(user_id, "CARD", 1_200_000)

    if not list_custom_wallets(user_id):
        add_custom_wallet(user_id, "Rekening Reksadana", 4_500_000, "📈", "Dana jangka menengah")

    # Budgets for current and previous months
    for mk, inc in [(prev2_mk, 7_500_000), (prev_mk, 8_000_000), (curr_mk, 8_500_000)]:
        b = compose_budget(
            month_key=mk,
            monthly_income=inc,
            strategy=BudgetStrategy.BALANCED_50_30_20,
        )
        upsert_budget(
            user_id,
            mk,
            b["monthly_income"],
            b["strategy"],
            b["savings_target"],
            b["needs_percent"],
            b["wants_percent"],
            b["savings_percent"],
            b["category_budgets"],
        )

    # Historical expenses (previous 2 months)
    prev_cycle = resolve_payday_cycle(prev_mk, 1, today)
    prev2_cycle = resolve_payday_cycle(prev2_mk, 1, today)
    historical_samples = [
        ("Bayar Kos & Listrik", 1_450_000, "BILLS", "TRANSFER", prev2_cycle.start_date + timedelta(days=2), "#rutin"),
        ("Belanja Bulanan Supermarket", 880_000, "FOOD", "QRIS", prev2_cycle.start_date + timedelta(days=5), "Stok dapur"),
        ("Bensin & Servis Motor", 320_000, "TRANSPORT", "CASH", prev2_cycle.start_date + timedelta(days=9), "#kerja"),
        ("Nonton & Kopi Akhir Pekan", 265_000, "ENTERTAINMENT", "QRIS", prev2_cycle.start_date + timedelta(days=14), "#liburan"),
        ("Bayar Kos & Listrik", 1_480_000, "BILLS", "TRANSFER", prev_cycle.start_date + timedelta(days=2), "#rutin"),
        ("Makan Harian & Catering", 1_350_000, "FOOD", "QRIS", prev_cycle.start_date + timedelta(days=7), "#kerja"),
        ("Vitamin & Klinik", 240_000, "HEALTH", "CARD", prev_cycle.start_date + timedelta(days=11), "Cek rutin"),
        ("Beli Sepatu Kerja", 590_000, "SHOPPING", "TRANSFER", prev_cycle.start_date + timedelta(days=16), "#kerja"),
    ]
    for title, amt, cat, pm, dt, note in historical_samples:
        add_expense(user_id, title, amt, cat, pm, dt.isoformat(), note, deduct_wallet=False)

    # Current month expenses spread over recent days
    current_samples = [
        ("Kopi Susu & Roti Pagi", 38_000, "FOOD", "QRIS", 0, "Sarapan sebelum kuliah #kerja"),
        ("Makan Siang Ayam Geprek", 32_000, "FOOD", "QRIS", 0, "Bareng teman kampus #acara"),
        ("Isi Bensin Pertalite", 45_000, "TRANSPORT", "CASH", 1, "Perjalanan harian #kerja"),
        ("Token Listrik & Wi-Fi", 485_000, "BILLS", "TRANSFER", 2, "Tagihan bulanan #rutin"),
        ("Belanja Kebutuhan Dapur", 265_000, "FOOD", "QRIS", 3, "Sayur, telur, beras"),
        ("Apotek Vitamin C", 75_000, "HEALTH", "CASH", 4, "Jaga daya tahan tubuh"),
        ("Nonton Bioskop & Popcorn", 135_000, "ENTERTAINMENT", "CARD", 5, "Akhir pekan #liburan"),
        ("Bayar Kos Bulanan", 1_350_000, "BILLS", "TRANSFER", 6, "Sewa kamar #rutin"),
        ("Beli Headset & Kabel USB-C", 290_000, "SHOPPING", "QRIS", 4, "Perlengkapan tugas #proyek"),
        ("Ojek Online ke Kampus", 28_000, "TRANSPORT", "QRIS", 2, "Hujan deras #kerja"),
    ]
    curr_cycle = resolve_payday_cycle(curr_mk, 1, today)
    for title, amt, cat, pm, days_ago, note in current_samples:
        dt = max(curr_cycle.start_date, today - timedelta(days=days_ago))
        add_expense(user_id, title, amt, cat, pm, dt.isoformat(), note, deduct_wallet=False)

    # Cashflow income sample
    record_income(user_id, "Gaji / Uang Saku Bulanan", 8_500_000, "TRANSFER", curr_cycle.start_date.isoformat(), "Pemasukan utama")
    record_transfer(user_id, "TRANSFER", "QRIS", 1_500_000, (curr_cycle.start_date + timedelta(days=1)).isoformat(), "Top up dompet harian")

    # Savings goals
    if not list_savings_goals(user_id):
        add_savings_goal(user_id, "Dana Darurat 6 Bulan", 15_000_000, 6_400_000, "EMERGENCY", "Target aman finansial")
        add_savings_goal(user_id, "Laptop Baru untuk Ngoding", 12_000_000, 4_800_000, "GADGET", "Upgrade perangkat kuliah")
        add_savings_goal(user_id, "Liburan Akhir Semester", 3_500_000, 2_150_000, "TRAVEL", "Trip ke Yogyakarta")

    # Recurring templates
    if not list_recurring_templates(user_id):
        add_recurring_template(user_id, "Bayar Kos Bulanan", 1_350_000, "BILLS", "TRANSFER", 1, True, "Jatuh tempo tanggal 1")
        add_recurring_template(user_id, "Internet & Wi-Fi Rumah", 325_000, "BILLS", "TRANSFER", 5, False, "Tagihan bulanan")
        add_recurring_template(user_id, "Paket Data HP", 85_000, "BILLS", "QRIS", 15, False, "Kuota 30 hari")

    # Subscriptions (v3.0)
    if not list_subscriptions(user_id):
        add_subscription(user_id, "Spotify Premium", 54_990, "MONTHLY", 12, "ENTERTAINMENT", "QRIS", "Musik & podcast")
        add_subscription(user_id, "YouTube Premium", 69_000, "MONTHLY", 18, "ENTERTAINMENT", "CARD", "Bebas iklan")
        add_subscription(user_id, "Google One 100GB", 269_000, "YEARLY", 20, "OTHER", "CARD", "Backup cloud tahunan")
        add_subscription(user_id, "Gym Membership", 250_000, "MONTHLY", 1, "HEALTH", "TRANSFER", "Olahraga rutin")

    # Debts / Receivables
    if not list_debts(user_id):
        add_debt(user_id, "Raka (Split Bill Makan)", "OWED_TO_ME", 125_000, (today + timedelta(days=5)).isoformat(), "Talangan makan kelompok")
        add_debt(user_id, "Dina (Patungan Kado)", "OWED_TO_ME", 150_000, (today + timedelta(days=10)).isoformat(), "Kado ulang tahun")
        add_debt(user_id, "Cicilan Keyboard Mekanik", "I_OWE", 450_000, (today + timedelta(days=14)).isoformat(), "Sisa 1x bayar")

    # Multi-month Net Worth trend snapshots
    with get_conn() as conn:
        now = _now_iso()
        hist_nw = [
            (shift_month_key(curr_mk, -4), 18_200_000, 1_200_000),
            (shift_month_key(curr_mk, -3), 19_900_000, 950_000),
            (shift_month_key(curr_mk, -2), 21_750_000, 750_000),
            (shift_month_key(curr_mk, -1), 24_100_000, 600_000),
        ]
        for mk, assets, liab in hist_nw:
            conn.execute(
                """
                INSERT OR REPLACE INTO net_worth_snapshots
                (user_id, month_key, total_assets, total_liabilities, net_worth, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, mk, assets, liab, assets - liab, now),
            )
    record_net_worth_snapshot(user_id, curr_mk)
