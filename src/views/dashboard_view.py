"""Beranda (Dashboard) Screen for SakuPintar v3.0."""

from __future__ import annotations

import html
from datetime import date, timedelta
from typing import Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import database as db
from src.budget_engine import calculate_daily_insight, calculate_rollover_amount, previous_month_key
from src.exporters import export_expenses_csv, export_monthly_excel, export_monthly_pdf
from src.models import (
    ExpenseCategory,
    PaymentMethod,
    format_money,
    resolve_payday_cycle,
    shift_month_key,
    subscription_days_until_renewal,
)
from src.smart_assistant import generate_financial_insight
from src.ui_theme import apply_plotly_theme, get_palette, render_glass_kpi, status_pill_html


# ==============================================================================
# VIEW: src/views/dashboard_view.py
# Deskripsi: Halaman Beranda (Dashboard) yang menampilkan:
#            - Kartu hero sisa anggaran & status kesehatan (AMAN/PERHATIAN/BOROS)
#            - 4 kartu KPI utama (Batas Aman Harian, Total Pengeluaran, Tabungan, Net Worth)
#            - Pengingat jatuh tempo langganan (<= 5 hari lagi)
#            - Grafik Batang 7 hari terakhir + garis Batas Aman Harian
#            - Grafik Donut distribusi kategori bulanan
#            - Grafik Tren 6 bulan terakhir (Anggaran vs Pengeluaran)
#            - Kartu Wawasan Pintar Offline, progres tiap kategori, tabel transaksi terbaru
#            - Tombol ekspor laporan bulanan (.xlsx, .pdf, .csv)
# ==============================================================================

# Merender halaman Beranda berdasarkan pengguna aktif dan periode month_key
def render_dashboard(user: dict, month_key: str) -> None:
    # Ambil konfigurasi pengguna & definisikan helper lokal fmt() untuk pemformatan uang
    uid = user["id"]
    theme = user.get("theme", "dark")
    currency = user.get("currency", "IDR")
    privacy = bool(user.get("privacy_mode", 0))
    payday = int(user.get("payday_start_day", 1))
    rollover_on = bool(user.get("rollover_enabled", 1))
    palette = get_palette(theme)

    def fmt(val: int | float) -> str:
        return format_money(val, currency, privacy)

    # Tarik data periode aktif & periode sebelumnya (untuk menghitung rollover surplus)
    cycle = resolve_payday_cycle(month_key, payday)
    month_expenses = db.list_expenses_in_cycle(uid, month_key, payday)
    all_expenses = db.list_expenses(uid)
    budget = db.get_budget(uid, month_key)

    prev_mk = previous_month_key(month_key)
    prev_budget = db.get_budget(uid, prev_mk)
    prev_expenses = db.list_expenses_in_cycle(uid, prev_mk, payday)
    rollover_amt = calculate_rollover_amount(prev_budget, prev_expenses, rollover_on)

    insight = calculate_daily_insight(
        budget=budget,
        month_expenses=month_expenses,
        month_key=month_key,
        payday_start_day=payday,
        rollover_amount=rollover_amt,
    )
    subscriptions = db.list_subscriptions(uid)
    savings_goals = db.list_savings_goals(uid)
    smart = generate_financial_insight(
        insight, month_expenses, budget, subscriptions, savings_goals, currency, privacy
    )
    nw = db.compute_current_net_worth(uid)

    # Kartu Hero Utama: sisa anggaran periode, persentase terpakai, dan status kesehatan
    pct_used = min(100, int(round(insight.usage_ratio * 100))) if insight.total_budget > 0 else 0
    pill = status_pill_html(insight.pace_status.value)
    rollover_badge = (
        f" · termasuk Rollover +{fmt(insight.rollover_amount)}" if insight.rollover_amount > 0 else ""
    )

    st.markdown(
        f"""
        <div class="sp-hero">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                <div>
                    <div class="sp-hero-sub">SISA ANGGARAN PERIODE ({html.escape(cycle.label())})</div>
                    <div class="sp-hero-amount">{html.escape(fmt(insight.remaining_budget))}</div>
                </div>
                <div style="text-align:right;">
                    {pill}
                    <div class="sp-hero-sub" style="margin-top:8px;">Terpakai {pct_used}% dari {html.escape(fmt(insight.total_budget))}{html.escape(rollover_badge)}</div>
                </div>
            </div>
            <div class="sp-prog-track">
                <div class="sp-prog-fill" style="width:{pct_used}%;background:#7C5CFA;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Tampilan bantu untuk akun baru (kosong) agar bisa langsung memuat Data Demo
    if not all_expenses and not budget:
        c_info, c_btn = st.columns([3, 1.2])
        with c_info:
            st.info("👋 Akun Anda masih kosong. Mulai catat transaksi atau muat **Data Demo SakuPintar** untuk melihat seluruh grafik dan fitur.")
        with c_btn:
            if st.button("✨ Isi Data Demo", type="primary", width="stretch"):
                db.seed_demo_data(uid)
                st.toast("Data demo berhasil ditambahkan!", icon="✅")
                st.rerun()

    # 4 Kartu KPI Utama (Batas Aman Harian, Total Pengeluaran, Target Tabungan, Kekayaan Bersih)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_glass_kpi(
            "Batas Aman Harian",
            fmt(insight.daily_safe_limit),
            f"Hari ini: {fmt(insight.today_spent)} · Sisa {insight.days_remaining} hari",
            accent=palette["primary"],
        )
    with k2:
        render_glass_kpi(
            "Total Pengeluaran",
            fmt(insight.total_spent),
            f"{len(month_expenses)} transaksi pada periode ini",
            accent=palette["danger"] if insight.remaining_budget < 0 else palette["text"],
        )
    with k3:
        sav_target = int((budget or {}).get("savings_target", 0))
        render_glass_kpi(
            "Target Tabungan",
            fmt(sav_target),
            f"Total celengan: {fmt(nw['savings_total'])}",
            accent=palette["secondary"],
        )
    with k4:
        render_glass_kpi(
            "Kekayaan Bersih",
            fmt(nw["net_worth"]),
            f"Aset {fmt(nw['total_assets'])} · Utang {fmt(nw['total_liabilities'])}",
            accent=palette["tertiary"],
        )

    # Peringatan otomatis untuk langganan aktif yang jatuh tempo <= 5 hari lagi
    upcoming = []
    for sub in subscriptions:
        if sub.get("active"):
            d_left = subscription_days_until_renewal(int(sub["renewal_day"]), sub["billing_cycle"])
            if d_left <= 5:
                upcoming.append(f"**{sub['name']}** ({fmt(int(sub['amount']))}) jatuh tempo {d_left} hari lagi")
    if upcoming:
        st.warning("🔔 **Pengingat Jatuh Tempo Langganan:** " + " · ".join(upcoming[:3]))

    # Baris Grafik 1: Pengeluaran 7 Hari Terakhir (Bar Chart) & Distribusi Kategori (Donut Chart)
    col_left, col_right = st.columns([1.25, 1])

    with col_left:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("📊 Pengeluaran 7 Hari Terakhir")
        today = date.today()
        days_list = [today - timedelta(days=i) for i in range(6, -1, -1)]
        daily_map: Dict[str, int] = {d.isoformat(): 0 for d in days_list}
        for e in all_expenses:
            ed = e.get("expense_date", "")
            if ed in daily_map:
                daily_map[ed] += int(e.get("amount", 0))

        df_7d = pd.DataFrame({
            "Tanggal": [d.strftime("%d %b") for d in days_list],
            "Pengeluaran": [daily_map[d.isoformat()] for d in days_list],
        })
        fig_7d = go.Figure()
        fig_7d.add_trace(
            go.Bar(
                x=df_7d["Tanggal"],
                y=df_7d["Pengeluaran"],
                marker=dict(
                    color=[palette["danger"] if (insight.daily_safe_limit > 0 and v > insight.daily_safe_limit) else palette["primary"] for v in df_7d["Pengeluaran"]],
                    cornerradius=8,
                ),
                hovertemplate="%{x}<br><b>%{y:,.0f}</b><extra></extra>",
            )
        )
        if insight.daily_safe_limit > 0:
            fig_7d.add_hline(
                y=insight.daily_safe_limit,
                line_dash="dot",
                line_color=palette["tertiary"],
                annotation_text="Batas Aman",
                annotation_position="top right",
            )
        apply_plotly_theme(fig_7d, theme, height=290, privacy_mode=privacy)
        fig_7d.update_layout(showlegend=False, yaxis_title="", xaxis_title="")
        st.plotly_chart(fig_7d, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🍩 Distribusi Kategori Bulanan")
        cat_sums: Dict[str, int] = {}
        for e in month_expenses:
            cat = ExpenseCategory.from_key(e.get("category", "OTHER"))
            cat_sums[cat.name] = cat_sums.get(cat.name, 0) + int(e.get("amount", 0))

        if cat_sums:
            labels = [ExpenseCategory.from_key(k).label_id for k in cat_sums]
            values = list(cat_sums.values())
            colors = [ExpenseCategory.from_key(k).color for k in cat_sums]
            fig_donut = go.Figure(
                data=[
                    go.Pie(
                        labels=labels,
                        values=values,
                        hole=0.58,
                        marker=dict(colors=colors, line=dict(color="rgba(0,0,0,0.15)", width=2)),
                        textinfo="percent",
                        hovertemplate="%{label}<br><b>%{value:,.0f}</b> (%{percent})<extra></extra>",
                    )
                ]
            )
            apply_plotly_theme(fig_donut, theme, height=290, privacy_mode=privacy)
            fig_donut.update_layout(legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig_donut, width="stretch")
        else:
            st.info("Belum ada transaksi untuk ditampilkan pada grafik distribusi.")
        st.markdown("</div>", unsafe_allow_html=True)

    # Baris 2: Grafik Tren 6 Bulan Terakhir (iteratif via shift_month_key) & Kartu Wawasan Pintar
    col_trend, col_ai = st.columns([1.2, 1])

    with col_trend:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("📈 Tren Pengeluaran 6 Bulan Terakhir")
        months = [shift_month_key(month_key, -i) for i in range(5, -1, -1)]
        trend_rows = []
        for mk in months:
            exps_m = db.list_expenses_in_cycle(uid, mk, payday)
            bud_m = db.get_budget(uid, mk)
            alloc_m = sum(int(v) for v in ((bud_m or {}).get("category_budgets") or {}).values())
            trend_rows.append({
                "Bulan": mk,
                "Pengeluaran": sum(int(e["amount"]) for e in exps_m),
                "Anggaran": alloc_m,
            })
        df_tr = pd.DataFrame(trend_rows)
        fig_tr = go.Figure()
        fig_tr.add_trace(
            go.Scatter(
                x=df_tr["Bulan"],
                y=df_tr["Anggaran"],
                name="Anggaran",
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(77, 166, 255, 0.14)",
                line=dict(color=palette["secondary"], width=2.5, shape="spline"),
            )
        )
        fig_tr.add_trace(
            go.Scatter(
                x=df_tr["Bulan"],
                y=df_tr["Pengeluaran"],
                name="Pengeluaran",
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(124, 92, 250, 0.18)",
                line=dict(color=palette["primary"], width=2.8, shape="spline"),
            )
        )
        apply_plotly_theme(fig_tr, theme, height=275, privacy_mode=privacy)
        fig_tr.update_layout(legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig_tr, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_ai:
        st.markdown(
            f"""
            <div class="sp-card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <div class="sp-kpi-label">✨ WAWASAN PINTAR OFFLINE</div>
                    {status_pill_html(smart.status_level)}
                </div>
                <h4 style="margin:8px 0 6px 0;">{html.escape(smart.headline)}</h4>
                <p style="font-size:0.88rem;opacity:0.85;margin-bottom:10px;">{html.escape(smart.summary)}</p>
                <div style="font-size:0.82rem;font-weight:700;color:{palette['secondary']};margin-bottom:6px;">
                    🏆 {html.escape(smart.top_category_highlight)}
                </div>
                <div style="font-size:0.82rem;opacity:0.9;">
                    <strong>Skor Kesehatan Finansial: {smart.health_score}/100</strong>
                </div>
                <ul style="font-size:0.83rem;padding-left:18px;margin-top:8px;margin-bottom:2px;">
                    {''.join(f'<li>{html.escape(tip)}</li>' for tip in smart.action_tips)}
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Baris 3: Progress bar realisasi vs plafon untuk setiap kategori pengeluaran
    st.markdown('<div class="sp-card">', unsafe_allow_html=True)
    st.subheader("🎯 Progres Alokasi per Kategori")
    cat_limits = (budget or {}).get("category_budgets") or {}
    cat_spent_map: Dict[str, int] = {}
    for e in month_expenses:
        c = ExpenseCategory.from_key(e.get("category", "OTHER")).name
        cat_spent_map[c] = cat_spent_map.get(c, 0) + int(e.get("amount", 0))

    grid_cols = st.columns(2)
    for idx, cat in enumerate(ExpenseCategory):
        lim = int(cat_limits.get(cat.name, 0))
        sp = cat_spent_map.get(cat.name, 0)
        ratio = (sp / lim) if lim > 0 else (1.0 if sp > 0 else 0.0)
        pct = min(100, int(round(ratio * 100)))
        bar_color = palette["danger"] if (lim > 0 and sp > lim) else (palette["tertiary"] if ratio >= 0.85 else cat.color)
        status_note = f"Over {fmt(sp - lim)}" if (lim > 0 and sp > lim) else (f"Sisa {fmt(lim - sp)}" if lim > 0 else "Belum ada plafon")
        with grid_cols[idx % 2]:
            st.markdown(
                f"""
                <div style="margin-bottom:14px;">
                    <div style="display:flex;justify-content:space-between;font-size:0.88rem;font-weight:600;">
                        <span>{html.escape(cat.display())}</span>
                        <span style="font-family:'JetBrains Mono',monospace;">{html.escape(fmt(sp))} / {html.escape(fmt(lim))}</span>
                    </div>
                    <div class="sp-prog-track">
                        <div class="sp-prog-fill" style="width:{pct}%;background:{bar_color};"></div>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:0.75rem;opacity:0.74;margin-top:3px;">
                        <span>{html.escape(cat.group.label_id)}</span>
                        <span>{html.escape(status_note)}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.markdown("</div>", unsafe_allow_html=True)

    # Baris 4: Tabel 8 transaksi terbaru & panel unduh laporan Excel/PDF/CSV
    c_rec, c_exp = st.columns([1.35, 1])
    with c_rec:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🧾 Transaksi Terbaru")
        if month_expenses:
            rows = []
            for e in month_expenses[:8]:
                cat = ExpenseCategory.from_key(e["category"])
                pm = PaymentMethod.from_key(e["payment_method"])
                rows.append({
                    "Tanggal": e["expense_date"],
                    "Transaksi": e["title"],
                    "Kategori": cat.display(),
                    "Metode": pm.display(),
                    "Nominal": fmt(int(e["amount"])),
                    "Struk": "📎" if e.get("receipt_b64") else "-",
                })
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.caption("Belum ada transaksi pada periode ini.")
        st.markdown("</div>", unsafe_allow_html=True)

    with c_exp:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("📤 Ekspor Rekap Bulanan")
        st.caption(f"Unduh laporan periode **{month_key}** lengkap dengan ringkasan eksekutif, kategori, dan rincian transaksi.")

        excel_bytes = export_monthly_excel(month_key, user["full_name"], insight, budget, month_expenses, currency)
        pdf_bytes = export_monthly_pdf(month_key, user["full_name"], insight, budget, month_expenses, currency)
        csv_bytes = export_expenses_csv(month_expenses, currency)

        st.download_button(
            "📗 Unduh Laporan Excel (.xlsx)",
            data=excel_bytes,
            file_name=f"SakuPintar_Laporan_{month_key}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
            type="primary",
        )
        st.download_button(
            "📕 Unduh Dokumen PDF (.pdf)",
            data=pdf_bytes,
            file_name=f"SakuPintar_Laporan_{month_key}.pdf",
            mime="application/pdf",
            width="stretch",
        )
        st.download_button(
            "📄 Unduh Tabel CSV (.csv)",
            data=csv_bytes,
            file_name=f"SakuPintar_Transaksi_{month_key}.csv",
            mime="text/csv",
            width="stretch",
        )
        st.markdown("</div>", unsafe_allow_html=True)
