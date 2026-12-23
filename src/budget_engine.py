"""Automatic monthly budget composer, rollover calculator, and daily pace insights.

Faithfully ported from SakuPintar's BudgetAutoComposer.kt and PaydayCycleManager.kt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Dict, List, Optional

from src.models import (
    BudgetGroup,
    BudgetStrategy,
    ExpenseCategory,
    resolve_payday_cycle,
    shift_month_key,
)


# ==============================================================================
# MODUL: src/budget_engine.py
# Deskripsi: Mesin perhitungan anggaran otomatis bulanan:
#            - Strategi 50/30/20, 60/10/30, Adaptif (65% riwayat + 35% baseline), Kustom
#            - Rollover sisa anggaran positif dari bulan sebelumnya
#            - Kalkulasi Batas Aman Pengeluaran Harian & status (SAFE/CAUTION/OVER)
# Catatan konsep DDP: Pembagian plafon ke tiap kategori dilakukan secara ITERATIF
#            (perulangan for dengan penyerapan sisa pembulatan pada elemen terakhir),
#            BUKAN dengan rekursi.
# ==============================================================================

# Enum status kecepatan pemakaian anggaran
class BudgetPaceStatus(Enum):
    SAFE = "SAFE"
    CAUTION = "CAUTION"
    OVER = "OVER"


# Hasil ringkasan perhitungan anggaran harian yang dipakai Dashboard, Asisten, dan Ekspor
@dataclass(frozen=True)
class DailyBudgetInsight:
    total_budget: int
    total_spent: int
    remaining_budget: int
    days_in_month: int
    days_remaining: int
    daily_safe_limit: int
    today_spent: int
    today_remaining: int
    pace_status: BudgetPaceStatus
    rollover_amount: int = 0

    # Properti rasio pemakaian anggaran (mis. 0.85 berarti 85% terpakai)
    @property
    def usage_ratio(self) -> float:
        if self.total_budget <= 0:
            return 0.0
        return self.total_spent / float(self.total_budget)


# Membulatkan nominal ke kelipatan unit terdekat (mis. Rp 10.000) agar plafon rapi
def _round_to_unit(value: float, unit: int) -> int:
    if value <= 0:
        return 0
    safe_unit = max(1, int(unit))
    return int(round(value / safe_unit) * safe_unit)


# Membagi total dana (pool) ke daftar kategori secara iteratif (for loop)
# Kategori terakhir otomatis menyerap selisih pembulatan agar total persis sama dengan pool
def _allocate_group(
    pool: int,
    categories: List[ExpenseCategory],
    rounding_unit: int,
) -> Dict[str, int]:
    output: Dict[str, int] = {}
    if not categories:
        return output
    allocated = 0
    for idx, cat in enumerate(categories):
        if idx == len(categories) - 1:
            output[cat.name] = max(0, pool - allocated)
        else:
            share = min(max(0, pool - allocated), _round_to_unit(pool * cat.default_weight, rounding_unit))
            output[cat.name] = share
            allocated += share
    return output


def compose_budget(
    month_key: str,
    monthly_income: int,
    strategy: BudgetStrategy = BudgetStrategy.BALANCED_50_30_20,
    historical_expenses: Optional[List[dict]] = None,
    custom_needs_percent: Optional[int] = None,
    custom_wants_percent: Optional[int] = None,
    custom_savings_percent: Optional[int] = None,
    rounding_unit: int = 10_000,
) -> dict:
    """Compose a complete monthly budget with category limits using SakuPintar's algorithm."""
    # Pastikan input pendapatan & persentase berada di rentang valid (0-100)
    income = max(0, int(monthly_income))
    needs_pct = max(0, min(100, strategy.needs_percent if custom_needs_percent is None else int(custom_needs_percent)))
    wants_pct = max(0, min(100 - needs_pct, strategy.wants_percent if custom_wants_percent is None else int(custom_wants_percent)))
    savings_pct = max(0, min(100, (100 - needs_pct - wants_pct) if custom_savings_percent is None else int(custom_savings_percent)))

    # Jika jumlah ketiga persen bukan 100%, kembalikan ke rasio default strategi
    if needs_pct + wants_pct + savings_pct != 100:
        needs_pct = strategy.needs_percent
        wants_pct = strategy.wants_percent
        savings_pct = 100 - needs_pct - wants_pct

    # Sisihkan target tabungan terlebih dahulu; sisanya menjadi dana belanja (spendable_pool)
    safe_unit = max(1, int(rounding_unit))
    savings_target = min(income, _round_to_unit((income * savings_pct) / 100.0, safe_unit))
    spendable_pool = max(0, income - savings_target)

    # Pilih algoritma alokasi: adaptif berbasis riwayat atau proporsional standar
    hist = historical_expenses or []
    if strategy == BudgetStrategy.ADAPTIVE_HISTORY and hist:
        category_budgets = _compose_adaptive_map(spendable_pool, hist, safe_unit)
    else:
        category_budgets = _compose_proportional_map(spendable_pool, needs_pct, wants_pct, safe_unit)

    return {
        "month_key": month_key,
        "monthly_income": income,
        "strategy": strategy.name,
        "savings_target": savings_target,
        "needs_percent": needs_pct,
        "wants_percent": wants_pct,
        "savings_percent": savings_pct,
        "category_budgets": category_budgets,
    }


# Membagi dana belanja ke grup Kebutuhan (NEEDS) dan Gaya Hidup (WANTS) lalu ke tiap kategori
def _compose_proportional_map(
    spendable_pool: int,
    needs_percent: int,
    wants_percent: int,
    rounding_unit: int,
) -> Dict[str, int]:
    if spendable_pool <= 0:
        return {c.name: 0 for c in ExpenseCategory}

    total_spend_pct = max(1, needs_percent + wants_percent)
    needs_pool = min(
        spendable_pool,
        _round_to_unit(spendable_pool * (needs_percent / float(total_spend_pct)), rounding_unit),
    )
    wants_pool = max(0, spendable_pool - needs_pool)

    needs_cats = [c for c in ExpenseCategory if c.group == BudgetGroup.NEEDS]
    wants_cats = [c for c in ExpenseCategory if c.group == BudgetGroup.WANTS]

    result: Dict[str, int] = {}
    result.update(_allocate_group(needs_pool, needs_cats, rounding_unit))
    result.update(_allocate_group(wants_pool, wants_cats, rounding_unit))
    return result


def _compose_adaptive_map(
    spendable_pool: int,
    historical_expenses: List[dict],
    rounding_unit: int,
) -> Dict[str, int]:
    """Blend 65% actual spending pattern with 35% balanced baseline so zero-spend categories retain a cushion."""
    if spendable_pool <= 0:
        return {c.name: 0 for c in ExpenseCategory}

    # Hitung rasio riwayat aktual per kategori (pakai dict accumulator)
    total_hist = float(max(1, sum(int(e.get("amount", 0)) for e in historical_expenses)))
    by_cat: Dict[ExpenseCategory, float] = {c: 0.0 for c in ExpenseCategory}
    for exp in historical_expenses:
        cat = ExpenseCategory.from_key(exp.get("category", "OTHER"))
        by_cat[cat] += float(exp.get("amount", 0))

    # Gabungkan 65% bobot pola belanja aktual + 35% bobot baseline seimbang
    raw_weights: Dict[ExpenseCategory, float] = {}
    for cat in ExpenseCategory:
        hist_ratio = by_cat[cat] / total_hist
        baseline = cat.default_weight * (0.625 if cat.group == BudgetGroup.NEEDS else 0.375)
        raw_weights[cat] = (hist_ratio * 0.65) + (baseline * 0.35)

    # Normalisasi bobot agar berjumlah 1.0, lalu bagikan dengan serapan sisa pada kategori terakhir
    weight_sum = max(0.0001, sum(raw_weights.values()))
    cats = list(ExpenseCategory)
    result: Dict[str, int] = {}
    allocated = 0
    for idx, cat in enumerate(cats):
        if idx == len(cats) - 1:
            result[cat.name] = max(0, spendable_pool - allocated)
        else:
            norm_w = raw_weights[cat] / weight_sum
            amt = min(max(0, spendable_pool - allocated), _round_to_unit(spendable_pool * norm_w, rounding_unit))
            result[cat.name] = amt
            allocated += amt
    return result


def calculate_rollover_amount(
    prev_budget: Optional[dict],
    prev_expenses: List[dict],
    rollover_enabled: bool = True,
) -> int:
    """Carry over positive unspent budget surplus from the immediately preceding month."""
    if not rollover_enabled or not prev_budget:
        return 0
    prev_alloc = sum(int(v) for v in (prev_budget.get("category_budgets") or {}).values())
    prev_spent = sum(int(e.get("amount", 0)) for e in prev_expenses)
    return max(0, prev_alloc - prev_spent)


# Menghitung metrik kesehatan harian: total anggaran (+rollover), sisa, batas aman harian, dan status
def calculate_daily_insight(
    budget: Optional[dict],
    month_expenses: List[dict],
    month_key: str,
    today: Optional[date] = None,
    payday_start_day: int = 1,
    rollover_amount: int = 0,
) -> DailyBudgetInsight:
    ref = today or date.today()
    cycle = resolve_payday_cycle(month_key, payday_start_day, ref)
    days_in_month = cycle.total_days

    alloc_sum = sum(int(v) for v in ((budget or {}).get("category_budgets") or {}).values())
    effective_rollover = max(0, int(rollover_amount)) if budget else 0
    total_budget = alloc_sum + effective_rollover
    total_spent = sum(int(e.get("amount", 0)) for e in month_expenses)
    remaining = total_budget - total_spent

    days_remaining = cycle.days_remaining_from(ref)
    today_iso = ref.isoformat()
    today_spent = sum(int(e.get("amount", 0)) for e in month_expenses if e.get("expense_date") == today_iso)

    # Batas aman harian dihitung dari sisa anggaran di AWAL hari ini dibagi sisa hari siklus
    remaining_start_of_day = max(0, total_budget - (total_spent - today_spent))
    daily_safe_limit = (remaining_start_of_day // days_remaining) if (days_remaining > 0 and total_budget > 0) else 0
    today_remaining = daily_safe_limit - today_spent

    # Klasifikasi status anggaran: OVER (melebihi total), CAUTION (>=85% atau lewat batas harian), SAFE
    ratio = (total_spent / float(total_budget)) if total_budget > 0 else 0.0
    if total_budget <= 0:
        status = BudgetPaceStatus.SAFE
    elif remaining < 0:
        status = BudgetPaceStatus.OVER
    elif ratio >= 0.85 or (daily_safe_limit > 0 and today_spent > daily_safe_limit):
        status = BudgetPaceStatus.CAUTION
    else:
        status = BudgetPaceStatus.SAFE

    return DailyBudgetInsight(
        total_budget=total_budget,
        total_spent=total_spent,
        remaining_budget=remaining,
        days_in_month=days_in_month,
        days_remaining=days_remaining,
        daily_safe_limit=daily_safe_limit,
        today_spent=today_spent,
        today_remaining=today_remaining,
        pace_status=status,
        rollover_amount=effective_rollover,
    )


# Helper pembungkus untuk mendapatkan month_key 1 bulan sebelumnya
def previous_month_key(month_key: str) -> str:
    return shift_month_key(month_key, -1)
