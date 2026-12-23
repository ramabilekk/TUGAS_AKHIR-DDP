"""Automated unit tests for SakuPintar v3.0 Streamlit backend modules."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from src import auth, database as db
from src.budget_engine import (
    BudgetPaceStatus,
    calculate_daily_insight,
    calculate_rollover_amount,
    compose_budget,
)
from src.exporters import (
    decode_receipt_image,
    encode_receipt_image,
    export_expenses_csv,
    export_monthly_excel,
    export_monthly_pdf,
    parse_csv_expenses,
)
from src.models import (
    BudgetStrategy,
    ExpenseCategory,
    PaymentMethod,
    extract_tags,
    format_money,
    resolve_payday_cycle,
    subscription_monthly_equivalent,
    subscription_yearly_equivalent,
)
from src.smart_assistant import (
    answer_finance_question,
    generate_financial_insight,
    parse_quick_expense_text,
)


# ==============================================================================
# TEST SUITE: tests/test_core.py
# Deskripsi: Pengujian otomatis (unit test & smoke test UI Streamlit AppTest)
#            menggunakan database SQLite sementara (TemporaryDirectory) sehingga
#            file sakupintar.db asli tidak pernah berubah saat tes dijalankan.
# ==============================================================================

# Kumpulan pengujian backend & UI utama SakuPintar
class SakuPintarCoreTests(unittest.TestCase):
    # Dipanggil sebelum setiap test: buat direktori sementara & arahkan DB ke sana
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_sakupintar.db"
        os.environ["SAKUPINTAR_DB_PATH"] = str(self.db_path)
        db.init_db()

    # Dipanggil setelah setiap test: hapus env DB sementara & bersihkan folder temp
    def tearDown(self) -> None:
        os.environ.pop("SAKUPINTAR_DB_PATH", None)
        self._tmp.cleanup()

    # Tes 1: alur registrasi, penolakan duplikat, login benar/salah, dan ganti password
    def test_auth_register_login_and_password_change(self) -> None:
        ok, _, user = auth.register_user("tester01", "Rama Tester", "rama@test.id", "secret123", "secret123")
        self.assertTrue(ok)
        self.assertIsNotNone(user)

        # Duplicate username rejected
        ok_dup, _, _ = auth.register_user("tester01", "Other", "", "secret123", "secret123")
        self.assertFalse(ok_dup)

        # Wrong password rejected
        ok_bad, _, _ = auth.authenticate_user("tester01", "wrongpass")
        self.assertFalse(ok_bad)

        # Correct login passes
        ok_good, _, u2 = auth.authenticate_user("tester01", "secret123")
        self.assertTrue(ok_good)
        self.assertEqual(u2["username"], "tester01")

        # Change password
        ok_ch, _ = auth.change_user_password(user["id"], "secret123", "newpass456", "newpass456")
        self.assertTrue(ok_ch)
        ok_new, _, _ = auth.authenticate_user("tester01", "newpass456")
        self.assertTrue(ok_new)

    # Tes 2: strategi anggaran 50/30/20, 60/10/30, adaptif, siklus gajian, rollover, & status harian
    def test_budget_composer_and_daily_insight(self) -> None:
        b50 = compose_budget("2026-12", 10_000_000, BudgetStrategy.BALANCED_50_30_20)
        self.assertEqual(b50["savings_target"], 2_000_000)
        self.assertEqual(sum(b50["category_budgets"].values()), 8_000_000)

        b60 = compose_budget("2026-12", 10_000_000, BudgetStrategy.FRUGAL_60_10_30)
        self.assertEqual(b60["savings_target"], 3_000_000)
        self.assertEqual(sum(b60["category_budgets"].values()), 7_000_000)

        hist = [
            {"amount": 2_000_000, "category": "FOOD"},
            {"amount": 1_000_000, "category": "BILLS"},
        ]
        badapt = compose_budget("2026-12", 10_000_000, BudgetStrategy.ADAPTIVE_HISTORY, historical_expenses=hist)
        self.assertEqual(sum(badapt["category_budgets"].values()), 8_000_000)
        self.assertGreater(badapt["category_budgets"]["FOOD"], badapt["category_budgets"]["ENTERTAINMENT"])

        # Payday cycle check
        cyc = resolve_payday_cycle("2026-12", payday_start_day=25)
        self.assertEqual(cyc.start_date, date(2026, 11, 25))
        self.assertEqual(cyc.end_date, date(2026, 12, 24))

        # Rollover check
        rollover = calculate_rollover_amount(b50, [{"amount": 7_500_000}], rollover_enabled=True)
        self.assertEqual(rollover, 500_000)

        # Daily insight SAFE vs CAUTION vs OVER
        ins_safe = calculate_daily_insight(b50, [{"amount": 200_000, "expense_date": "2026-12-10"}], "2026-12", today=date(2026, 12, 10))
        self.assertEqual(ins_safe.pace_status, BudgetPaceStatus.SAFE)
        self.assertGreater(ins_safe.daily_safe_limit, 0)

        ins_caution = calculate_daily_insight(b50, [{"amount": 500_000, "expense_date": "2026-12-10"}], "2026-12", today=date(2026, 12, 10))
        self.assertEqual(ins_caution.pace_status, BudgetPaceStatus.CAUTION)

        ins_over = calculate_daily_insight(b50, [{"amount": 9_000_000, "expense_date": "2026-12-10"}], "2026-12", today=date(2026, 12, 10))
        self.assertEqual(ins_over.pace_status, BudgetPaceStatus.OVER)

    # Tes 3: parser bahasa alami "Isi Cepat", ekstraksi #tag, dan format uang/mode privasi
    def test_smart_offline_parser_and_assistant(self) -> None:
        ref = date(2026, 12, 15)
        p1 = parse_quick_expense_text("Makan siang ayam geprek 28rb qris #kerja kemarin", today=ref)
        self.assertEqual(p1.amount, 28_000)
        self.assertEqual(p1.category, ExpenseCategory.FOOD)
        self.assertEqual(p1.payment_method, PaymentMethod.QRIS)
        self.assertEqual(p1.expense_date, ref - timedelta(days=1))
        self.assertIn("#kerja", extract_tags(p1.note))

        p2 = parse_quick_expense_text("Bayar kos bulanan 1.5jt transfer #rutin", today=ref)
        self.assertEqual(p2.amount, 1_500_000)
        self.assertEqual(p2.category, ExpenseCategory.BILLS)
        self.assertEqual(p2.payment_method, PaymentMethod.TRANSFER)

        self.assertEqual(format_money(1_250_000, "IDR"), "Rp 1.250.000")
        self.assertEqual(format_money(1_250_000, "IDR", privacy_mode=True), "Rp ••••••")

    # Tes 4: alur penuh SQLite, auto-log, langganan, ekspor CSV/Excel/PDF, foto struk, chat, & JSON backup
    def test_full_sqlite_workflow_exports_and_backup(self) -> None:
        _, _, user = auth.register_user("demo_user", "Demo User", "", "password123", "password123")
        uid = user["id"]
        db.seed_demo_data(uid)

        exps = db.list_expenses(uid)
        self.assertGreaterEqual(len(exps), 10)

        # Auto-log recurring bills
        db.add_recurring_template(uid, "Tagihan Auto Test", 99_000, "BILLS", "TRANSFER", due_day=1, auto_log=True)
        logged = db.run_auto_log_recurring_bills(uid)
        self.assertIn("Tagihan Auto Test", logged)
        # Running again same month should NOT duplicate
        logged_again = db.run_auto_log_recurring_bills(uid)
        self.assertNotIn("Tagihan Auto Test", logged_again)

        # Subscriptions math
        self.assertEqual(subscription_monthly_equivalent(120_000, "YEARLY"), 10_000)
        self.assertEqual(subscription_yearly_equivalent(50_000, "MONTHLY"), 600_000)

        # Exports (CSV round-trip, Excel, PDF)
        mk = date.today().strftime("%Y-%m")
        budget = db.get_budget(uid, mk)
        month_exps = db.list_expenses_in_cycle(uid, mk, 1)
        ins = calculate_daily_insight(budget, month_exps, mk)

        csv_bytes = export_expenses_csv(month_exps, "IDR")
        parsed_csv, errs = parse_csv_expenses(csv_bytes)
        self.assertEqual(len(parsed_csv), len(month_exps))
        self.assertEqual(len(errs), 0)

        xlsx_bytes = export_monthly_excel(mk, user["full_name"], ins, budget, month_exps, "IDR")
        self.assertTrue(xlsx_bytes.startswith(b"PK"))  # valid zip/xlsx

        pdf_bytes = export_monthly_pdf(mk, user["full_name"], ins, budget, month_exps, "IDR")
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", pdf_bytes[-64:])

        # Receipt image compression round-trip
        img = Image.new("RGB", (200, 120), color=(10, 135, 106))
        raw_buf = io.BytesIO()
        img.save(raw_buf, format="PNG")
        b64 = encode_receipt_image(raw_buf.getvalue())
        decoded = decode_receipt_image(b64)
        self.assertIsNotNone(decoded)
        self.assertGreater(len(decoded), 100)

        # Smart assistant Q&A
        nw = db.compute_current_net_worth(uid)
        insight_card = generate_financial_insight(ins, month_exps, budget, db.list_subscriptions(uid), db.list_savings_goals(uid))
        self.assertIn(insight_card.status_level, ("AMAN", "PERHATIAN", "BOROS"))
        ans = answer_finance_question(
            "Berapa batas aman harian saya?",
            ins, month_exps, budget, db.get_wallet_balances(uid), db.list_custom_wallets(uid),
            db.list_savings_goals(uid), db.list_subscriptions(uid), db.list_debts(uid), nw,
        )
        self.assertIn("Batas Aman", ans)

        # JSON backup & restore
        backup_json = db.export_user_backup_json(uid)
        counts = db.restore_user_backup_json(uid, backup_json)
        self.assertEqual(counts["expenses"], len(db.list_expenses(uid)))

    # Tes 5: uji asap (smoke test) merender layar login dan seluruh 6 halaman Streamlit tanpa exception
    def test_streamlit_apptest_all_pages(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_file = str(Path(__file__).resolve().parent.parent / "app.py")

        # 1) Unauthenticated renders Auth Gate without error
        at = AppTest.from_file(app_file, default_timeout=15)
        at.run()
        self.assertEqual(len(at.exception), 0, f"Auth screen exceptions: {at.exception}")

        # 2) Authenticated user with demo data renders all 6 screens cleanly
        _, _, user = auth.register_user("ui_tester", "UI Tester", "ui@test.id", "pass1234", "pass1234")
        db.seed_demo_data(user["id"])

        # Verify preferences update persists theme, privacy_mode, currency, payday_start_day
        updated = db.update_user_preferences(
            user["id"],
            theme="light",
            privacy_mode=1,
            currency="USD",
            payday_start_day=25,
            rollover_enabled=0,
        )
        self.assertEqual(updated["theme"], "light")
        self.assertEqual(updated["privacy_mode"], 1)
        self.assertEqual(updated["currency"], "USD")
        self.assertEqual(updated["payday_start_day"], 25)
        self.assertEqual(updated["rollover_enabled"], 0)
        # Reset back to dark / non-privacy / IDR before sidebar toggle test
        db.update_user_preferences(user["id"], theme="dark", privacy_mode=0, currency="IDR", payday_start_day=1, rollover_enabled=1)

        at2 = AppTest.from_file(app_file, default_timeout=20)
        at2.session_state["user_id"] = user["id"]
        at2.run()
        self.assertEqual(len(at2.exception), 0, f"Dashboard exceptions: {at2.exception}")

        # Toggle theme button (dark -> light) and privacy button (0 -> 1) via sidebar
        theme_btn = next(b for b in at2.sidebar.button if "Terang" in b.label)
        theme_btn.click().run()
        self.assertEqual(len(at2.exception), 0, f"Light theme exceptions: {at2.exception}")
        self.assertEqual(db.get_user_by_id(user["id"])["theme"], "light")

        priv_btn = next(b for b in at2.sidebar.button if "Privasi" in b.label)
        priv_btn.click().run()
        self.assertEqual(len(at2.exception), 0, f"Privacy mode exceptions: {at2.exception}")
        self.assertEqual(db.get_user_by_id(user["id"])["privacy_mode"], 1)
        self.assertTrue(any("••••••" in m.value for m in at2.markdown), "Masked privacy output not rendered")

        pages = [
            "🧾 Pengeluaran Harian",
            "🧮 Anggaran Otomatis",
            "💎 Dompet & Tabungan",
            "✨ Asisten Pintar",
            "⚙️ Pengaturan & Backup",
        ]
        for page_name in pages:
            at2.sidebar.radio[0].set_value(page_name).run()
            self.assertEqual(len(at2.exception), 0, f"Exceptions on {page_name}: {at2.exception}")


if __name__ == "__main__":
    unittest.main()
