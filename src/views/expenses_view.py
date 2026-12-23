"""Daily Expenses, Interactive Calendar, Receipt Viewer, Recurring Bills & CSV Import screen."""

from __future__ import annotations

import calendar
import html
from datetime import date
from typing import Dict, List

import pandas as pd
import streamlit as st

from src import database as db
from src.exporters import decode_receipt_image, encode_receipt_image, parse_csv_expenses
from src.models import (
    PRESET_EVENT_TAGS,
    ExpenseCategory,
    PaymentMethod,
    collect_all_tags,
    extract_tags,
    format_money,
    parse_month_key,
    resolve_payday_cycle,
)
from src.smart_assistant import parse_quick_expense_text
from src.ui_theme import get_palette


# ==============================================================================
# VIEW: src/views/expenses_view.py
# Deskripsi: Halaman Pengeluaran Harian dengan 5 tab fitur:
#            1. Daftar, pencarian, filter (kategori/metode/#tag), urutkan, edit/hapus, & lihat struk
#            2. Tambah transaksi manual & fitur "Isi Cepat Pintar" (offline parser)
#            3. Kalender bulanan interaktif untuk meninjau pengeluaran per tanggal
#            4. Template Pengeluaran Rutin & sakelar Auto-Log tagihan berulang
#            5. Impor transaksi massal dari CSV & pengelolaan Sub-Kategori Kustom
# ==============================================================================

# Merender halaman Pengeluaran Harian untuk pengguna dan periode month_key aktif
def render_expenses(user: dict, month_key: str) -> None:
    uid = user["id"]
    theme = user.get("theme", "dark")
    currency = user.get("currency", "IDR")
    privacy = bool(user.get("privacy_mode", 0))
    payday = int(user.get("payday_start_day", 1))
    palette = get_palette(theme)

    def fmt(val: int | float) -> str:
        return format_money(val, currency, privacy)

    cycle = resolve_payday_cycle(month_key, payday)
    month_expenses = db.list_expenses_in_cycle(uid, month_key, payday)
    custom_cats = db.list_custom_categories(uid)

    st.markdown(f"### 🧾 Pengeluaran Harian — Periode `{cycle.label()}`")

    tab_list, tab_add, tab_cal, tab_rec, tab_tools = st.tabs([
        "📋 Daftar & Filter",
        "➕ Tambah / Isi Cepat",
        "📅 Kalender Bulanan",
        "🔁 Pengeluaran Rutin",
        "📥 Impor CSV & Kategori",
    ])

    # ------------------------------------------------------------------
    # TAB 1: LIST, SEARCH, FILTER, TAGS, RECEIPT VIEWER, EDIT/DELETE
    # ------------------------------------------------------------------
    # Kumpulkan semua #tag yang muncul di periode ini lalu terapkan filter & pengurutan
    with tab_list:
        all_tags = collect_all_tags(month_expenses)
        f1, f2, f3, f4 = st.columns([1.8, 1.1, 1.0, 1.0])
        with f1:
            search_q = st.text_input("🔍 Cari transaksi / catatan / #tag", placeholder="contoh: kopi, #kerja, kos...")
        with f2:
            cat_filter = st.selectbox(
                "Kategori",
                ["ALL"] + [c.name for c in ExpenseCategory],
                format_func=lambda k: "Semua Kategori" if k == "ALL" else ExpenseCategory.from_key(k).display(),
            )
        with f3:
            pm_filter = st.selectbox(
                "Metode Bayar",
                ["ALL"] + [p.name for p in PaymentMethod],
                format_func=lambda k: "Semua Metode" if k == "ALL" else PaymentMethod.from_key(k).display(),
            )
        with f4:
            sort_mode = st.selectbox("Urutkan", ["Terbaru", "Nominal Terbesar", "Nominal Terkecil"])

        tag_filter = "ALL"
        if all_tags:
            tag_opts = ["ALL"] + [t for t, _ in all_tags]
            tag_filter = st.selectbox(
                "🏷️ Filter Tag Acara (#Tags)",
                tag_opts,
                format_func=lambda t: "Semua Tag" if t == "ALL" else f"{t} ({dict(all_tags).get(t, 0)})",
            )

        filtered = []
        for e in month_expenses:
            if cat_filter != "ALL" and e["category"] != cat_filter:
                continue
            if pm_filter != "ALL" and e["payment_method"] != pm_filter:
                continue
            if tag_filter != "ALL" and tag_filter not in extract_tags(e.get("note", "")):
                continue
            if search_q.strip():
                q_low = search_q.strip().lower()
                hay = f"{e['title']} {e.get('note', '')} {e.get('custom_category', '')}".lower()
                if q_low not in hay:
                    continue
            filtered.append(e)

        if sort_mode == "Nominal Terbesar":
            filtered.sort(key=lambda x: -int(x["amount"]))
        elif sort_mode == "Nominal Terkecil":
            filtered.sort(key=lambda x: int(x["amount"]))

        total_filtered = sum(int(e["amount"]) for e in filtered)
        st.caption(f"Menampilkan **{len(filtered)} transaksi** · Total: **{fmt(total_filtered)}**")

        if not filtered:
            st.info("Tidak ada transaksi yang sesuai filter pada periode ini.")
        else:
            for e in filtered:
                cat = ExpenseCategory.from_key(e["category"])
                pm = PaymentMethod.from_key(e["payment_method"])
                tags = extract_tags(e.get("note", ""))
                tags_html = "".join(f'<span class="sp-tag">{html.escape(t)}</span>' for t in tags)
                custom_lbl = f" · {e['custom_category']}" if e.get("custom_category") else ""
                receipt_badge = " 📎 Struk" if e.get("receipt_b64") else ""

                with st.container():
                    st.markdown(
                        f"""
                        <div class="sp-card" style="padding:14px 18px;margin-bottom:8px;">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                                <div>
                                    <div style="font-weight:700;font-size:1rem;">
                                        {html.escape(cat.icon)} {html.escape(e['title'])}
                                        <span style="font-size:0.78rem;opacity:0.72;font-weight:500;">({html.escape(e['expense_date'])})</span>
                                    </div>
                                    <div style="font-size:0.82rem;opacity:0.78;margin-top:3px;">
                                        {html.escape(cat.label_id + custom_lbl)} · {html.escape(pm.display())}{html.escape(receipt_badge)}
                                    </div>
                                    <div style="margin-top:4px;">{tags_html} <span style="font-size:0.8rem;opacity:0.72;">{html.escape(e.get('note', ''))}</span></div>
                                </div>
                                <div style="font-family:'JetBrains Mono',monospace;font-size:1.12rem;font-weight:700;color:{palette['danger']};">
                                    -{html.escape(fmt(int(e['amount'])))}
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    with st.expander(f"⚙️ Kelola / Lihat Struk — {e['title']}", expanded=False):
                        if e.get("receipt_b64"):
                            img_bytes = decode_receipt_image(e["receipt_b64"])
                            if img_bytes:
                                st.image(img_bytes, caption=f"Foto Struk: {e['title']}", width=320)

                        with st.form(f"edit_exp_{e['id']}"):
                            ec1, ec2 = st.columns(2)
                            with ec1:
                                new_title = st.text_input("Judul", value=e["title"])
                                new_amt = st.number_input("Nominal", min_value=1, value=int(e["amount"]), step=1000)
                                new_date = st.date_input("Tanggal", value=date.fromisoformat(e["expense_date"]))
                            with ec2:
                                cat_keys = [c.name for c in ExpenseCategory]
                                new_cat = st.selectbox(
                                    "Kategori",
                                    cat_keys,
                                    index=cat_keys.index(cat.name),
                                    format_func=lambda k: ExpenseCategory.from_key(k).display(),
                                )
                                pm_keys = [p.name for p in PaymentMethod]
                                new_pm = st.selectbox(
                                    "Metode Pembayaran",
                                    pm_keys,
                                    index=pm_keys.index(pm.name),
                                    format_func=lambda k: PaymentMethod.from_key(k).display(),
                                )
                                new_note = st.text_input("Catatan / #Tag", value=e.get("note", ""))
                            new_receipt = st.file_uploader("Ganti Foto Struk (Opsional)", type=["png", "jpg", "jpeg", "webp"], key=f"rec_up_{e['id']}")

                            b1, b2 = st.columns(2)
                            with b1:
                                save_edit = st.form_submit_button("💾 Simpan Perubahan", type="primary", width="stretch")
                            with b2:
                                del_btn = st.form_submit_button("🗑️ Hapus Transaksi", width="stretch")

                            if save_edit:
                                b64_img = encode_receipt_image(new_receipt.getvalue()) if new_receipt else None
                                db.update_expense(
                                    uid,
                                    e["id"],
                                    new_title,
                                    int(new_amt),
                                    new_cat,
                                    new_pm,
                                    new_date.isoformat(),
                                    new_note,
                                    receipt_b64=b64_img,
                                )
                                st.toast("Transaksi diperbarui!", icon="✅")
                                st.rerun()
                            if del_btn:
                                db.delete_expense(uid, e["id"], refund_wallet=True)
                                st.toast("Transaksi dihapus & saldo dompet dikembalikan.", icon="🗑️")
                                st.rerun()

    # ------------------------------------------------------------------
    # TAB 2: ADD EXPENSE + OFFLINE "ISI CEPAT" PARSER
    # ------------------------------------------------------------------
    # Fitur Isi Cepat: parsing kalimat bebas ke dict prefill, lalu bisa langsung simpan atau sunting di form
    with tab_add:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("⚡ Isi Cepat Pintar (Offline)")
        st.caption("Ketik kalimat alami seperti: `Makan siang geprek 28rb qris #kerja` atau `Bayar kos 1.5jt transfer kemarin #rutin`.")
        qc1, qc2 = st.columns([3.2, 1])
        with qc1:
            quick_text = st.text_input(
                "Kalimat Transaksi",
                placeholder="Contoh: Beli kopi susu 32rb qris #kerja",
                label_visibility="collapsed",
            )
        with qc2:
            parse_clicked = st.button("✨ Analisis Teks", type="primary", width="stretch")

        if parse_clicked and quick_text.strip():
            parsed = parse_quick_expense_text(quick_text)
            st.session_state["parsed_quick"] = {
                "title": parsed.title,
                "amount": parsed.amount,
                "category": parsed.category.name,
                "payment_method": parsed.payment_method.name,
                "expense_date": parsed.expense_date.isoformat(),
                "note": parsed.note,
            }
            st.success(
                f"Terdeteksi: **{parsed.title}** · **{fmt(parsed.amount)}** · "
                f"{parsed.category.display()} · {parsed.payment_method.display()} · `{parsed.expense_date.isoformat()}`"
            )

        if st.session_state.get("parsed_quick"):
            pq = st.session_state["parsed_quick"]
            pc1, pc2 = st.columns(2)
            with pc1:
                if pq["amount"] > 0 and st.button("✅ Langsung Simpan Hasil Isi Cepat", type="primary", width="stretch"):
                    db.add_expense(
                        uid,
                        pq["title"],
                        int(pq["amount"]),
                        pq["category"],
                        pq["payment_method"],
                        pq["expense_date"],
                        pq["note"],
                        deduct_wallet=True,
                    )
                    st.session_state.pop("parsed_quick", None)
                    st.toast("Transaksi Isi Cepat tersimpan!", icon="🎉")
                    st.rerun()
            with pc2:
                if st.button("✖️ Bersihkan Preview", width="stretch"):
                    st.session_state.pop("parsed_quick", None)
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        # Full manual form (prefilled from quick parser if available)
        prefill = st.session_state.get("parsed_quick") or {}
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("📝 Form Tambah Pengeluaran Lengkap")
        with st.form("add_expense_form", clear_on_submit=True):
            fc1, fc2 = st.columns(2)
            with fc1:
                title = st.text_input("Nama Transaksi / Merchant", value=prefill.get("title", ""), placeholder="Contoh: Sarapan Nasi Uduk")
                amount = st.number_input("Nominal", min_value=1, value=max(1, int(prefill.get("amount") or 25_000)), step=1_000)
                exp_date = st.date_input(
                    "Tanggal Transaksi",
                    value=date.fromisoformat(prefill["expense_date"]) if prefill.get("expense_date") else date.today(),
                )
                deduct = st.checkbox("Potong saldo dompet otomatis", value=True)
            with fc2:
                cat_keys = [c.name for c in ExpenseCategory]
                default_cat_idx = cat_keys.index(prefill["category"]) if prefill.get("category") in cat_keys else 0
                category = st.selectbox(
                    "Kategori",
                    cat_keys,
                    index=default_cat_idx,
                    format_func=lambda k: ExpenseCategory.from_key(k).display(),
                )
                custom_cat_opts = [""] + [f"{c['icon']} {c['name']}" for c in custom_cats]
                custom_cat = st.selectbox("Sub-Kategori Kustom (Opsional)", custom_cat_opts)

                pm_keys = [p.name for p in PaymentMethod]
                default_pm_idx = pm_keys.index(prefill["payment_method"]) if prefill.get("payment_method") in pm_keys else 0
                payment_method = st.selectbox(
                    "Metode Pembayaran",
                    pm_keys,
                    index=default_pm_idx,
                    format_func=lambda k: PaymentMethod.from_key(k).display(),
                )
                selected_tags = st.multiselect("Tag Acara (#Tags)", PRESET_EVENT_TAGS)

            note_text = st.text_input("Catatan Tambahan", value=prefill.get("note", ""), placeholder="Tulis detail atau #tag kustom...")
            receipt_file = st.file_uploader("📷 Lampirkan Foto Struk Belanja (PNG/JPG/WEBP)", type=["png", "jpg", "jpeg", "webp"])

            submitted = st.form_submit_button("💾 Simpan Pengeluaran", type="primary", width="stretch")
            if submitted:
                if not title.strip():
                    st.error("Nama transaksi tidak boleh kosong.")
                else:
                    merged_note = " ".join(part for part in [note_text.strip(), " ".join(selected_tags)] if part).strip()
                    receipt_b64 = encode_receipt_image(receipt_file.getvalue()) if receipt_file else ""
                    db.add_expense(
                        uid,
                        title,
                        int(amount),
                        category,
                        payment_method,
                        exp_date.isoformat(),
                        merged_note,
                        receipt_b64=receipt_b64,
                        custom_category=custom_cat,
                        deduct_wallet=deduct,
                    )
                    st.session_state.pop("parsed_quick", None)
                    st.toast(f"Transaksi '{title}' berhasil dicatat!", icon="✅")
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 3: INTERACTIVE MONTHLY CALENDAR
    # ------------------------------------------------------------------
    # Membangun grid kalender per minggu menggunakan modul bawaan calendar.Calendar
    # Catatan: jika payday_start_day > 1, transaksi di akhir bulan sebelumnya tidak tampil pada grid bulan m
    with tab_cal:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        y, m = parse_month_key(month_key)
        st.subheader(f"📅 Kalender Pengeluaran — {calendar.month_name[m]} {y}")

        by_day: Dict[str, List[dict]] = {}
        for e in month_expenses:
            by_day.setdefault(e["expense_date"], []).append(e)

        cal = calendar.Calendar(firstweekday=0)
        weeks = cal.monthdayscalendar(y, m)
        day_names = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
        hdr_cols = st.columns(7)
        for idx, dn in enumerate(day_names):
            hdr_cols[idx].markdown(f"<div style='text-align:center;font-weight:700;opacity:0.75;font-size:0.82rem;'>{dn}</div>", unsafe_allow_html=True)

        for wk in weeks:
            w_cols = st.columns(7)
            for idx, d_num in enumerate(wk):
                if d_num == 0:
                    w_cols[idx].markdown("<div style='height:62px;'></div>", unsafe_allow_html=True)
                    continue
                iso = f"{y:04d}-{m:02d}-{d_num:02d}"
                txs = by_day.get(iso, [])
                day_sum = sum(int(t["amount"]) for t in txs)
                bg = "rgba(124, 92, 250, 0.14)" if day_sum > 0 else "rgba(148, 163, 184, 0.06)"
                border_c = palette["primary"] if day_sum > 0 else palette["border"]
                amt_lbl = fmt(day_sum) if day_sum > 0 else "—"
                w_cols[idx].markdown(
                    f"""
                    <div style="background:{bg};border:1px solid {border_c};border-radius:12px;padding:7px 6px;text-align:center;min-height:66px;margin-bottom:6px;">
                        <div style="font-weight:700;font-size:0.86rem;">{d_num}</div>
                        <div style="font-size:0.7rem;font-family:'JetBrains Mono',monospace;margin-top:3px;opacity:0.9;">{html.escape(amt_lbl)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        picked_date = st.date_input("🔎 Pilih tanggal untuk melihat detail transaksi:", value=date(y, m, min(date.today().day, calendar.monthrange(y, m)[1])))
        picked_txs = by_day.get(picked_date.isoformat(), [])
        if picked_txs:
            df_day = pd.DataFrame([
                {
                    "Transaksi": t["title"],
                    "Kategori": ExpenseCategory.from_key(t["category"]).display(),
                    "Metode": PaymentMethod.from_key(t["payment_method"]).display(),
                    "Nominal": fmt(int(t["amount"])),
                    "Catatan": t.get("note", ""),
                }
                for t in picked_txs
            ])
            st.dataframe(df_day, width="stretch", hide_index=True)
        else:
            st.caption(f"Tidak ada pengeluaran tercatat pada {picked_date.isoformat()}.")
        st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 4: RECURRING TEMPLATES & AUTO-LOG BILLS (v3.0)
    # ------------------------------------------------------------------
    # Kelola template tagihan berulang (catat manual 1-klik atau aktifkan Auto-Log otomatis tiap bulan)
    with tab_rec:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🔁 Pengeluaran Rutin & Auto-Log Tagihan Berulang")
        st.caption("Catat tagihan tetap dalam 1 ketukan, atau aktifkan **Auto-Log** agar tercatat otomatis setiap bulan saat tanggal jatuh tempo tiba.")

        templates = db.list_recurring_templates(uid)
        if templates:
            for tpl in templates:
                cat = ExpenseCategory.from_key(tpl["category"])
                pm = PaymentMethod.from_key(tpl["payment_method"])
                rc1, rc2, rc3, rc4 = st.columns([2.4, 1.1, 1.0, 0.7])
                with rc1:
                    auto_badge = "⚡ Auto-Log Aktif" if tpl.get("auto_log") else "Manual 1-Klik"
                    st.markdown(
                        f"**{cat.icon} {tpl['title']}** · `{fmt(int(tpl['amount']))}`  \n"
                        f"<small style='opacity:0.75;'>{cat.label_id} · {pm.label_id} · Tgl {tpl['due_day']} · {auto_badge}</small>",
                        unsafe_allow_html=True,
                    )
                with rc2:
                    if st.button("➕ Catat Sekarang", key=f"log_tpl_{tpl['id']}", width="stretch"):
                        db.add_expense(
                            uid,
                            tpl["title"],
                            int(tpl["amount"]),
                            tpl["category"],
                            tpl["payment_method"],
                            date.today().isoformat(),
                            (tpl.get("note") or "") + " #rutin",
                            deduct_wallet=True,
                        )
                        st.toast(f"'{tpl['title']}' dicatat ke pengeluaran hari ini!", icon="✅")
                        st.rerun()
                with rc3:
                    toggle_lbl = "⏸️ Matikan Auto" if tpl.get("auto_log") else "⚡ Aktifkan Auto"
                    if st.button(toggle_lbl, key=f"auto_tpl_{tpl['id']}", width="stretch"):
                        db.toggle_recurring_auto_log(uid, tpl["id"], not bool(tpl.get("auto_log")))
                        st.rerun()
                with rc4:
                    if st.button("🗑️", key=f"del_tpl_{tpl['id']}", width="stretch"):
                        db.delete_recurring_template(uid, tpl["id"])
                        st.rerun()
                st.divider()
        else:
            st.info("Belum ada template pengeluaran rutin.")

        with st.form("add_recurring_form", clear_on_submit=True):
            st.markdown("#### Tambah Template Tagihan Rutin")
            c1, c2, c3 = st.columns(3)
            with c1:
                r_title = st.text_input("Nama Tagihan", placeholder="contoh: Bayar Kos / Wi-Fi")
                r_amt = st.number_input("Nominal", min_value=1, value=250_000, step=10_000)
            with c2:
                r_cat = st.selectbox("Kategori", [c.name for c in ExpenseCategory], index=1, format_func=lambda k: ExpenseCategory.from_key(k).display())
                r_pm = st.selectbox("Metode", [p.name for p in PaymentMethod], index=2, format_func=lambda k: PaymentMethod.from_key(k).display())
            with c3:
                r_due = st.number_input("Tanggal Jatuh Tempo (1–28)", min_value=1, max_value=28, value=1)
                r_auto = st.checkbox("Aktifkan Auto-Log Otomatis", value=True)
            r_note = st.text_input("Catatan", placeholder="Opsional")
            if st.form_submit_button("💾 Simpan Template Rutin", type="primary", width="stretch"):
                if r_title.strip():
                    db.add_recurring_template(uid, r_title, int(r_amt), r_cat, r_pm, int(r_due), r_auto, r_note)
                    st.toast("Template tagihan rutin ditambahkan!", icon="✅")
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # TAB 5: CSV IMPORTER & CUSTOM CATEGORIES
    # ------------------------------------------------------------------
    # Alat bantu impor file CSV massal & CRUD sub-kategori kustom
    with tab_tools:
        t1, t2 = st.columns(2)
        with t1:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("📥 Impor Transaksi dari CSV")
            st.caption("Format kolom yang didukung: `Tanggal, Judul, Kategori, Metode Pembayaran, Nominal, Catatan`.")
            csv_file = st.file_uploader("Unggah file CSV", type=["csv"], key="csv_importer")
            if csv_file is not None:
                parsed_rows, errs = parse_csv_expenses(csv_file.getvalue())
                st.write(f"Ditemukan **{len(parsed_rows)} baris valid**" + (f" ({len(errs)} baris dilewati)." if errs else "."))
                if parsed_rows:
                    st.dataframe(pd.DataFrame(parsed_rows[:10]), width="stretch", hide_index=True)
                    if st.button("✅ Impor Semua ke Database", type="primary", width="stretch"):
                        for row in parsed_rows:
                            db.add_expense(
                                uid,
                                row["title"],
                                row["amount"],
                                row["category"],
                                row["payment_method"],
                                row["expense_date"],
                                row["note"],
                                deduct_wallet=False,
                            )
                        st.toast(f"{len(parsed_rows)} transaksi berhasil diimpor!", icon="📥")
                        st.rerun()
                if errs:
                    with st.expander("Lihat baris dilewati"):
                        for er in errs[:10]:
                            st.caption(er)
            st.markdown("</div>", unsafe_allow_html=True)

        with t2:
            st.markdown('<div class="sp-card">', unsafe_allow_html=True)
            st.subheader("🏷️ Sub-Kategori Kustom")
            st.caption("Tambahkan label kustom untuk mengelompokkan pengeluaran secara lebih spesifik.")
            with st.form("add_custom_cat", clear_on_submit=True):
                cc_name = st.text_input("Nama Sub-Kategori", placeholder="Contoh: Skripsi, Skincare, Nongkrong")
                cc_icon = st.text_input("Ikon Emoji", value="🏷️", max_chars=4)
                cc_parent = st.selectbox("Induk Kategori", [c.name for c in ExpenseCategory], format_func=lambda k: ExpenseCategory.from_key(k).display())
                if st.form_submit_button("➕ Tambah Sub-Kategori", type="primary", width="stretch"):
                    if cc_name.strip():
                        db.add_custom_category(uid, cc_name, cc_parent, cc_icon)
                        st.toast("Sub-kategori ditambahkan!", icon="🏷️")
                        st.rerun()

            if custom_cats:
                for cc in custom_cats:
                    c_a, c_b = st.columns([3, 1])
                    c_a.markdown(f"**{cc['icon']} {cc['name']}** · _{ExpenseCategory.from_key(cc['parent_category']).label_id}_")
                    if c_b.button("🗑️", key=f"del_cc_{cc['id']}"):
                        db.delete_custom_category(uid, cc["id"])
                        st.rerun()
            else:
                st.caption("Belum ada sub-kategori kustom.")
            st.markdown("</div>", unsafe_allow_html=True)
