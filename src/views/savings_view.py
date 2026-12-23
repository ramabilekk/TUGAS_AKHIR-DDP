"""Wallets, Cashflow, Savings Goals, Subscription Tracker, Debt Ledger & Net Worth Trend screen."""

from __future__ import annotations

import html
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import database as db
from src.models import (
    DebtType,
    ExpenseCategory,
    PaymentMethod,
    SavingsGoalCategory,
    SubscriptionCycle,
    format_money,
    subscription_days_until_renewal,
    subscription_monthly_equivalent,
    subscription_yearly_equivalent,
)
from src.ui_theme import apply_plotly_theme, get_palette, render_glass_kpi


# ==============================================================================
# VIEW: src/views/savings_view.py
# Deskripsi: Halaman Dompet & Kekayaan Bersih dengan 5 tab fitur:
#            1. Dompet utama, dompet kustom, catat pemasukan & transfer antar dompet
#            2. Celengan Impian (Savings Goals) + riwayat setor/tarik dana
#            3. Pelacak Langganan (ekuivalen bulanan/tahunan & hitung mundur jatuh tempo)
#            4. Buku Utang & Piutang (tandai lunas / belum lunas)
#            5. Grafik Tren Kekayaan Bersih (Net Worth = Aset - Liabilitas)
# ==============================================================================

# Merender halaman Dompet, Celengan Impian, Langganan, Utang/Piutang & Net Worth
def render_savings_and_wallets(user: dict, month_key: str) -> None:
    uid = user["id"]
    theme = user.get("theme", "dark")
    currency = user.get("currency", "IDR")
    privacy = bool(user.get("privacy_mode", 0))
    palette = get_palette(theme)

    def fmt(val: int | float) -> str:
        return format_money(val, currency, privacy)

    wallets = db.get_wallet_balances(uid)
    custom_wallets = db.list_custom_wallets(uid)
    goals = db.list_savings_goals(uid)
    subs = db.list_subscriptions(uid)
    debts = db.list_debts(uid)
    nw = db.compute_current_net_worth(uid)

    st.markdown("### 💎 Dompet, Celengan Impian, Langganan & Kekayaan Bersih")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_glass_kpi("Total Saldo Dompet", fmt(nw["wallet_total"]), f"4 utama + {len(custom_wallets)} kustom", accent=palette["primary"])
    with k2:
        render_glass_kpi("Total Celengan Impian", fmt(nw["savings_total"]), f"{len(goals)} target tabungan", accent=palette["secondary"])
    with k3:
        active_subs = [s for s in subs if s.get("active")]
        sub_m = sum(subscription_monthly_equivalent(int(s["amount"]), s["billing_cycle"]) for s in active_subs)
        render_glass_kpi("Biaya Langganan / Bln", fmt(sub_m), f"{len(active_subs)} langganan aktif", accent=palette["tertiary"])
    with k4:
        render_glass_kpi("Kekayaan Bersih", fmt(nw["net_worth"]), f"Piutang {fmt(nw['receivables'])} · Utang {fmt(nw['total_liabilities'])}", accent=palette["safe"] if nw["net_worth"] >= 0 else palette["danger"])

    tab_w, tab_g, tab_s, tab_d, tab_nw = st.tabs([
        "👛 Dompet & Arus Kas",
        "🎯 Celengan Impian",
        "🔁 Pelacak Langganan",
        "🤝 Utang & Piutang",
        "📈 Tren Kekayaan Bersih",
    ])

    # ------------------------------------------------------------------
    # TAB 1: WALLETS, CUSTOM WALLETS & CASHFLOW (INCOME + TRANSFER)
    # ------------------------------------------------------------------
    # Tab 1: saldo 4 dompet bawaan, pemasukan, transfer, koreksi saldo, & dompet/aset kustom
    with tab_w:
        w_cols = st.columns(4)
        for idx, pm in enumerate(PaymentMethod):
            bal = wallets.get(pm.name, 0)
            with w_cols[idx]:
                render_glass_kpi(pm.display(), fmt(bal), "Dompet utama", accent=pm.color)

        c_inc, c_trf, c_edit = st.columns(3)
        with c_inc:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("💵 Catat Pemasukan")
            with st.form("income_form", clear_on_submit=True):
                i_title = st.text_input("Sumber Pemasukan", placeholder="contoh: Gaji, Freelance, Uang Saku")
                i_amt = st.number_input("Nominal", min_value=1, value=500_000, step=50_000)
                i_wallet = st.selectbox("Masuk ke Dompet", [p.name for p in PaymentMethod], index=2, format_func=lambda k: PaymentMethod.from_key(k).display())
                i_date = st.date_input("Tanggal", value=date.today(), key="inc_date")
                i_note = st.text_input("Catatan", placeholder="Opsional", key="inc_note")
                if st.form_submit_button("➕ Tambah Pemasukan", type="primary", width="stretch"):
                    if i_title.strip():
                        db.record_income(uid, i_title, int(i_amt), i_wallet, i_date.isoformat(), i_note)
                        db.record_net_worth_snapshot(uid, month_key)
                        st.toast("Pemasukan dicatat & saldo bertambah!", icon="💵")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

        with c_trf:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("🔄 Transfer Antar Dompet")
            with st.form("transfer_form", clear_on_submit=True):
                t_from = st.selectbox("Dari Dompet", [p.name for p in PaymentMethod], index=2, format_func=lambda k: PaymentMethod.from_key(k).display())
                t_to = st.selectbox("Ke Dompet", [p.name for p in PaymentMethod], index=0, format_func=lambda k: PaymentMethod.from_key(k).display())
                t_amt = st.number_input("Nominal Transfer", min_value=1, value=250_000, step=25_000)
                t_date = st.date_input("Tanggal", value=date.today(), key="trf_date")
                t_note = st.text_input("Catatan", placeholder="Top up QRIS / Tarik tunai", key="trf_note")
                if st.form_submit_button("🔁 Pindahkan Saldo", type="primary", width="stretch"):
                    if t_from == t_to:
                        st.error("Dompet asal dan tujuan harus berbeda.")
                    else:
                        db.record_transfer(uid, t_from, t_to, int(t_amt), t_date.isoformat(), t_note)
                        st.toast("Transfer antar dompet berhasil!", icon="🔄")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

        with c_edit:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("⚙️ Koreksi Saldo & Dompet Kustom")
            with st.form("edit_wallet_bal"):
                ew_pm = st.selectbox("Pilih Dompet Utama", [p.name for p in PaymentMethod], format_func=lambda k: PaymentMethod.from_key(k).display())
                ew_val = st.number_input("Saldo Baru", min_value=0, value=int(wallets.get(ew_pm, 0)), step=50_000)
                if st.form_submit_button("💾 Perbarui Saldo", width="stretch"):
                    db.set_wallet_balance(uid, ew_pm, int(ew_val))
                    db.record_net_worth_snapshot(uid, month_key)
                    st.toast("Saldo dompet diperbarui!", icon="✅")
                    st.rerun()

            with st.form("add_custom_wallet_form", clear_on_submit=True):
                cw_name = st.text_input("Tambah Dompet/Rekening Kustom", placeholder="contoh: Bibit, Bank Jago, Emas")
                cw_bal = st.number_input("Saldo Awal", min_value=0, value=0, step=50_000)
                cw_icon = st.text_input("Ikon", value="🏦", max_chars=4)
                if st.form_submit_button("➕ Tambah Dompet Kustom", width="stretch"):
                    if cw_name.strip():
                        db.add_custom_wallet(uid, cw_name, int(cw_bal), cw_icon)
                        db.record_net_worth_snapshot(uid, month_key)
                        st.toast("Dompet kustom ditambahkan!", icon="🏦")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

        if custom_wallets:
            st.markdown("#### 🏦 Daftar Dompet / Aset Kustom")
            for cw in custom_wallets:
                cc1, cc2, cc3 = st.columns([2.2, 1.5, 0.6])
                cc1.markdown(f"**{cw.get('icon', '🏦')} {cw['name']}** — `{fmt(int(cw['balance']))}`")
                new_cw_bal = cc2.number_input("Ubah saldo", min_value=0, value=int(cw["balance"]), step=50_000, key=f"cwb_{cw['id']}", label_visibility="collapsed")
                if new_cw_bal != int(cw["balance"]):
                    db.update_custom_wallet_balance(uid, cw["id"], int(new_cw_bal))
                    db.record_net_worth_snapshot(uid, month_key)
                    st.rerun()
                if cc3.button("🗑️", key=f"del_cw_{cw['id']}"):
                    db.delete_custom_wallet(uid, cw["id"])
                    db.record_net_worth_snapshot(uid, month_key)
                    st.rerun()

        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("📜 Riwayat Pemasukan & Transfer")
        cf = db.list_cashflow(uid)
        if cf:
            df_cf = pd.DataFrame([
                {
                    "Tanggal": c["entry_date"],
                    "Tipe": "💵 Pemasukan" if c["entry_type"] == "INCOME" else "🔄 Transfer",
                    "Keterangan": c["title"],
                    "Tujuan": PaymentMethod.from_key(c["target_wallet"]).display(),
                    "Nominal": fmt(int(c["amount"])),
                    "Catatan": c.get("note", ""),
                }
                for c in cf[:20]
            ])
            st.dataframe(df_cf, width="stretch", hide_index=True)
        else:
            st.caption("Belum ada riwayat arus kas.")
        st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 2: CELENGAN IMPIAN (SAVINGS GOALS)
    # ------------------------------------------------------------------
    # Tab 2: daftar target Celengan Impian lengkap dengan progress bar, setor/tarik, & riwayat
    with tab_g:
        g_left, g_right = st.columns([1.45, 1])
        with g_left:
            if not goals:
                st.info("Belum ada Celengan Impian. Buat target tabungan pertama Anda di sebelah kanan.")
            for g in goals:
                cat = SavingsGoalCategory.from_key(g["category"])
                saved = int(g["saved_amount"])
                target = max(1, int(g["target_amount"]))
                pct = min(100, int(round((saved / target) * 100)))
                rem = max(0, target - saved)
                done_badge = "🏆 Tercapai!" if saved >= target else f"Kurang {fmt(rem)}"

                st.markdown(
                    f"""
                    <div class="sp-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <div>
                                <div style="font-weight:700;font-size:1.05rem;">{html.escape(cat.icon)} {html.escape(g['title'])}</div>
                                <div style="font-size:0.8rem;opacity:0.74;">{html.escape(cat.label_id)} · {html.escape(done_badge)}</div>
                            </div>
                            <div style="text-align:right;font-family:'JetBrains Mono',monospace;">
                                <div style="font-weight:700;color:{palette['primary']};">{html.escape(fmt(saved))}</div>
                                <div style="font-size:0.78rem;opacity:0.72;">Target {html.escape(fmt(target))} ({pct}%)</div>
                            </div>
                        </div>
                        <div class="sp-prog-track">
                            <div class="sp-prog-fill" style="width:{pct}%;background:{cat.color};"></div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                with st.expander(f"💸 Setor / Tarik Dana — {g['title']}", expanded=False):
                    sc1, sc2, sc3, sc4 = st.columns([1.5, 1, 1, 0.7])
                    mut_amt = sc1.number_input("Nominal", min_value=1, value=100_000, step=50_000, key=f"mut_{g['id']}", label_visibility="collapsed")
                    if sc2.button("➕ Setor", key=f"dep_{g['id']}", type="primary", width="stretch"):
                        db.mutate_savings_goal(uid, g["id"], int(mut_amt), is_deposit=True, note="Setor celengan")
                        db.record_net_worth_snapshot(uid, month_key)
                        st.toast(f"Setor {fmt(mut_amt)} ke {g['title']}!", icon="🎯")
                        st.rerun()
                    if sc3.button("➖ Tarik", key=f"wd_{g['id']}", width="stretch"):
                        db.mutate_savings_goal(uid, g["id"], int(mut_amt), is_deposit=False, note="Tarik celengan")
                        db.record_net_worth_snapshot(uid, month_key)
                        st.toast(f"Tarik {fmt(mut_amt)} dari {g['title']}.", icon="💸")
                        st.rerun()
                    if sc4.button("🗑️", key=f"del_g_{g['id']}", width="stretch"):
                        db.delete_savings_goal(uid, g["id"])
                        db.record_net_worth_snapshot(uid, month_key)
                        st.rerun()

        with g_right:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("➕ Buat Celengan Impian")
            with st.form("add_goal_form", clear_on_submit=True):
                gt = st.text_input("Nama Target", placeholder="contoh: Dana Darurat, Laptop, Liburan")
                gc = st.selectbox("Kategori", [c.name for c in SavingsGoalCategory], format_func=lambda k: SavingsGoalCategory.from_key(k).display())
                g_target = st.number_input("Nominal Target", min_value=1, value=5_000_000, step=250_000)
                g_init = st.number_input("Saldo Awal", min_value=0, value=0, step=100_000)
                g_note = st.text_input("Catatan", placeholder="Target waktu / motivasi")
                if st.form_submit_button("🎯 Buat Target", type="primary", width="stretch"):
                    if gt.strip():
                        db.add_savings_goal(uid, gt, int(g_target), int(g_init), gc, g_note)
                        db.record_net_worth_snapshot(uid, month_key)
                        st.toast(f"Celengan '{gt}' berhasil dibuat!", icon="🎯")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

            hist = db.list_savings_history(uid)
            if hist:
                st.markdown('<div class="sp-card">', unsafe_allow_html=True)
                st.subheader("📜 Riwayat Setor & Tarik")
                df_sh = pd.DataFrame([
                    {
                        "Tanggal": h["tx_date"],
                        "Celengan": h["goal_title"],
                        "Aksi": "➕ Setor" if h["tx_type"] == "DEPOSIT" else "➖ Tarik",
                        "Nominal": fmt(int(h["amount"])),
                    }
                    for h in hist[:10]
                ])
                st.dataframe(df_sh, width="stretch", hide_index=True)
                st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 3: SUBSCRIPTION TRACKER (v3.0)
    # ------------------------------------------------------------------
    # Tab 3: pelacak layanan langganan aktif/jeda beserta pencatatan pembayaran 1-klik
    with tab_s:
        s_left, s_right = st.columns([1.45, 1])
        with s_left:
            active_subs = [s for s in subs if s.get("active")]
            total_m = sum(subscription_monthly_equivalent(int(s["amount"]), s["billing_cycle"]) for s in active_subs)
            total_y = sum(subscription_yearly_equivalent(int(s["amount"]), s["billing_cycle"]) for s in active_subs)
            st.info(f"🔁 **Total Langganan Aktif ({len(active_subs)}):** **{fmt(total_m)} / bulan** · **{fmt(total_y)} / tahun**")

            if not subs:
                st.caption("Belum ada langganan yang dilacak.")
            for s in subs:
                cyc = SubscriptionCycle.from_key(s["billing_cycle"])
                d_left = subscription_days_until_renewal(int(s["renewal_day"]), s["billing_cycle"])
                eq_m = subscription_monthly_equivalent(int(s["amount"]), s["billing_cycle"])
                cat = ExpenseCategory.from_key(s["category"])
                status_lbl = "🟢 Aktif" if s.get("active") else "⏸️ Nonaktif"

                sc1, sc2, sc3, sc4 = st.columns([2.5, 1.0, 0.9, 0.6])
                with sc1:
                    st.markdown(
                        f"**{cat.icon} {s['name']}** ({status_lbl})  \n"
                        f"`{fmt(int(s['amount']))}` / {cyc.label_id} _(≈ {fmt(eq_m)}/bln)_ · Jatuh tempo: **{d_left} hari lagi** (tgl {s['renewal_day']})",
                    )
                with sc2:
                    if st.button("📝 Catat Bayar", key=f"sub_log_{s['id']}", width="stretch"):
                        db.add_expense(
                            uid,
                            f"Langganan {s['name']}",
                            int(s["amount"]),
                            s["category"],
                            s["payment_method"],
                            date.today().isoformat(),
                            f"Tagihan langganan {cyc.label_id} #langganan",
                            deduct_wallet=True,
                        )
                        st.toast(f"Pembayaran {s['name']} dicatat ke pengeluaran!", icon="✅")
                        st.rerun()
                with sc3:
                    if st.button("⏸️ Jeda" if s.get("active") else "▶️ Aktif", key=f"sub_tog_{s['id']}", width="stretch"):
                        db.toggle_subscription_active(uid, s["id"])
                        st.rerun()
                with sc4:
                    if st.button("🗑️", key=f"sub_del_{s['id']}", width="stretch"):
                        db.delete_subscription(uid, s["id"])
                        st.rerun()
                st.divider()

        with s_right:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("➕ Tambah Langganan")
            with st.form("add_sub_form", clear_on_submit=True):
                sn = st.text_input("Nama Layanan", placeholder="Spotify, Netflix, iCloud, Gym")
                sa = st.number_input("Biaya Tagihan", min_value=1, value=59_000, step=5_000)
                scyc = st.selectbox("Siklus Tagihan", [c.name for c in SubscriptionCycle], index=1, format_func=lambda k: SubscriptionCycle.from_key(k).label_id)
                sday = st.number_input("Tanggal Tagihan (1–31)", min_value=1, max_value=31, value=1)
                scat = st.selectbox("Kategori", [c.name for c in ExpenseCategory], index=5, format_func=lambda k: ExpenseCategory.from_key(k).display())
                spm = st.selectbox("Metode Bayar", [p.name for p in PaymentMethod], format_func=lambda k: PaymentMethod.from_key(k).display())
                snote = st.text_input("Catatan", placeholder="Paket family / pribadi")
                if st.form_submit_button("💾 Simpan Langganan", type="primary", width="stretch"):
                    if sn.strip():
                        db.add_subscription(uid, sn, int(sa), scyc, int(sday), scat, spm, snote)
                        st.toast(f"Langganan '{sn}' ditambahkan!", icon="🔁")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 4: DEBT / RECEIVABLE LEDGER
    # ------------------------------------------------------------------
    # Tab 4: buku catatan utang (kewajiban) & piutang (dipinjam orang) yang terhubung ke Net Worth
    with tab_d:
        d_left, d_right = st.columns([1.45, 1])
        with d_left:
            if not debts:
                st.info("Belum ada catatan utang atau piutang.")
            for d in debts:
                dtype = DebtType.from_key(d["debt_type"])
                settled = bool(d["settled"])
                badge = "✅ LUNAS" if settled else ("🟢 PIUTANG" if dtype == DebtType.OWED_TO_ME else "🔴 UTANG")
                dc1, dc2, dc3 = st.columns([2.8, 1.1, 0.6])
                with dc1:
                    st.markdown(
                        f"**{d['person_name']}** · {badge}  \n"
                        f"`{fmt(int(d['amount']))}` · Jatuh tempo: `{d['due_date']}` · _{d.get('note', '')}_"
                    )
                with dc2:
                    if st.button("↩️ Belum Lunas" if settled else "✅ Tandai Lunas", key=f"debt_tog_{d['id']}", width="stretch"):
                        db.toggle_debt_settled(uid, d["id"])
                        db.record_net_worth_snapshot(uid, month_key)
                        st.rerun()
                with dc3:
                    if st.button("🗑️", key=f"debt_del_{d['id']}", width="stretch"):
                        db.delete_debt(uid, d["id"])
                        db.record_net_worth_snapshot(uid, month_key)
                        st.rerun()
                st.divider()

        with d_right:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("➕ Catat Utang / Piutang")
            with st.form("add_debt_form", clear_on_submit=True):
                dp = st.text_input("Nama Orang / Instansi", placeholder="contoh: Budi (Split Bill)")
                dt = st.selectbox("Jenis", [x.name for x in DebtType], format_func=lambda k: DebtType.from_key(k).label_id)
                da = st.number_input("Nominal", min_value=1, value=100_000, step=10_000)
                dd = st.date_input("Jatuh Tempo", value=date.today() + timedelta(days=7))
                dn = st.text_input("Catatan", placeholder="Makan bareng / pinjaman sementara")
                if st.form_submit_button("💾 Simpan Catatan", type="primary", width="stretch"):
                    if dp.strip():
                        db.add_debt(uid, dp, dt, int(da), dd.isoformat(), dn)
                        db.record_net_worth_snapshot(uid, month_key)
                        st.toast("Catatan utang/piutang disimpan!", icon="🤝")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 5: NET WORTH TREND (v3.0)
    # ------------------------------------------------------------------
    # Tab 5: rekam snapshot bulanan & grafik tren Aset, Liabilitas, dan Kekayaan Bersih
    with tab_nw:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        nc1, nc2 = st.columns([3, 1.2])
        with nc1:
            st.subheader("📈 Tren Kekayaan Bersih (Net Worth)")
            st.caption("Kekayaan Bersih = (Total Dompet + Celengan Impian + Piutang Aktif) − Utang Aktif.")
        with nc2:
            if st.button("📸 Rekam Snapshot Bulan Ini", type="primary", width="stretch"):
                db.record_net_worth_snapshot(uid, month_key)
                st.toast(f"Snapshot Net Worth {month_key} diperbarui!", icon="📈")
                st.rerun()

        snaps = db.list_net_worth_snapshots(uid)
        if not snaps:
            db.record_net_worth_snapshot(uid, month_key)
            snaps = db.list_net_worth_snapshots(uid)

        df_nw = pd.DataFrame([
            {
                "Bulan": s["month_key"],
                "Total Aset": int(s["total_assets"]),
                "Total Liabilitas": int(s["total_liabilities"]),
                "Kekayaan Bersih": int(s["net_worth"]),
            }
            for s in snaps
        ])

        fig_nw = go.Figure()
        fig_nw.add_trace(
            go.Scatter(
                x=df_nw["Bulan"],
                y=df_nw["Total Aset"],
                name="Total Aset",
                mode="lines+markers",
                line=dict(color=palette["secondary"], width=2, dash="dot"),
            )
        )
        fig_nw.add_trace(
            go.Scatter(
                x=df_nw["Bulan"],
                y=df_nw["Total Liabilitas"],
                name="Liabilitas (Utang)",
                mode="lines+markers",
                line=dict(color=palette["danger"], width=2, dash="dash"),
            )
        )
        fig_nw.add_trace(
            go.Scatter(
                x=df_nw["Bulan"],
                y=df_nw["Kekayaan Bersih"],
                name="Kekayaan Bersih",
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(124, 92, 250, 0.16)",
                line=dict(color=palette["primary"], width=3, shape="spline"),
            )
        )
        fig_nw.update_layout(legend=dict(orientation="h", y=1.12))
        apply_plotly_theme(fig_nw, theme, height=340, privacy_mode=privacy)
        st.plotly_chart(fig_nw, width="stretch")

        df_nw_display = pd.DataFrame([
            {
                "Bulan": s["month_key"],
                "Total Aset": fmt(int(s["total_assets"])),
                "Total Liabilitas": fmt(int(s["total_liabilities"])),
                "Kekayaan Bersih": fmt(int(s["net_worth"])),
            }
            for s in snaps
        ])
        st.dataframe(df_nw_display, width="stretch", hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)
