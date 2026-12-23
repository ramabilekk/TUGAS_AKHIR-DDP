"""Domain models, enums, currencies, tags, and payday cycle helpers for SakuPintar."""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
from typing import Dict, List, Optional, Tuple


# ==============================================================================
# MODUL: src/models.py
# Deskripsi: Mendefinisikan model domain (Enum & Dataclass), daftar 8 mata uang,
#            pemformatan nominal uang, ekstraksi #tag acara, perhitungan siklus
#            tanggal gajian (Payday Cycle), dan ekuivalen biaya langganan.
# Catatan konsep DDP: Tidak ada fungsi rekursif di modul ini. Pergeseran bulan
#            (shift_month_key) diselesaikan secara matematis dengan divmod()
#            sehingga berjalan O(1), tanpa iterasi maupun rekursi.
# ==============================================================================

# Enum pengelompokan anggaran: Kebutuhan Pokok (NEEDS) vs Gaya Hidup (WANTS)
class BudgetGroup(Enum):
    NEEDS = ("Kebutuhan Pokok", "Needs")
    WANTS = ("Gaya Hidup", "Wants")

    @property
    def label_id(self) -> str:
        return self.value[0]

    @property
    def label_en(self) -> str:
        return self.value[1]

    def label(self, lang: str = "id") -> str:
        return self.label_en if lang == "en" else self.label_id


# Enum 7 kategori pengeluaran beserta label ID/EN, ikon, grup, warna grafik, dan bobot default
# Format tuple value: (label_id, label_en, short_label, icon, group, color, default_weight)
class ExpenseCategory(Enum):
    FOOD = ("Makan & Minum", "Food & Dining", "Makan", "🍽️", BudgetGroup.NEEDS, "#EA580C", 0.38)
    BILLS = ("Tagihan & Rumah", "Bills & Home", "Tagihan", "🏠", BudgetGroup.NEEDS, "#2563EB", 0.32)
    TRANSPORT = ("Transportasi", "Transport", "Transport", "🚗", BudgetGroup.NEEDS, "#4338CA", 0.18)
    HEALTH = ("Kesehatan", "Health", "Sehat", "💊", BudgetGroup.NEEDS, "#0284C7", 0.12)
    SHOPPING = ("Belanja", "Shopping", "Belanja", "🛍️", BudgetGroup.WANTS, "#D97706", 0.45)
    ENTERTAINMENT = ("Hiburan", "Entertainment", "Hiburan", "🎬", BudgetGroup.WANTS, "#BE185D", 0.35)
    OTHER = ("Lainnya", "Other", "Lainnya", "📦", BudgetGroup.WANTS, "#57534E", 0.20)

    @property
    def label_id(self) -> str:
        return self.value[0]

    @property
    def label_en(self) -> str:
        return self.value[1]

    @property
    def short_label(self) -> str:
        return self.value[2]

    @property
    def icon(self) -> str:
        return self.value[3]

    @property
    def group(self) -> BudgetGroup:
        return self.value[4]

    @property
    def color(self) -> str:
        return self.value[5]

    @property
    def default_weight(self) -> float:
        return self.value[6]

    def label(self, lang: str = "id") -> str:
        return self.label_en if lang == "en" else self.label_id

    def display(self, lang: str = "id") -> str:
        return f"{self.icon} {self.label(lang)}"

    @classmethod
    def from_key(cls, key: str) -> "ExpenseCategory":
        try:
            return cls[str(key).upper()]
        except (KeyError, AttributeError):
            return cls.OTHER


# Enum 4 metode pembayaran utama yang sekaligus menjadi dompet bawaan pengguna
class PaymentMethod(Enum):
    QRIS = ("QRIS", "QRIS", "📱", "#0A876A")
    CASH = ("Tunai", "Cash", "💵", "#0284C7")
    TRANSFER = ("Transfer", "Bank Transfer", "🏦", "#4F46E5")
    CARD = ("Kartu", "Card", "💳", "#B76E14")

    @property
    def label_id(self) -> str:
        return self.value[0]

    @property
    def label_en(self) -> str:
        return self.value[1]

    @property
    def icon(self) -> str:
        return self.value[2]

    @property
    def color(self) -> str:
        return self.value[3]

    def label(self, lang: str = "id") -> str:
        return self.label_en if lang == "en" else self.label_id

    def display(self, lang: str = "id") -> str:
        return f"{self.icon} {self.label(lang)}"

    @classmethod
    def from_key(cls, key: str) -> "PaymentMethod":
        try:
            return cls[str(key).upper()]
        except (KeyError, AttributeError):
            return cls.QRIS


# Enum 4 strategi penyusunan anggaran otomatis beserta rasio persen default
class BudgetStrategy(Enum):
    BALANCED_50_30_20 = (
        "Seimbang 50 / 30 / 20",
        "Balanced 50 / 30 / 20",
        "50% Kebutuhan Pokok, 30% Gaya Hidup, 20% Tabungan",
        50, 30, 20,
    )
    FRUGAL_60_10_30 = (
        "Hemat Maksimal 60 / 10 / 30",
        "Max Saver 60 / 10 / 30",
        "Fokus kebutuhan pokok & 30% tabungan agresif",
        60, 10, 30,
    )
    ADAPTIVE_HISTORY = (
        "Adaptif Berbasis Riwayat",
        "Adaptive History-Based",
        "Menyesuaikan alokasi dari 65% pola belanja aktual + 35% baseline",
        50, 30, 20,
    )
    CUSTOM = (
        "Kustom Manual",
        "Custom Manual",
        "Atur sendiri persentase & batas tiap kategori",
        50, 30, 20,
    )

    @property
    def title_id(self) -> str:
        return self.value[0]

    @property
    def title_en(self) -> str:
        return self.value[1]

    @property
    def subtitle_id(self) -> str:
        return self.value[2]

    @property
    def needs_percent(self) -> int:
        return self.value[3]

    @property
    def wants_percent(self) -> int:
        return self.value[4]

    @property
    def savings_percent(self) -> int:
        return self.value[5]

    def title(self, lang: str = "id") -> str:
        return self.title_en if lang == "en" else self.title_id

    @classmethod
    def from_key(cls, key: str) -> "BudgetStrategy":
        try:
            return cls[str(key).upper()]
        except (KeyError, AttributeError):
            return cls.BALANCED_50_30_20


# Enum kategori tujuan Celengan Impian (Savings Goals)
class SavingsGoalCategory(Enum):
    EMERGENCY = ("Dana Darurat", "Emergency Fund", "🛡️", "#2563EB")
    GADGET = ("Gadget & Kerja", "Gadget & Work", "💻", "#4F46E5")
    TRAVEL = ("Liburan", "Travel", "✈️", "#0EA5E9")
    VEHICLE = ("Kendaraan", "Vehicle", "🛵", "#D97706")
    EDUCATION = ("Pendidikan", "Education", "🎓", "#0284C7")
    HOME = ("Rumah", "Home", "🏡", "#BE185D")
    OTHER = ("Lainnya", "Other", "🎯", "#57534E")

    @property
    def label_id(self) -> str:
        return self.value[0]

    @property
    def label_en(self) -> str:
        return self.value[1]

    @property
    def icon(self) -> str:
        return self.value[2]

    @property
    def color(self) -> str:
        return self.value[3]

    def label(self, lang: str = "id") -> str:
        return self.label_en if lang == "en" else self.label_id

    def display(self, lang: str = "id") -> str:
        return f"{self.icon} {self.label(lang)}"

    @classmethod
    def from_key(cls, key: str) -> "SavingsGoalCategory":
        try:
            return cls[str(key).upper()]
        except (KeyError, AttributeError):
            return cls.OTHER


# Enum siklus tagihan langganan (Mingguan / Bulanan / Tahunan)
class SubscriptionCycle(Enum):
    WEEKLY = ("Mingguan", "Weekly")
    MONTHLY = ("Bulanan", "Monthly")
    YEARLY = ("Tahunan", "Yearly")

    @property
    def label_id(self) -> str:
        return self.value[0]

    @property
    def label_en(self) -> str:
        return self.value[1]

    def label(self, lang: str = "id") -> str:
        return self.label_en if lang == "en" else self.label_id

    @classmethod
    def from_key(cls, key: str) -> "SubscriptionCycle":
        try:
            return cls[str(key).upper()]
        except (KeyError, AttributeError):
            return cls.MONTHLY


# Enum jenis catatan utang/piutang
class DebtType(Enum):
    OWED_TO_ME = ("Piutang (Dipinjam Orang)", "Receivable (Owed to Me)")
    I_OWE = ("Utang (Saya Berutang)", "Payable (I Owe)")

    @property
    def label_id(self) -> str:
        return self.value[0]

    @property
    def label_en(self) -> str:
        return self.value[1]

    def label(self, lang: str = "id") -> str:
        return self.label_en if lang == "en" else self.label_id

    @classmethod
    def from_key(cls, key: str) -> "DebtType":
        try:
            return cls[str(key).upper()]
        except (KeyError, AttributeError):
            return cls.OWED_TO_ME


# Dataclass immutable (frozen=True) untuk spesifikasi masing-masing mata uang
@dataclass(frozen=True)
class CurrencySpec:
    code: str
    symbol: str
    display_name: str
    default_income: int
    rounding_unit: int
    space_after_symbol: bool
    income_presets: Tuple[Tuple[int, str], ...]


CURRENCIES: Dict[str, CurrencySpec] = {
    "IDR": CurrencySpec("IDR", "Rp", "IDR (Rp)", 8_000_000, 10_000, True,
                        ((5_000_000, "5 jt"), (8_000_000, "8 jt"), (10_000_000, "10 jt"), (15_000_000, "15 jt"))),
    "USD": CurrencySpec("USD", "$", "USD ($)", 3_500, 10, False,
                        ((2_000, "$2k"), (3_500, "$3.5k"), (5_000, "$5k"), (8_000, "$8k"))),
    "EUR": CurrencySpec("EUR", "€", "EUR (€)", 3_000, 10, False,
                        ((2_000, "€2k"), (3_000, "€3k"), (4_500, "€4.5k"), (7_000, "€7k"))),
    "SGD": CurrencySpec("SGD", "S$", "SGD (S$)", 4_500, 10, False,
                        ((2_500, "S$2.5k"), (4_500, "S$4.5k"), (6_500, "S$6.5k"), (10_000, "S$10k"))),
    "MYR": CurrencySpec("MYR", "RM", "MYR (RM)", 5_000, 20, True,
                        ((3_000, "RM3k"), (5_000, "RM5k"), (8_000, "RM8k"), (12_000, "RM12k"))),
    "JPY": CurrencySpec("JPY", "¥", "JPY (¥)", 300_000, 1_000, False,
                        ((200_000, "¥200k"), (300_000, "¥300k"), (450_000, "¥450k"), (600_000, "¥600k"))),
    "SAR": CurrencySpec("SAR", "SAR", "SAR", 10_000, 50, True,
                        ((6_000, "6k"), (10_000, "10k"), (15_000, "15k"), (25_000, "25k"))),
    "AUD": CurrencySpec("AUD", "A$", "AUD (A$)", 5_000, 10, False,
                        ((3_000, "A$3k"), (5_000, "A$5k"), (7_500, "A$7.5k"), (10_000, "A$10k"))),
}


# Mengambil spesifikasi mata uang; fallback ke IDR jika kode tidak dikenal
def get_currency(code: str) -> CurrencySpec:
    return CURRENCIES.get((code or "IDR").upper(), CURRENCIES["IDR"])


# Memformat angka menjadi teks uang (titik ribuan untuk IDR, koma untuk lainnya)
# Jika privacy_mode aktif, nominal disamarkan menjadi '••••••'
def format_money(amount: int | float, currency_code: str = "IDR", privacy_mode: bool = False) -> str:
    """Format monetary value with thousand dots (ID style for IDR) or commas, respecting privacy mask."""
    spec = get_currency(currency_code)
    prefix = f"{spec.symbol} " if spec.space_after_symbol else spec.symbol
    if privacy_mode:
        return f"{prefix}••••••"
    sign = "-" if amount < 0 else ""
    abs_val = int(round(abs(amount)))
    if spec.code == "IDR":
        formatted = f"{abs_val:,}".replace(",", ".")
    else:
        formatted = f"{abs_val:,}"
    return f"{sign}{prefix}{formatted}"


# Daftar tag acara bawaan dan regex untuk mendeteksi #tag sepanjang 2-24 karakter
PRESET_EVENT_TAGS: List[str] = ["#liburan", "#mudik", "#kerja", "#renovasi", "#acara", "#proyek"]
_TAG_REGEX = re.compile(r"#[A-Za-z0-9_]{2,24}")


# Membersihkan dan menormalisasi satu tag menjadi huruf kecil berawalan '#'
def normalize_tag(raw: str) -> Optional[str]:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "", raw.strip().lstrip("#")).lower()[:24]
    return f"#{cleaned}" if len(cleaned) >= 2 else None


# Mengekstrak seluruh #tag unik dari teks catatan menggunakan regex (mempertahankan urutan)
def extract_tags(note: str) -> List[str]:
    if not note or "#" not in note:
        return []
    seen: List[str] = []
    for match in _TAG_REGEX.findall(note):
        low = match.lower()
        if low not in seen:
            seen.append(low)
    return seen


# Menghitung frekuensi setiap #tag dari seluruh daftar transaksi lalu mengurutkan terbanyak -> alfabet
def collect_all_tags(expenses: List[dict]) -> List[Tuple[str, int]]:
    counts: Dict[str, int] = {}
    for exp in expenses:
        for tag in extract_tags(exp.get("note", "")):
            counts[tag] = counts.get(tag, 0) + 1
    return sorted(counts.items(), key=lambda x: (-x[1], x[0]))


# Dataclass rentang tanggal siklus gajian (mis. 25 Nov - 24 Des untuk payday_start_day=25)
@dataclass(frozen=True)
class PaydayCycleRange:
    month_key: str
    start_date: date
    end_date: date
    payday_start_day: int

    @property
    def total_days(self) -> int:
        return max(1, (self.end_date - self.start_date).days + 1)

    @property
    def is_custom_cycle(self) -> bool:
        return self.payday_start_day > 1

    def contains(self, d: date) -> bool:
        return self.start_date <= d <= self.end_date

    def days_remaining_from(self, today: Optional[date] = None) -> int:
        ref = today or date.today()
        if ref > self.end_date:
            return 0
        if ref < self.start_date:
            return self.total_days
        return max(1, (self.end_date - ref).days + 1)

    def label(self) -> str:
        return f"{self.start_date.strftime('%d %b')} – {self.end_date.strftime('%d %b %Y')}"


# Memecah string 'YYYY-MM' menjadi tuple (tahun, bulan); fallback ke tanggal hari ini jika invalid
def parse_month_key(month_key: str, fallback: Optional[date] = None) -> Tuple[int, int]:
    ref = fallback or date.today()
    try:
        y_str, m_str = month_key.split("-")
        y, m = int(y_str), int(m_str)
        if 1 <= m <= 12 and 2000 <= y <= 2100:
            return y, m
    except Exception:
        pass
    return ref.year, ref.month


# Menggeser month_key maju/mundur sejumlah delta_months menggunakan aritmatika modular divmod()
# Contoh: '2026-01' digeser -1 -> '2025-12' (tanpa perulangan atau fungsi rekursif)
def shift_month_key(month_key: str, delta_months: int) -> str:
    y, m = parse_month_key(month_key)
    total = (y * 12 + (m - 1)) + delta_months
    new_y, new_m = divmod(total, 12)
    return f"{new_y:04d}-{new_m + 1:02d}"


# Menentukan label periode bulan aktif berdasarkan tanggal gajian (jika hari >= payday, masuk siklus bulan berikutnya)
def current_cycle_month_key(payday_start_day: int = 1, today: Optional[date] = None) -> str:
    ref = today or date.today()
    day = max(1, min(28, int(payday_start_day)))
    mk = f"{ref.year:04d}-{ref.month:02d}"
    if day > 1 and ref.day >= day:
        return shift_month_key(mk, 1)
    return mk


# Menghitung rentang start_date s.d. end_date dari suatu month_key dan tanggal gajian (1-28)
def resolve_payday_cycle(month_key: str, payday_start_day: int = 1, today: Optional[date] = None) -> PaydayCycleRange:
    day = max(1, min(28, int(payday_start_day)))
    y, m = parse_month_key(month_key, fallback=today)
    last_day = calendar.monthrange(y, m)[1]
    mk = f"{y:04d}-{m:02d}"
    if day <= 1:
        return PaydayCycleRange(mk, date(y, m, 1), date(y, m, last_day), 1)

    prev_y, prev_m = parse_month_key(shift_month_key(mk, -1))
    prev_last = calendar.monthrange(prev_y, prev_m)[1]
    start_d = date(prev_y, prev_m, min(day, prev_last))
    end_d = date(y, m, max(1, min(day - 1, last_day)))
    return PaydayCycleRange(mk, start_d, end_d, day)


# Mengonversi biaya langganan (mingguan/bulanan/tahunan) ke estimasi setara per bulan
def subscription_monthly_equivalent(amount: int, cycle: str) -> int:
    c = SubscriptionCycle.from_key(cycle)
    if c == SubscriptionCycle.WEEKLY:
        return int((amount * 52) // 12)
    if c == SubscriptionCycle.YEARLY:
        return int(amount // 12)
    return int(amount)


# Mengonversi biaya langganan ke estimasi setara per tahun
def subscription_yearly_equivalent(amount: int, cycle: str) -> int:
    c = SubscriptionCycle.from_key(cycle)
    if c == SubscriptionCycle.WEEKLY:
        return int(amount * 52)
    if c == SubscriptionCycle.YEARLY:
        return int(amount)
    return int(amount * 12)


# Menghitung sisa hari menuju tanggal perpanjangan langganan berikutnya
# Catatan: untuk siklus YEARLY saat ini masih dihitung seperti MONTHLY (berdasar renewal_day bulan ini/berikutnya)
def subscription_days_until_renewal(renewal_day: int, cycle: str, today: Optional[date] = None) -> int:
    ref = today or date.today()
    c = SubscriptionCycle.from_key(cycle)
    if c == SubscriptionCycle.WEEKLY:
        target_dow = ((max(1, renewal_day) - 1) % 7) + 1
        return (target_dow - ref.isoweekday() + 7) % 7

    last_day = calendar.monthrange(ref.year, ref.month)[1]
    clamped = max(1, min(renewal_day, last_day))
    this_month_date = date(ref.year, ref.month, clamped)
    if this_month_date >= ref:
        next_date = this_month_date
    else:
        next_y, next_m = parse_month_key(shift_month_key(f"{ref.year:04d}-{ref.month:02d}", 1))
        next_last = calendar.monthrange(next_y, next_m)[1]
        next_date = date(next_y, next_m, max(1, min(renewal_day, next_last)))
    return max(0, (next_date - ref).days)
