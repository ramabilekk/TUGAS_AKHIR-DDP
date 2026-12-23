"""Offline Smart Financial Advisor Chat & Savings Simulator Screen."""

from __future__ import annotations

import html

import streamlit as st

from src import database as db
from src.budget_engine import calculate_daily_insight, calculate_rollover_amount, previous_month_key
from src.models import format_money
from src.smart_assistant import answer_finance_question, generate_financial_insight
from src.ui_theme import get_palette, status_pill_html


# ==============================================================================
# VIEW: src/views/assistant_view.py
# Deskripsi: Halaman Asisten Keuangan Pintar (100% offline):
#            - Diagnosis kesehatan keuangan & antarmuka chat tanya-jawab lokal
#            - Tombol pertanyaan cepat (quick prompts)
#            - Simulator Target Tabungan (hitung durasi bulan dengan pembulatan ke atas)
#            - Kalkulator Dana Darurat Ideal (6x / 9x / 12x pengeluaran bulanan)
# ==============================================================================

# Merender halaman Asisten Keuangan Pintar & alat simulasi finansial
def render_smart_assistant(user: dict, month_key: str) -> None:
    uid = user["id"]
    theme = user.get("theme", "dark")
    currency = user.get("currency", "IDR")
    privacy = bool(user.get("privacy_mode", 0))
    payday = int(user.get("payday_start_day", 1))
    rollover_on = bool(user.get("rollover_enabled", 1))
    palette = get_palette(theme)

    def fmt(val: int | float) -> str:
        return format_money(val, currency, privacy)

    month_expenses = db.list_expenses_in_cycle(uid, month_key, payday)
    budget = db.get_budget(uid, month_key)
    prev_mk = previous_month_key(month_key)
    rollover_amt = calculate_rollover_amount(
        db.get_budget(uid, prev_mk),
        db.list_expenses_in_cycle(uid, prev_mk, payday),
        rollover_on,
    )
    insight = calculate_daily_insight(budget, month_expenses, month_key, payday_start_day=payday, rollover_amount=rollover_amt)
    wallets = db.get_wallet_balances(uid)
    custom_wallets = db.list_custom_wallets(uid)
    goals = db.list_savings_goals(uid)
    subs = db.list_subscriptions(uid)
    debts = db.list_debts(uid)
    nw = db.compute_current_net_worth(uid)

    report = generate_financial_insight(insight, month_expenses, budget, subs, goals, currency, privacy)

    st.markdown("### ✨ Asisten Keuangan Pintar (Mode Offline 100% Lokal)")
    st.caption("Menganalisis langsung data SQLite Anda secara instan tanpa perlu API Key atau koneksi internet.")

    col_chat, col_sim = st.columns([1.45, 1])

    with col_chat:
        st.markdown(
            f"""
            <div class="sp-card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong>🩺 Diagnosis Keuangan {html.escape(month_key)}</strong>
                    {status_pill_html(report.status_level)}
                </div>
                <p style="margin:8px 0 6px 0;font-size:0.92rem;"><strong>{html.escape(report.headline)}</strong></p>
                <p style="margin:0;font-size:0.86rem;opacity:0.84;">{html.escape(report.summary)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Quick suggestion buttons
        quick_prompts = [
            "Berapa batas aman harian saya?",
            "Kategori apa yang paling boros?",
            "Cek total langganan aktif saya",
            "Ringkasan saldo dompet & net worth",
            "Progres celengan impian saya",
            "Berikan tips hemat bulan ini",
        ]
        # Simpan riwayat chat di session_state per user_id agar tidak tercampur antar akun
        chat_key = f"sp_chat_history_{uid}"
        if chat_key not in st.session_state:
            st.session_state[chat_key] = [
                {
                    "role": "assistant",
                    "content": (
                        f"Halo **{user['full_name']}**! Saya **SakuPintar Smart Assistant (Offline)**. "
                        f"Skor kesehatan keuangan Anda periode `{month_key}` saat ini adalah **{report.health_score}/100 ({report.status_level})**. "
                        "Pilih pertanyaan cepat di bawah atau ketik pertanyaan Anda sendiri."
                    ),
                }
            ]

        p_cols = st.columns(3)
        for idx, qp in enumerate(quick_prompts):
            if p_cols[idx % 3].button(qp, key=f"qp_{idx}", width="stretch"):
                reply = answer_finance_question(
                    qp, insight, month_expenses, budget, wallets, custom_wallets, goals, subs, debts, nw, currency, privacy
                )
                st.session_state[chat_key].append({"role": "user", "content": qp})
                st.session_state[chat_key].append({"role": "assistant", "content": reply})
                st.rerun()

        # Tampilkan maksimal 12 pesan terakhir agar area chat tetap ringkas
        for msg in st.session_state[chat_key][-12:]:
            with st.chat_message(msg["role"], avatar="💎" if msg["role"] == "assistant" else "🧑"):
                st.markdown(msg["content"])

        user_q = st.chat_input("Tanyakan tentang anggaran, batas harian, langganan, tabungan, atau utang...")
        if user_q:
            reply = answer_finance_question(
                user_q, insight, month_expenses, budget, wallets, custom_wallets, goals, subs, debts, nw, currency, privacy
            )
            st.session_state[chat_key].append({"role": "user", "content": user_q})
            st.session_state[chat_key].append({"role": "assistant", "content": reply})
            st.rerun()

        if len(st.session_state[chat_key]) > 1:
            if st.button("🧹 Bersihkan Riwayat Chat"):
                st.session_state.pop(chat_key, None)
                st.rerun()

    with col_sim:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🧮 Simulator Target Tabungan")
        st.caption("Hitung berapa lama target finansial tercapai jika Anda menabung rutin setiap bulan.")
        sim_target = st.number_input("Target Nominal", min_value=100_000, value=10_000_000, step=500_000)
        sim_current = st.number_input("Sudah Terkumpul", min_value=0, value=min(sim_target, nw["savings_total"]), step=100_000)
        sim_monthly = st.number_input("Setoran Rutin / Bulan", min_value=50_000, value=1_000_000, step=100_000)

        remaining = max(0, sim_target - sim_current)
        if remaining == 0:
            st.success("🎉 Target sudah tercapai 100%!")
        else:
            # Ceiling integer division: (remaining + setoran - 1) // setoran
            months_needed = (remaining + sim_monthly - 1) // sim_monthly
            daily_eq = int(round(sim_monthly / 30))
            st.metric("Estimasi Waktu Tercapai", f"{months_needed} bulan")
            st.caption(f"Setara menyisihkan **{fmt(daily_eq)}/hari** untuk menutup kekurangan **{fmt(remaining)}**.")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🛡️ Kalkulator Dana Darurat Ideal")
        base_expense = max(insight.total_spent, int((budget or {}).get("monthly_income", 4_000_000) * 0.6))
        status_kel = st.selectbox("Profil Tanggungan", ["Lajang (6× pengeluaran bulanan)", "Menikah tanpa anak (9×)", "Menikah dengan anak (12×)"])
        mult = 6 if "6×" in status_kel else (9 if "9×" in status_kel else 12)
        ideal_ef = base_expense * mult
        cov_pct = min(100, int(round((nw["savings_total"] / max(1, ideal_ef)) * 100)))
        st.markdown(f"**Target Dana Darurat Ideal:** `{fmt(ideal_ef)}`")
        st.progress(cov_pct / 100.0, text=f"Kesiapan saat ini: {cov_pct}% ({fmt(nw['savings_total'])})")
        st.markdown("</div>", unsafe_allow_html=True)
