"""Auto Budget Planner Screen (50/30/20, 60/10/30, Adaptive, Custom, Payday Cycle & Rollover)."""

from __future__ import annotations

from typing import Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import database as db
from src.budget_engine import calculate_rollover_amount, compose_budget, previous_month_key
from src.models import (
    BudgetStrategy,
    ExpenseCategory,
    format_money,
    get_currency,
    resolve_payday_cycle,
)
from src.ui_theme import apply_plotly_theme, get_palette, render_glass_kpi


# ==============================================================================
# VIEW: src/views/budget_view.py
# Deskripsi: Halaman Perencana Anggaran Otomatis:
#            - Preset pendapatan cepat sesuai mata uang
#            - 4 strategi alokasi (50/30/20, 60/10/30, Adaptif Riwayat, Kustom Manual)
#            - Pengaturan siklus tanggal gajian (1-28) & fitur Rollover bulan lalu
#            - Grafik perbandingan Plafon vs Realisasi & editor plafon manual per kategori
# ==============================================================================

# Merender halaman Perencana Anggaran Otomatis
def render_budget_planner(user: dict, month_key: str) -> None:
    uid = user["id"]
    theme = user.get("theme", "dark")
    currency = user.get("currency", "IDR")
    privacy = bool(user.get("privacy_mode", 0))
    payday = int(user.get("payday_start_day", 1))
    rollover_on = bool(user.get("rollover_enabled", 1))
    spec = get_currency(currency)
    palette = get_palette(theme)

    def fmt(val: int | float) -> str:
        return format_money(val, currency, privacy)

    budget = db.get_budget(uid, month_key)
    month_expenses = db.list_expenses_in_cycle(uid, month_key, payday)
    all_expenses = db.list_expenses(uid)
    cycle = resolve_payday_cycle(month_key, payday)

    # Hitung rollover positif dari selisih anggaran & pengeluaran siklus sebelumnya
    prev_mk = previous_month_key(month_key)
    prev_budget = db.get_budget(uid, prev_mk)
    prev_expenses = db.list_expenses_in_cycle(uid, prev_mk, payday)
    rollover_amt = calculate_rollover_amount(prev_budget, prev_expenses, rollover_on)

    st.markdown(f"### 🧮 Perencana Anggaran Otomatis — `{month_key}` ({cycle.label()})")

    # Top Summary KPIs
    curr_income = int((budget or {}).get("monthly_income") or spec.default_income)
    curr_savings = int((budget or {}).get("savings_target") or 0)
    curr_alloc = sum(int(v) for v in ((budget or {}).get("category_budgets") or {}).values())

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_glass_kpi("Pendapatan Bulanan", fmt(curr_income), "Dasar perhitungan alokasi", accent=palette["primary"])
    with m2:
        render_glass_kpi("Anggaran Belanja", fmt(curr_alloc), f"Rollover: +{fmt(rollover_amt)}", accent=palette["secondary"])
    with m3:
        render_glass_kpi("Target Tabungan", fmt(curr_savings), f"{(budget or {}).get('savings_percent', 20)}% dari pendapatan", accent=palette["tertiary"])
    with m4:
        strat_lbl = BudgetStrategy.from_key((budget or {}).get("strategy", "BALANCED_50_30_20")).title_id
        render_glass_kpi("Strategi Aktif", strat_lbl, f"Tanggal gajian: Tgl {payday}")

    # Panel kiri: konfigurasi pendapatan, pilihan strategi & pengaturan siklus; Panel kanan: grafik perbandingan
    col_cfg, col_chart = st.columns([1.25, 1])

    with col_cfg:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("✨ Susun Anggaran Otomatis")

        # Income quick preset buttons
        p_cols = st.columns(len(spec.income_presets))
        income_state_key = f"budget_income_input_{uid}_{month_key}"
        if income_state_key not in st.session_state:
            st.session_state[income_state_key] = curr_income
        for idx, (preset_val, preset_lbl) in enumerate(spec.income_presets):
            if p_cols[idx].button(preset_lbl, key=f"inc_preset_{preset_val}_{month_key}", width="stretch"):
                st.session_state[income_state_key] = preset_val
                st.rerun()

        income_input = st.number_input(
            f"Pendapatan Bulanan ({spec.display_name})",
            min_value=0,
            step=spec.rounding_unit * 10,
            key=income_state_key,
        )
        st.caption(f"Format terbaca: **{fmt(income_input)}**")

        strat_keys = [s.name for s in BudgetStrategy]
        cur_strat = (budget or {}).get("strategy", BudgetStrategy.BALANCED_50_30_20.name)
        strat_idx = strat_keys.index(cur_strat) if cur_strat in strat_keys else 0
        chosen_strat_key = st.radio(
            "Pilih Strategi Anggaran",
            strat_keys,
            index=strat_idx,
            format_func=lambda k: f"{BudgetStrategy.from_key(k).title_id} — {BudgetStrategy.from_key(k).subtitle_id}",
        )
        chosen_strat = BudgetStrategy.from_key(chosen_strat_key)

        custom_needs = None
        custom_wants = None
        custom_savings = None
        if chosen_strat == BudgetStrategy.CUSTOM:
            sc1, sc2 = st.columns(2)
            with sc1:
                custom_needs = st.slider("Kebutuhan Pokok (%)", 10, 80, int((budget or {}).get("needs_percent", 50)))
            with sc2:
                max_w = max(0, 100 - custom_needs)
                custom_wants = st.slider("Gaya Hidup (%)", 0, max_w, min(max_w, int((budget or {}).get("wants_percent", 30))))
            custom_savings = 100 - custom_needs - custom_wants
            st.info(f"Komposisi Kustom: **{custom_needs}% Kebutuhan** · **{custom_wants}% Gaya Hidup** · **{custom_savings}% Tabungan**")

        if st.button("🚀 Hitung & Terapkan Anggaran Otomatis", type="primary", width="stretch"):
            composed = compose_budget(
                month_key=month_key,
                monthly_income=int(income_input),
                strategy=chosen_strat,
                historical_expenses=all_expenses,
                custom_needs_percent=custom_needs,
                custom_wants_percent=custom_wants,
                custom_savings_percent=custom_savings,
                rounding_unit=spec.rounding_unit,
            )
            db.upsert_budget(
                uid,
                month_key,
                composed["monthly_income"],
                composed["strategy"],
                composed["savings_target"],
                composed["needs_percent"],
                composed["wants_percent"],
                composed["savings_percent"],
                composed["category_budgets"],
            )
            st.toast(f"Anggaran {month_key} berhasil disusun ({chosen_strat.title_id})!", icon="✅")
            st.rerun()

        st.divider()
        st.markdown("#### ⚙️ Siklus Gajian & Rollover")
        cyc1, cyc2 = st.columns(2)
        with cyc1:
            new_payday = st.number_input("Tanggal Mulai Siklus (1–28)", min_value=1, max_value=28, value=payday)
        with cyc2:
            new_rollover = st.toggle("Aktifkan Rollover Sisa Bulan Lalu", value=rollover_on)
        if new_payday != payday or new_rollover != rollover_on:
            if st.button("💾 Simpan Pengaturan Siklus", width="stretch"):
                db.update_user_preferences(uid, payday_start_day=int(new_payday), rollover_enabled=1 if new_rollover else 0)
                st.toast("Pengaturan siklus & rollover disimpan!", icon="✅")
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    with col_chart:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("📊 Plafon vs Realisasi")
        cat_limits = (budget or {}).get("category_budgets") or {}
        cat_spent: Dict[str, int] = {}
        for e in month_expenses:
            k = ExpenseCategory.from_key(e.get("category", "OTHER")).name
            cat_spent[k] = cat_spent.get(k, 0) + int(e.get("amount", 0))

        df_cmp = pd.DataFrame([
            {
                "Kategori": c.short_label,
                "Plafon": int(cat_limits.get(c.name, 0)),
                "Terpakai": cat_spent.get(c.name, 0),
            }
            for c in ExpenseCategory
        ])
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Plafon", x=df_cmp["Kategori"], y=df_cmp["Plafon"], marker_color=palette["secondary"], marker_cornerradius=6))
        fig.add_trace(go.Bar(name="Terpakai", x=df_cmp["Kategori"], y=df_cmp["Terpakai"], marker_color=palette["primary"], marker_cornerradius=6))
        fig.update_layout(barmode="group", legend=dict(orientation="h", y=1.12))
        apply_plotly_theme(fig, theme, height=340, privacy_mode=privacy)
        st.plotly_chart(fig, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    # Editor manual plafon untuk masing-masing dari 7 kategori (disimpan sebagai strategi CUSTOM)
    st.markdown('<div class="sp-card">', unsafe_allow_html=True)
    st.subheader("🎛️ Atur Plafon Manual per Kategori")
    st.caption("Sesuaikan batas anggaran tiap kategori sesuai kebutuhan Anda bulan ini.")

    with st.form("manual_category_budget_form"):
        edited_limits: Dict[str, int] = {}
        cols = st.columns(2)
        for idx, cat in enumerate(ExpenseCategory):
            cur_lim = int(cat_limits.get(cat.name, 0))
            spent_val = cat_spent.get(cat.name, 0)
            with cols[idx % 2]:
                edited_limits[cat.name] = int(
                    st.number_input(
                        f"{cat.display()} ({cat.group.label_id}) · Terpakai: {fmt(spent_val)}",
                        min_value=0,
                        value=cur_lim,
                        step=spec.rounding_unit,
                        key=f"lim_{cat.name}_{month_key}",
                    )
                )
        manual_save = st.form_submit_button("💾 Simpan Plafon Manual", type="primary", width="stretch")
        if manual_save:
            total_manual = sum(edited_limits.values())
            sav_target = max(0, int(income_input) - total_manual)
            db.upsert_budget(
                uid,
                month_key,
                int(income_input),
                BudgetStrategy.CUSTOM.name,
                sav_target,
                int((budget or {}).get("needs_percent", 50)),
                int((budget or {}).get("wants_percent", 30)),
                int((budget or {}).get("savings_percent", 20)),
                edited_limits,
            )
            st.toast("Plafon manual per kategori berhasil disimpan!", icon="✅")
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
