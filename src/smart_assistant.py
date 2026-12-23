"""Offline Smart Finance Engine for SakuPintar (No API Key required).

Provides:
1. Natural Language "Isi Cepat" Expense Parser (Indonesian & English)
2. Structured Monthly Financial Health Analysis (AMAN / PERHATIAN / BOROS)
3. Interactive Offline Finance Advisor Chat powered by the user's real SQLite data
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Optional

from src.budget_engine import BudgetPaceStatus, DailyBudgetInsight
from src.models import (
    DebtType,
    ExpenseCategory,
    PaymentMethod,
    extract_tags,
    format_money,
    subscription_monthly_equivalent,
)


# ==============================================================================
# MODUL: src/smart_assistant.py
# Deskripsi: Mesin "Asisten Keuangan Pintar" 100% offline (tanpa API Key / LLM):
#            1. Parser bahasa alami "Isi Cepat" (regex + pencocokan kata kunci)
#            2. Generator diagnosis kesehatan finansial (skor 0-100 & 3 tips)
#            3. Chat tanya-jawab berbasis aturan (rule-based) dari data SQLite
# Catatan konsep DDP: Tidak memakai fungsi rekursif; klasifikasi dan analisis
#            menggunakan perulangan for/while, percabangan if/elif, dan regex.
# ==============================================================================

# Struktur hasil ekstraksi kalimat fitur "Isi Cepat"
@dataclass
class ParsedQuickExpense:
    title: str
    amount: int
    category: ExpenseCategory
    payment_method: PaymentMethod
    expense_date: date
    note: str


# Struktur hasil analisis kesehatan keuangan bulanan untuk kartu Wawasan Pintar
@dataclass
class SmartFinancialInsight:
    headline: str
    status_level: str  # AMAN | PERHATIAN | BOROS
    summary: str
    top_category_highlight: str
    action_tips: List[str]
    health_score: int  # 0..100


# Kamus kata kunci untuk menebak kategori pengeluaran secara otomatis (offline)
_CATEGORY_KEYWORDS: Dict[ExpenseCategory, List[str]] = {
    ExpenseCategory.FOOD: [
        "makan", "minum", "kopi", "coffee", "cafe", "kafe", "sarapan", "siang", "malam",
        "geprek", "bakso", "mie", "soto", "nasi", "ayam", "warteg", "gofood", "grabfood",
        "shopeefood", "boba", "teh", "roti", "snack", "jajanan", "restoran", "resto",
        "supermarket", "indomaret", "alfamart", "sayur", "buah", "beras", "lunch", "dinner",
        "breakfast", "food", "pizza", "burger", "sate", "padang", "es krim",
    ],
    ExpenseCategory.BILLS: [
        "listrik", "pln", "token", "air", "pdam", "wifi", "wi-fi", "internet", "indihome",
        "kos", "kost", "sewa", "kontrakan", "pulsa", "kuota", "paket data", "tagihan",
        "cicilan", "pajak", "iuran", "bpjs", "asuransi", "gas", "elpiji", "bill", "rent",
    ],
    ExpenseCategory.TRANSPORT: [
        "bensin", "pertalite", "pertamax", "bbm", "parkir", "tol", "ojol", "gojek", "grab",
        "maxim", "uber", "taxi", "taksi", "bus", "transjakarta", "kereta", "krl", "mrt",
        "lrt", "pesawat", "tiket", "servis", "oli", "bengkel", "motor", "mobil", "transport",
    ],
    ExpenseCategory.HEALTH: [
        "obat", "apotek", "dokter", "klinik", "rumah sakit", "rs", "vitamin", "suplemen",
        "gym", "olahraga", "fitness", "gigi", "lab", "kesehatan", "masker", "health", "medical",
    ],
    ExpenseCategory.SHOPPING: [
        "beli", "belanja", "baju", "celana", "sepatu", "tas", "jaket", "tokopedia", "shopee",
        "lazada", "blibli", "skincare", "sabun", "shampoo", "parfum", "gadget", "kabel",
        "headset", "mouse", "keyboard", "buku", "alat tulis", "shopping", "mall", "uniqlo",
    ],
    ExpenseCategory.ENTERTAINMENT: [
        "nonton", "bioskop", "xxi", "cgv", "netflix", "spotify", "youtube", "disney", "game",
        "steam", "topup", "top up", "karaoke", "konser", "liburan", "wisata", "hotel",
        "villa", "hangout", "nongkrong", "hiburan", "billiard", "bowling",
    ],
}

# Kamus kata kunci untuk menebak metode pembayaran secara otomatis (offline)
_PAYMENT_KEYWORDS: Dict[PaymentMethod, List[str]] = {
    PaymentMethod.QRIS: ["qris", "gopay", "ovo", "dana", "shopeepay", "linkaja", "ewallet", "e-wallet", "scan"],
    PaymentMethod.CASH: ["tunai", "cash", "kontan", "uang pas", "dompet"],
    PaymentMethod.TRANSFER: ["transfer", "tf", "bca", "bri", "bni", "mandiri", "bsi", "jago", "seabank", "va", "virtual account", "mbanking"],
    PaymentMethod.CARD: ["kartu", "card", "debit", "kredit", "credit", "visa", "mastercard", "gesek", "edc"],
}


def parse_quick_expense_text(raw_text: str, today: Optional[date] = None) -> ParsedQuickExpense:
    """Parse natural Indonesian/English expense shorthand into structured fields.

    Examples:
      - "Makan siang ayam geprek 28rb qris #kerja"
      - "Bayar kos bulanan 1.5jt transfer kemarin #rutin"
      - "Beli kopi susu 35000 tunai"
    """
    ref = today or date.today()
    text = raw_text.strip()
    lower = text.lower()

    # 1) Ekstrak seluruh #tag acara menggunakan helper regex dari models.py
    tags = extract_tags(text)

    # 2) Deteksi petunjuk tanggal (format ISO YYYY-MM-DD, 'kemarin lusa', atau 'kemarin')
    detected_date = ref
    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", lower)
    if iso_match:
        try:
            detected_date = date.fromisoformat(iso_match.group(1))
        except ValueError:
            pass
    elif "kemarin lusa" in lower or "2 hari lalu" in lower:
        detected_date = ref - timedelta(days=2)
    elif "kemarin" in lower or "yesterday" in lower:
        detected_date = ref - timedelta(days=1)

    # 3) Deteksi nominal dengan prioritas pola regex dari yang paling spesifik (juta -> ribu -> ribuan titik -> angka)
    amount = 0
    amount_span = None
    amount_patterns = [
        (r"(?:rp\.?\s*)?(\d+(?:[.,]\d+)?)\s*(jt|juta|m)\b", 1_000_000),
        (r"(?:rp\.?\s*)?(\d+(?:[.,]\d+)?)\s*(rb|ribu|k)\b", 1_000),
        (r"(?:rp\.?\s*)?(\d{1,3}(?:\.\d{3})+)\b", 1),
        (r"(?:rp\.?\s*)?(\d{4,10})\b", 1),
        (r"(?:rp\.?\s*)(\d{1,4})\b", 1),
    ]
    for pat, mult in amount_patterns:
        m = re.search(pat, lower)
        if m:
            num_str = m.group(1)
            if mult == 1:
                cleaned = num_str.replace(".", "").replace(",", "")
                amount = int(cleaned) if cleaned.isdigit() else 0
            else:
                norm = num_str.replace(",", ".")
                try:
                    amount = int(round(float(norm) * mult))
                except ValueError:
                    amount = 0
            if amount > 0:
                amount_span = m.span()
                break

    # 4) Deteksi metode pembayaran berdasarkan kecocokan batas kata (\b...\b)
    detected_pm = PaymentMethod.QRIS
    matched_pm_token = None
    for pm, kws in _PAYMENT_KEYWORDS.items():
        for kw in kws:
            if re.search(rf"\b{re.escape(kw)}\b", lower):
                detected_pm = pm
                matched_pm_token = kw
                break
        if matched_pm_token:
            break

    # 5) Deteksi kategori dengan sistem skor (jumlah kata kunci yang cocok)
    # Catatan: memakai 'kw in lower' (substring), sehingga kata pendek seperti 'rs'/'air'/'gas' bisa false-positive
    best_cat = ExpenseCategory.OTHER
    best_score = 0
    for cat, kws in _CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in kws if kw in lower)
        if score > best_score:
            best_score = score
            best_cat = cat

    # 6) Susun judul bersih dengan membuang nominal, #tag, kata tanggal, kata sambung, & token metode bayar
    cleaned_title = text
    if amount_span:
        cleaned_title = cleaned_title[: amount_span[0]] + " " + cleaned_title[amount_span[1] :]
    for tag in tags:
        cleaned_title = re.sub(re.escape(tag), " ", cleaned_title, flags=re.IGNORECASE)
    for stop_word in ("kemarin lusa", "kemarin", "hari ini", "tadi", "via", "pakai", "pake", "bayar pakai", "dengan"):
        cleaned_title = re.sub(rf"\b{re.escape(stop_word)}\b", " ", cleaned_title, flags=re.IGNORECASE)
    if iso_match:
        cleaned_title = cleaned_title.replace(iso_match.group(1), " ")
    if matched_pm_token:
        cleaned_title = re.sub(rf"\b{re.escape(matched_pm_token)}\b", " ", cleaned_title, flags=re.IGNORECASE)

    cleaned_title = re.sub(r"\s+", " ", cleaned_title).strip(" -,:;")
    if not cleaned_title:
        cleaned_title = best_cat.label_id
    else:
        cleaned_title = cleaned_title[0].upper() + cleaned_title[1:]

    note = " ".join(tags) if tags else f"Diisi cepat dari: {text[:90]}"
    return ParsedQuickExpense(
        title=cleaned_title[:80],
        amount=amount,
        category=best_cat,
        payment_method=detected_pm,
        expense_date=detected_date,
        note=note[:200],
    )


def generate_financial_insight(
    insight: DailyBudgetInsight,
    month_expenses: List[dict],
    budget: Optional[dict],
    subscriptions: List[dict],
    savings_goals: List[dict],
    currency_code: str = "IDR",
    privacy_mode: bool = False,
) -> SmartFinancialInsight:
    """Produce structured, concrete financial health analysis purely offline from SQLite data."""
    def fmt(val: int | float) -> str:
        return format_money(val, currency_code, privacy_mode)

    if not month_expenses and not budget:
        return SmartFinancialInsight(
            headline="Mulai catat transaksi & susun anggaran bulanan Anda.",
            status_level="AMAN",
            summary="Belum ada pengeluaran atau anggaran pada periode ini. Gunakan menu Anggaran Otomatis untuk membuat plafon 50/30/20 dalam 1 klik, atau muat Data Demo untuk mencoba fitur lengkap.",
            top_category_highlight="Belum ada pengeluaran tercatat di periode ini.",
            action_tips=[
                "Tentukan pendapatan bulanan di menu Anggaran Otomatis agar Batas Aman Harian aktif.",
                "Catat pengeluaran kecil harian dengan fitur Isi Cepat agar pola belanja terlihat akurat.",
                "Buat minimal 1 Celengan Impian (mis. Dana Darurat) untuk membangun kebiasaan menabung.",
            ],
            health_score=85,
        )

    # Agregasi total pengeluaran per kategori dan urutkan dari nominal terbesar
    cat_totals: Dict[ExpenseCategory, int] = {}
    for e in month_expenses:
        c = ExpenseCategory.from_key(e.get("category", "OTHER"))
        cat_totals[c] = cat_totals.get(c, 0) + int(e.get("amount", 0))

    sorted_cats = sorted(cat_totals.items(), key=lambda x: -x[1])
    total_spent = insight.total_spent

    if sorted_cats:
        top_cat, top_val = sorted_cats[0]
        top_pct = int(round((top_val / max(1, total_spent)) * 100))
        top_highlight = f"{top_cat.display()} mendominasi {top_pct}% total pengeluaran ({fmt(top_val)})."
    else:
        top_cat, top_val, top_pct = None, 0, 0
        top_highlight = "Belum ada transaksi pengeluaran di periode ini."

    # Deteksi kategori mana saja yang sudah melampaui plafon anggaran
    cat_limits = (budget or {}).get("category_budgets") or {}
    over_cats = []
    for cat, spent in sorted_cats:
        lim = int(cat_limits.get(cat.name, 0))
        if lim > 0 and spent > lim:
            over_cats.append((cat, spent - lim))

    # Penentuan status (AMAN/PERHATIAN/BOROS) dan skor kesehatan finansial (skala 0-100)
    ratio = insight.usage_ratio
    score = 92
    if insight.pace_status == BudgetPaceStatus.OVER:
        status_level = "BOROS"
        score = max(25, int(60 - min(35, (ratio - 1.0) * 80)))
        headline = f"Pengeluaran melampaui anggaran sebesar {fmt(abs(insight.remaining_budget))}."
    elif insight.pace_status == BudgetPaceStatus.CAUTION:
        status_level = "PERHATIAN"
        score = max(55, int(82 - min(25, max(0.0, ratio - 0.70) * 70)))
        headline = f"Laju belanja perlu dijaga — tersisa {fmt(insight.remaining_budget)} untuk {insight.days_remaining} hari."
    else:
        status_level = "AMAN"
        score = min(98, int(96 - min(18, ratio * 20)))
        headline = f"Keuangan terkendali! Batas aman hari ini {fmt(insight.daily_safe_limit)}."

    if over_cats:
        score = max(20, score - len(over_cats) * 5)

    # Summary sentence
    pct_used = int(round(ratio * 100)) if insight.total_budget > 0 else 0
    if insight.total_budget > 0:
        summary = (
            f"Dari total anggaran {fmt(insight.total_budget)}, Anda telah menggunakan {fmt(total_spent)} "
            f"({pct_used}%) dengan sisa waktu {insight.days_remaining} hari di periode ini. "
        )
    else:
        summary = f"Total pengeluaran tercatat {fmt(total_spent)} dari {len(month_expenses)} transaksi (anggaran belum disetel). "

    if over_cats:
        names = ", ".join(c.label_id for c, _ in over_cats[:2])
        summary += f"Kategori {names} sudah melewati plafon bulanan."
    else:
        summary += f"Rata-rata batas aman harian Anda saat ini adalah {fmt(insight.daily_safe_limit)}."

    # Susun maksimal 3 saran tindakan konkret berbasis kondisi pengguna (perulangan while menjamin minimal 3 tips)
    tips: List[str] = []
    if over_cats:
        c0, over_amt = over_cats[0]
        tips.append(
            f"Rem pengeluaran di kategori {c0.label_id} (melebihi plafon {fmt(over_amt)}) dan alihkan sementara dari pos Gaya Hidup."
        )
    elif top_cat is not None and top_pct >= 40:
        saving_15 = int(round(top_val * 0.15))
        tips.append(
            f"Pos {top_cat.label_id} menyerap {top_pct}% belanja. Menghemat 15% saja di pos ini memberi ruang ekstra {fmt(saving_15)}."
        )

    active_subs = [s for s in subscriptions if s.get("active")]
    if active_subs:
        sub_monthly = sum(subscription_monthly_equivalent(int(s["amount"]), s["billing_cycle"]) for s in active_subs)
        tips.append(
            f"Audit {len(active_subs)} langganan aktif senilai {fmt(sub_monthly)}/bulan — nonaktifkan layanan yang jarang dipakai."
        )

    if insight.daily_safe_limit > 0 and insight.days_remaining > 0:
        tips.append(
            f"Patuhi batas belanja harian maksimal {fmt(insight.daily_safe_limit)} selama {insight.days_remaining} hari ke depan agar akhir bulan tetap surplus."
        )

    incomplete_goals = [g for g in savings_goals if int(g["saved_amount"]) < int(g["target_amount"])]
    if incomplete_goals and len(tips) < 3:
        g0 = incomplete_goals[0]
        rem = int(g0["target_amount"]) - int(g0["saved_amount"])
        tips.append(
            f"Sisihkan sebagian sisa anggaran ke celengan '{g0['title']}' (tinggal {fmt(rem)} lagi menuju target)."
        )

    while len(tips) < 3:
        tips.append("Gunakan fitur Tag Acara (#liburan, #kerja, #proyek) agar pengeluaran insidental mudah dievaluasi.")

    return SmartFinancialInsight(
        headline=headline,
        status_level=status_level,
        summary=summary,
        top_category_highlight=top_highlight,
        action_tips=tips[:3],
        health_score=score,
    )


def answer_finance_question(
    question: str,
    insight: DailyBudgetInsight,
    month_expenses: List[dict],
    budget: Optional[dict],
    wallets: Dict[str, int],
    custom_wallets: List[dict],
    savings_goals: List[dict],
    subscriptions: List[dict],
    debts: List[dict],
    net_worth_summary: Dict[str, int],
    currency_code: str = "IDR",
    privacy_mode: bool = False,
) -> str:
    """Offline rule-based Q&A assistant answering questions accurately from live SQLite context."""
    q = question.strip().lower()

    def fmt(val: int | float) -> str:
        return format_money(val, currency_code, privacy_mode)

    cat_totals: Dict[ExpenseCategory, int] = {}
    for e in month_expenses:
        c = ExpenseCategory.from_key(e.get("category", "OTHER"))
        cat_totals[c] = cat_totals.get(c, 0) + int(e.get("amount", 0))
    sorted_cats = sorted(cat_totals.items(), key=lambda x: -x[1])

    # Pencocokan intent pertanyaan berbasis kata kunci (rule-based NLP sederhana tanpa AI eksternal)
    # 1) Batas harian / safe limit
    if any(k in q for k in ("batas", "harian", "hari ini", "safe limit", "boleh belanja")):
        return (
            f"📅 **Batas Aman Pengeluaran Harian Anda:** **{fmt(insight.daily_safe_limit)}/hari**\n\n"
            f"- Pengeluaran hari ini: **{fmt(insight.today_spent)}**\n"
            f"- Sisa jatah hari ini: **{fmt(insight.today_remaining)}**\n"
            f"- Sisa hari di periode ini: **{insight.days_remaining} hari** dari {insight.days_in_month} hari\n"
            f"- Sisa anggaran periode: **{fmt(insight.remaining_budget)}**"
        )

    # 2) Kategori terbesar / boros / top spending
    if any(k in q for k in ("terbesar", "terbanyak", "boros", "kategori", "paling banyak", "top")):
        if not sorted_cats:
            return "Belum ada pengeluaran tercatat pada periode ini, jadi belum ada kategori dominan."
        lines = ["📊 **Peringkat Pengeluaran per Kategori Periode Ini:**"]
        for idx, (cat, val) in enumerate(sorted_cats[:5], start=1):
            pct = int(round((val / max(1, insight.total_spent)) * 100))
            lim = int(((budget or {}).get("category_budgets") or {}).get(cat.name, 0))
            lim_note = f" (Plafon: {fmt(lim)})" if lim > 0 else ""
            lines.append(f"{idx}. {cat.display()}: **{fmt(val)}** ({pct}%){lim_note}")
        return "\n".join(lines)

    # 3) Langganan / subscription
    if any(k in q for k in ("langganan", "subscription", "netflix", "spotify", "berulang")):
        active = [s for s in subscriptions if s.get("active")]
        if not active:
            return "Anda belum memiliki langganan aktif yang tercatat di Pelacak Langganan."
        monthly = sum(subscription_monthly_equivalent(int(s["amount"]), s["billing_cycle"]) for s in active)
        yearly = monthly * 12
        items = "\n".join(f"- **{s['name']}**: {fmt(int(s['amount']))} ({s['billing_cycle']})" for s in active[:6])
        return (
            f"🔁 **Ringkasan Langganan Aktif ({len(active)} layanan):**\n\n"
            f"{items}\n\n"
            f"Total ekuivalen: **{fmt(monthly)}/bulan** atau sekitar **{fmt(yearly)}/tahun**."
        )

    # 4) Utang & Piutang
    if any(k in q for k in ("utang", "hutang", "piutang", "pinjam", "split bill", "debt")):
        unpaid_owed = [d for d in debts if not d["settled"] and d["debt_type"] == DebtType.OWED_TO_ME.name]
        unpaid_owe = [d for d in debts if not d["settled"] and d["debt_type"] == DebtType.I_OWE.name]
        sum_owed = sum(int(d["amount"]) for d in unpaid_owed)
        sum_owe = sum(int(d["amount"]) for d in unpaid_owe)
        return (
            f"🤝 **Ringkasan Utang & Piutang Belum Lunas:**\n\n"
            f"- **Piutang (dipinjam orang):** {fmt(sum_owed)} ({len(unpaid_owed)} catatan)\n"
            f"- **Utang (kewajiban Anda):** {fmt(sum_owe)} ({len(unpaid_owe)} catatan)\n"
            f"- **Selisih bersih:** {fmt(sum_owed - sum_owe)}"
        )

    # 5) Dompet / saldo / kekayaan bersih / net worth
    if any(k in q for k in ("dompet", "saldo", "wallet", "kekayaan", "net worth", "aset")):
        wallet_lines = [f"- {PaymentMethod.from_key(k).display()}: **{fmt(v)}**" for k, v in wallets.items()]
        for cw in custom_wallets:
            wallet_lines.append(f"- {cw.get('icon', '🏦')} {cw['name']}: **{fmt(int(cw['balance']))}**")
        return (
            f"💎 **Ringkasan Dompet & Kekayaan Bersih:**\n\n"
            + "\n".join(wallet_lines)
            + f"\n\n- Total Saldo Dompet: **{fmt(net_worth_summary['wallet_total'])}**"
            + f"\n- Total Celengan Impian: **{fmt(net_worth_summary['savings_total'])}**"
            + f"\n- Total Aset: **{fmt(net_worth_summary['total_assets'])}**"
            + f"\n- Total Liabilitas (Utang): **{fmt(net_worth_summary['total_liabilities'])}**"
            + f"\n- **Kekayaan Bersih (Net Worth): {fmt(net_worth_summary['net_worth'])}**"
        )

    # 6) Tabungan / celengan impian
    if any(k in q for k in ("tabung", "celengan", "target", "saving", "impian")):
        if not savings_goals:
            return "Belum ada Celengan Impian yang dibuat. Anda dapat menambah target di menu **Dompet & Tabungan**."
        lines = ["🎯 **Progres Celengan Impian Anda:**"]
        for g in savings_goals:
            pct = int(round((int(g["saved_amount"]) / max(1, int(g["target_amount"]))) * 100))
            rem = max(0, int(g["target_amount"]) - int(g["saved_amount"]))
            lines.append(f"- **{g['title']}**: {fmt(int(g['saved_amount']))} / {fmt(int(g['target_amount']))} (**{pct}%**, kurang {fmt(rem)})")
        return "\n".join(lines)

    # 7) Tips hemat / saran / rekomendasi
    if any(k in q for k in ("hemat", "saran", "tips", "rekomendasi", "solusi", "evaluasi")):
        report = generate_financial_insight(
            insight, month_expenses, budget, subscriptions, savings_goals, currency_code, privacy_mode
        )
        tips_md = "\n".join(f"{i}. {t}" for i, t in enumerate(report.action_tips, 1))
        return (
            f"💡 **Evaluasi & Rekomendasi Penghematan (Skor Kesehatan: {report.health_score}/100 — {report.status_level}):**\n\n"
            f"{report.summary}\n\n"
            f"**3 Langkah Praktis:**\n{tips_md}"
        )

    # Default comprehensive executive overview
    report = generate_financial_insight(
        insight, month_expenses, budget, subscriptions, savings_goals, currency_code, privacy_mode
    )
    return (
        f"✨ **Ringkasan Cepat SakuPintar ({report.status_level} · Skor {report.health_score}/100):**\n\n"
        f"- **Total Anggaran:** {fmt(insight.total_budget)} | **Terpakai:** {fmt(insight.total_spent)} | **Sisa:** {fmt(insight.remaining_budget)}\n"
        f"- **Batas Aman Harian:** {fmt(insight.daily_safe_limit)} ({insight.days_remaining} hari tersisa)\n"
        f"- **Kategori Terbesar:** {report.top_category_highlight}\n"
        f"- **Kekayaan Bersih:** {fmt(net_worth_summary['net_worth'])}\n\n"
        f"_Anda bisa menanyakan topik spesifik seperti: \"batas harian saya\", \"kategori paling boros\", \"cek langganan\", \"saldo dompet\", \"progres tabungan\", \"utang piutang\", atau \"tips hemat\"._"
    )
