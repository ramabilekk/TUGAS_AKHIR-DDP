"""Monthly report exporters (CSV, styled Excel, pure-Python PDF), CSV importer, and image helper."""

from __future__ import annotations

import base64
import csv
import io
from datetime import date
from typing import Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image

from src.budget_engine import DailyBudgetInsight
from src.models import ExpenseCategory, PaymentMethod, format_money


# ==============================================================================
# MODUL: src/exporters.py
# Deskripsi: Menangani pengolahan file & laporan keluar/masuk:
#            - Kompresi foto struk ke JPEG lalu encode/decode Base64
#            - Ekspor & Impor transaksi CSV (UTF-8 BOM agar rapi di Excel Windows)
#            - Ekspor laporan bulanan Excel (.xlsx) 3 sheet ber-styling (openpyxl)
#            - Generator dokumen PDF 1.4 multi-halaman pure Python (tanpa reportlab)
# Catatan konsep DDP: Tidak ada fungsi rekursif; pembuatan tabel, pagination
#            PDF, dan pemrosesan baris CSV memakai perulangan for.
# ==============================================================================

# ---------------------------------------------------------------------------
# Receipt Photo Compression & Base64 Encoding (Foto Struk)
# ---------------------------------------------------------------------------

def encode_receipt_image(file_bytes: bytes, max_dim: int = 900) -> str:
    """Resize uploaded receipt photo and encode to compact JPEG base64."""
    img = Image.open(io.BytesIO(file_bytes))
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.thumbnail((max_dim, max_dim))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=78, optimize=True)
    return base64.b64encode(out.getvalue()).decode("ascii")


# Mendekode string Base64 kembali menjadi bytes gambar untuk ditampilkan di UI
def decode_receipt_image(b64_str: str) -> Optional[bytes]:
    if not b64_str:
        return None
    try:
        return base64.b64decode(b64_str)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# CSV Exporter & Importer
# ---------------------------------------------------------------------------

# Mengekspor daftar transaksi ke CSV (memakai BOM '\ufeff' agar terbaca benar di Excel)
def export_expenses_csv(expenses: List[dict], currency_code: str = "IDR") -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Tanggal", "Judul", "Kategori", "Metode Pembayaran", f"Nominal ({currency_code})", "Catatan", "Lampiran Struk"])
    for e in expenses:
        cat = ExpenseCategory.from_key(e.get("category", "OTHER"))
        pm = PaymentMethod.from_key(e.get("payment_method", "QRIS"))
        writer.writerow([
            e.get("expense_date", ""),
            e.get("title", ""),
            cat.label_id,
            pm.label_id,
            int(e.get("amount", 0)),
            e.get("note", ""),
            "Ya" if e.get("receipt_b64") else "Tidak",
        ])
    # UTF-8 with BOM so Microsoft Excel on Windows opens Indonesian characters cleanly
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def parse_csv_expenses(csv_bytes: bytes) -> Tuple[List[dict], List[str]]:
    """Parse uploaded CSV file into expense dicts ready for insertion."""
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    parsed: List[dict] = []
    errors: List[str] = []

    # Bangun kamus lookup agar nama kategori/metode fleksibel (kode enum, label ID, atau EN)
    cat_lookup = {}
    for c in ExpenseCategory:
        cat_lookup[c.name.lower()] = c.name
        cat_lookup[c.label_id.lower()] = c.name
        cat_lookup[c.label_en.lower()] = c.name
        cat_lookup[c.short_label.lower()] = c.name

    pm_lookup = {}
    for p in PaymentMethod:
        pm_lookup[p.name.lower()] = p.name
        pm_lookup[p.label_id.lower()] = p.name
        pm_lookup[p.label_en.lower()] = p.name

    for row_idx, row in enumerate(reader, start=2):
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        title = norm.get("judul") or norm.get("title") or norm.get("keterangan") or norm.get("deskripsi") or ""
        raw_amt = (
            norm.get("nominal")
            or norm.get("amount")
            or norm.get("jumlah")
            or next((v for k, v in norm.items() if "nominal" in k or "amount" in k), "")
        )
        raw_date = norm.get("tanggal") or norm.get("date") or date.today().isoformat()
        raw_cat = (norm.get("kategori") or norm.get("category") or "OTHER").lower()
        raw_pm = (norm.get("metode pembayaran") or norm.get("metode") or norm.get("payment_method") or "QRIS").lower()
        note = norm.get("catatan") or norm.get("note") or ""

        # Ambil hanya digit angka dari kolom nominal (catatan: titik desimal ikut terhapus)
        clean_amt_str = "".join(ch for ch in raw_amt if ch.isdigit())
        if not title or not clean_amt_str:
            errors.append(f"Baris {row_idx}: judul atau nominal tidak valid.")
            continue
        amt = int(clean_amt_str)
        if amt <= 0:
            errors.append(f"Baris {row_idx}: nominal harus lebih dari 0.")
            continue

        try:
            parsed_date = date.fromisoformat(raw_date[:10]).isoformat()
        except ValueError:
            parsed_date = date.today().isoformat()

        parsed.append({
            "title": title[:80],
            "amount": amt,
            "category": cat_lookup.get(raw_cat, "OTHER"),
            "payment_method": pm_lookup.get(raw_pm, "QRIS"),
            "expense_date": parsed_date,
            "note": note[:200],
        })

    return parsed, errors


# ---------------------------------------------------------------------------
# Styled Excel (.xlsx) Exporter via openpyxl
# ---------------------------------------------------------------------------

# Membuat workbook Excel (.xlsx) 3 sheet: Ringkasan Eksekutif, Alokasi Kategori, Daftar Transaksi
def export_monthly_excel(
    month_key: str,
    user_name: str,
    insight: DailyBudgetInsight,
    budget: Optional[dict],
    expenses: List[dict],
    currency_code: str = "IDR",
) -> bytes:
    wb = Workbook()

    header_fill = PatternFill("solid", fgColor="0A876A")
    sub_fill = PatternFill("solid", fgColor="DDF5EE")
    zebra_fill = PatternFill("solid", fgColor="F4F9FA")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=15, bold=True, color="0C2324")
    bold_font = Font(name="Calibri", size=11, bold=True, color="0D1D22")
    thin_border = Border(
        left=Side(style="thin", color="CDE0E6"),
        right=Side(style="thin", color="CDE0E6"),
        top=Side(style="thin", color="CDE0E6"),
        bottom=Side(style="thin", color="CDE0E6"),
    )

    # Sheet 1: Ringkasan Eksekutif
    ws_sum = wb.active
    ws_sum.title = "Ringkasan Eksekutif"
    ws_sum["A1"] = f"Laporan Keuangan Bulanan SakuPintar — {month_key}"
    ws_sum["A1"].font = title_font
    ws_sum["A2"] = f"Pemilik Akun: {user_name} | Mata Uang: {currency_code}"

    summary_rows = [
        ("Metrik", "Nilai"),
        ("Pendapatan Bulanan", int((budget or {}).get("monthly_income", 0))),
        ("Target Tabungan", int((budget or {}).get("savings_target", 0))),
        ("Total Anggaran Belanja", insight.total_budget),
        ("Rollover Bulan Lalu", insight.rollover_amount),
        ("Total Pengeluaran", insight.total_spent),
        ("Sisa Anggaran", insight.remaining_budget),
        ("Batas Aman Harian", insight.daily_safe_limit),
        ("Status Kesehatan", insight.pace_status.value),
        ("Jumlah Transaksi", len(expenses)),
    ]
    for r_idx, (k, v) in enumerate(summary_rows, start=4):
        c1 = ws_sum.cell(row=r_idx, column=1, value=k)
        c2 = ws_sum.cell(row=r_idx, column=2, value=v)
        c1.border = thin_border
        c2.border = thin_border
        if r_idx == 4:
            c1.fill = header_fill
            c2.fill = header_fill
            c1.font = header_font
            c2.font = header_font
        else:
            c1.font = bold_font
            if isinstance(v, int) and k != "Jumlah Transaksi":
                c2.number_format = "#,##0"
                c2.alignment = Alignment(horizontal="right")

    ws_sum.column_dimensions["A"].width = 30
    ws_sum.column_dimensions["B"].width = 24

    # Sheet 2: Alokasi Kategori
    ws_cat = wb.create_sheet("Alokasi Kategori")
    cat_headers = ["Kategori", "Grup", "Plafon Anggaran", "Realisasi", "Sisa", "Pemakaian (%)"]
    for col_i, h in enumerate(cat_headers, start=1):
        cell = ws_cat.cell(row=1, column=col_i, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = thin_border

    cat_spent: Dict[str, int] = {}
    for e in expenses:
        k = ExpenseCategory.from_key(e.get("category", "OTHER")).name
        cat_spent[k] = cat_spent.get(k, 0) + int(e.get("amount", 0))

    cat_limits = (budget or {}).get("category_budgets") or {}
    for idx, cat in enumerate(ExpenseCategory, start=2):
        lim = int(cat_limits.get(cat.name, 0))
        sp = cat_spent.get(cat.name, 0)
        rem = lim - sp
        pct = round((sp / lim) * 100, 1) if lim > 0 else 0.0
        vals = [cat.label_id, cat.group.label_id, lim, sp, rem, pct]
        for col_i, val in enumerate(vals, start=1):
            c = ws_cat.cell(row=idx, column=col_i, value=val)
            c.border = thin_border
            if idx % 2 == 1:
                c.fill = zebra_fill
            if col_i in (3, 4, 5):
                c.number_format = "#,##0"
            elif col_i == 6:
                c.number_format = "0.0"

    for col_i in range(1, 7):
        ws_cat.column_dimensions[get_column_letter(col_i)].width = 20

    # Sheet 3: Daftar Transaksi
    ws_tx = wb.create_sheet("Daftar Transaksi")
    tx_headers = ["Tanggal", "Judul", "Kategori", "Metode", "Nominal", "Catatan", "Struk"]
    for col_i, h in enumerate(tx_headers, start=1):
        c = ws_tx.cell(row=1, column=col_i, value=h)
        c.fill = header_fill
        c.font = header_font
        c.border = thin_border

    for r_idx, e in enumerate(expenses, start=2):
        cat = ExpenseCategory.from_key(e.get("category", "OTHER"))
        pm = PaymentMethod.from_key(e.get("payment_method", "QRIS"))
        vals = [
            e.get("expense_date", ""),
            e.get("title", ""),
            cat.label_id,
            pm.label_id,
            int(e.get("amount", 0)),
            e.get("note", ""),
            "Ada" if e.get("receipt_b64") else "-",
        ]
        for col_i, val in enumerate(vals, start=1):
            c = ws_tx.cell(row=r_idx, column=col_i, value=val)
            c.border = thin_border
            if r_idx % 2 == 1:
                c.fill = sub_fill if col_i == 5 else zebra_fill
            if col_i == 5:
                c.number_format = "#,##0"

    widths = [14, 30, 20, 14, 16, 32, 10]
    for col_i, w in enumerate(widths, start=1):
        ws_tx.column_dimensions[get_column_letter(col_i)].width = w

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ---------------------------------------------------------------------------
# Pure-Python PDF 1.4 Report Writer (Zero External Dependencies)
# ---------------------------------------------------------------------------

# Mengamankan teks untuk operator string PDF Type1 Helvetica (escape \, (, dan ))
# Catatan: karakter non-Latin-1 (seperti emoji atau em-dash '—') diganti menjadi '?'
def _pdf_escape(text: str) -> str:
    # Keep printable Latin-1 / ASCII characters clean for standard Type1 Helvetica
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def export_monthly_pdf(
    month_key: str,
    user_name: str,
    insight: DailyBudgetInsight,
    budget: Optional[dict],
    expenses: List[dict],
    currency_code: str = "IDR",
) -> bytes:
    """Generate a crisp, multi-page A4 PDF report using pure Python (PDF 1.4)."""
    page_w, page_h = 595, 842
    pages_cmds: List[List[str]] = []

    # Fungsi bersarang (closure) pembantu untuk membuat halaman baru & menggambar teks/persegi PDF
    def new_page() -> Tuple[List[str], int]:
        cmds: List[str] = []
        pages_cmds.append(cmds)
        return cmds, page_h - 48

    def draw_text(cmds: List[str], x: int, y: int, txt: str, size: int = 10, bold: bool = False, rgb: Tuple[float, float, float] = (0.05, 0.11, 0.13)) -> None:
        font = "/F2" if bold else "/F1"
        r, g, b = rgb
        cmds.append(f"BT {r:.3f} {g:.3f} {b:.3f} rg {font} {size} Tf {x} {y} Td ({_pdf_escape(txt)}) Tj ET")

    def draw_rect(cmds: List[str], x: int, y: int, w: int, h: int, rgb: Tuple[float, float, float]) -> None:
        r, g, b = rgb
        cmds.append(f"{r:.3f} {g:.3f} {b:.3f} rg {x} {y} {w} {h} re f")

    cmds, y = new_page()

    # Header Banner (SakuPintar Emerald)
    draw_rect(cmds, 36, page_h - 92, page_w - 72, 58, (0.039, 0.529, 0.416))
    draw_text(cmds, 50, page_h - 60, f"SakuPintar — Rekap Laporan Bulanan ({month_key})", size=14, bold=True, rgb=(1, 1, 1))
    draw_text(cmds, 50, page_h - 78, f"Pemilik: {user_name}   |   Mata Uang: {currency_code}   |   Dicetak: {date.today().isoformat()}", size=9, bold=False, rgb=(0.88, 0.98, 0.95))
    y = page_h - 116

    # Executive Summary Box
    draw_text(cmds, 36, y, "1. RINGKASAN EKSEKUTIF", size=11, bold=True, rgb=(0.039, 0.529, 0.416))
    y -= 16
    draw_rect(cmds, 36, y - 92, page_w - 72, 96, (0.93, 0.96, 0.97))

    def fmt(v: int) -> str:
        return format_money(v, currency_code, False)

    left_items = [
        f"Pendapatan Bulanan : {fmt(int((budget or {}).get('monthly_income', 0)))}",
        f"Target Tabungan    : {fmt(int((budget or {}).get('savings_target', 0)))}",
        f"Total Anggaran     : {fmt(insight.total_budget)}",
        f"Rollover Bulan Lalu: {fmt(insight.rollover_amount)}",
    ]
    right_items = [
        f"Total Pengeluaran  : {fmt(insight.total_spent)}",
        f"Sisa Anggaran      : {fmt(insight.remaining_budget)}",
        f"Batas Aman Harian  : {fmt(insight.daily_safe_limit)}",
        f"Status Anggaran    : {insight.pace_status.value} ({len(expenses)} transaksi)",
    ]
    for i in range(4):
        draw_text(cmds, 48, y - 16 - i * 20, left_items[i], size=9.5)
        draw_text(cmds, 310, y - 16 - i * 20, right_items[i], size=9.5, bold=(i in (0, 1)))
    y -= 114

    # Category Allocation Summary
    draw_text(cmds, 36, y, "2. REALISASI PER KATEGORI", size=11, bold=True, rgb=(0.039, 0.529, 0.416))
    y -= 18
    draw_rect(cmds, 36, y - 4, page_w - 72, 18, (0.047, 0.137, 0.141))
    draw_text(cmds, 44, y, "Kategori", size=9, bold=True, rgb=(1, 1, 1))
    draw_text(cmds, 210, y, "Plafon", size=9, bold=True, rgb=(1, 1, 1))
    draw_text(cmds, 330, y, "Terpakai", size=9, bold=True, rgb=(1, 1, 1))
    draw_text(cmds, 455, y, "Sisa", size=9, bold=True, rgb=(1, 1, 1))
    y -= 18

    cat_spent: Dict[str, int] = {}
    for e in expenses:
        k = ExpenseCategory.from_key(e.get("category", "OTHER")).name
        cat_spent[k] = cat_spent.get(k, 0) + int(e.get("amount", 0))
    cat_limits = (budget or {}).get("category_budgets") or {}

    for idx, cat in enumerate(ExpenseCategory):
        lim = int(cat_limits.get(cat.name, 0))
        sp = cat_spent.get(cat.name, 0)
        rem = lim - sp
        if idx % 2 == 0:
            draw_rect(cmds, 36, y - 4, page_w - 72, 16, (0.96, 0.98, 0.98))
        draw_text(cmds, 44, y, cat.label_id, size=9)
        draw_text(cmds, 210, y, fmt(lim), size=9)
        draw_text(cmds, 330, y, fmt(sp), size=9)
        draw_text(cmds, 455, y, fmt(rem), size=9, rgb=(0.8, 0.15, 0.15) if rem < 0 else (0.05, 0.45, 0.35))
        y -= 16

    y -= 16
    draw_text(cmds, 36, y, "3. DAFTAR TRANSAKSI PENGELUARAN", size=11, bold=True, rgb=(0.039, 0.529, 0.416))
    y -= 18

    def draw_tx_header(c: List[str], cur_y: int) -> int:
        draw_rect(c, 36, cur_y - 4, page_w - 72, 18, (0.047, 0.137, 0.141))
        draw_text(c, 42, cur_y, "Tanggal", size=8.5, bold=True, rgb=(1, 1, 1))
        draw_text(c, 110, cur_y, "Transaksi", size=8.5, bold=True, rgb=(1, 1, 1))
        draw_text(c, 295, cur_y, "Kategori", size=8.5, bold=True, rgb=(1, 1, 1))
        draw_text(c, 395, cur_y, "Metode", size=8.5, bold=True, rgb=(1, 1, 1))
        draw_text(c, 468, cur_y, "Nominal", size=8.5, bold=True, rgb=(1, 1, 1))
        return cur_y - 18

    # Pindah halaman otomatis (pagination iteratif) jika sisa tinggi halaman < 60 pt
    y = draw_tx_header(cmds, y)
    for idx, e in enumerate(expenses):
        if y < 60:
            cmds, y = new_page()
            y = draw_tx_header(cmds, y)
        if idx % 2 == 0:
            draw_rect(cmds, 36, y - 4, page_w - 72, 15, (0.96, 0.98, 0.98))
        cat = ExpenseCategory.from_key(e.get("category", "OTHER"))
        pm = PaymentMethod.from_key(e.get("payment_method", "QRIS"))
        draw_text(cmds, 42, y, str(e.get("expense_date", ""))[:10], size=8.5)
        draw_text(cmds, 110, y, str(e.get("title", ""))[:32], size=8.5)
        draw_text(cmds, 295, y, cat.short_label, size=8.5)
        draw_text(cmds, 395, y, pm.label_id, size=8.5)
        draw_text(cmds, 468, y, fmt(int(e.get("amount", 0))), size=8.5, bold=True)
        y -= 15

    # Perakitan struktur objek internal PDF 1.4 (Catalog, Pages, Font, Content Stream, dan tabel xref byte-offset)
    objects: List[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_obj(b"")  # placeholder 1
    pages_id = add_obj(b"")    # placeholder 2
    font1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    font2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

    page_ids: List[int] = []
    for p_idx, p_cmds in enumerate(pages_cmds, start=1):
        draw_text(p_cmds, 36, 26, f"SakuPintar — Laporan Keuangan Pribadi (Halaman {p_idx}/{len(pages_cmds)})", size=8, rgb=(0.4, 0.48, 0.52))
        stream = "\n".join(p_cmds).encode("latin-1", errors="replace")
        content_id = add_obj(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
        page_body = (
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {page_w} {page_h}] "
            f"/Resources << /Font << /F1 {font1_id} 0 R /F2 {font2_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        page_ids.append(add_obj(page_body))

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, obj_body in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{idx} 0 obj\n".encode("ascii"))
        buf.write(obj_body)
        buf.write(b"\nendobj\n")

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return buf.getvalue()
