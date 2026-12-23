"""SakuPintar v3.0 — Python + Streamlit Personal Finance Application.

Inspired by https://github.com/ramabilekk/Saku-Pintar
Built with modular Python, SQLite local persistence, Plotly charts, and Liquid Glass styling.
"""

from __future__ import annotations

import streamlit as st

from src import database as db
from src.models import CURRENCIES, current_cycle_month_key, shift_month_key
from src.ui_theme import inject_liquid_glass_css
from src.views.assistant_view import render_smart_assistant
from src.views.auth_view import render_auth_screen
from src.views.budget_view import render_budget_planner
from src.views.dashboard_view import render_dashboard
from src.views.expenses_view import render_expenses
from src.views.savings_view import render_savings_and_wallets
from src.views.settings_view import render_settings


# ==============================================================================
# FILE UTAMA (ENTRY POINT): app.py
# Deskripsi: Mengatur konfigurasi halaman Streamlit, gerbang autentikasi,
#            navigasi sidebar, kontrol cepat (tema/privasi/mata uang),
#            auto-log tagihan rutin, dan routing ke 6 halaman fitur utama.
# Catatan konsep DDP: File ini tidak memakai fungsi rekursif; pemanggilan
#            st.rerun() hanya memerintahkan Streamlit menjalankan ulang skrip
#            dari awal saat state berubah (bukan rekursi fungsi Python).
# ==============================================================================

# Konfigurasi halaman utama browser (judul tab, ikon, layout lebar, sidebar terbuka)
st.set_page_config(
    page_title="SakuPintar — Pengelola Keuangan Pribadi",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="expanded",
)


# Fungsi utama aplikasi: dijalankan setiap kali Streamlit me-render/rerun halaman
def main() -> None:
    # 1) Pastikan database SQLite dan seluruh tabel sudah terbentuk
    db.init_db()

    # 2) Cek status login dari session_state (penyimpanan sementara per sesi browser)
    user_id = st.session_state.get("user_id")
    user = db.get_user_by_id(int(user_id)) if user_id else None

    # Percabangan gerbang autentikasi: jika belum login, tampilkan halaman Login/Daftar
    if user is None:
        inject_liquid_glass_css("dark")
        render_auth_screen()
        return

    # 3) Terapkan tema antarmuka (gelap/terang) sesuai preferensi pengguna
    theme = user.get("theme", "dark")
    inject_liquid_glass_css(theme)

    # Tampilkan notifikasi toast satu kali setelah login/registrasi (pop menghapus key)
    if st.session_state.get("flash_success"):
        st.toast(st.session_state.pop("flash_success"), icon="🎉")

    # 4) Fitur Auto-Log tagihan rutin: hanya dicek 1x per sesi login via flag auto_key
    auto_key = f"auto_logged_checked_{user['id']}"
    if not st.session_state.get(auto_key):
        logged = db.run_auto_log_recurring_bills(user["id"])
        st.session_state[auto_key] = True
        if logged:
            st.toast(f"⚡ Tagihan rutin tercatat otomatis: {', '.join(logged)}", icon="🔁")

    # 5) Tentukan periode bulan aktif berdasarkan siklus tanggal gajian pengguna
    payday = int(user.get("payday_start_day", 1))
    if "active_month_key" not in st.session_state:
        st.session_state["active_month_key"] = current_cycle_month_key(payday)

    # ------------------------------------------------------------------
    # SIDEBAR NAVIGATION & QUICK CONTROLS
    # ------------------------------------------------------------------
    with st.sidebar:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:12px;padding:6px 4px 12px 4px;">
                <div style="width:44px;height:44px;border-radius:12px;background:#7C5CFA;color:#FFFFFF;
                            display:flex;align-items:center;justify-content:center;font-size:1.35rem;flex-shrink:0;">
                    💎
                </div>
                <div>
                    <div style="font-weight:800;font-size:1.08rem;line-height:1.15;">SakuPintar</div>
                    <div style="font-size:0.78rem;opacity:0.82;">Halo, <strong>{user['full_name']}</strong></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Navigasi periode bulan sebelumnya / berikutnya memakai fungsi aritmatika shift_month_key
        m_prev, m_lbl, m_next = st.columns([0.8, 2.2, 0.8])
        with m_prev:
            if st.button("◀", key="prev_month_btn", width="stretch"):
                st.session_state["active_month_key"] = shift_month_key(st.session_state["active_month_key"], -1)
                st.rerun()
        with m_lbl:
            st.markdown(
                f"<div style='text-align:center;font-weight:700;padding-top:6px;font-family:JetBrains Mono,monospace;'>{st.session_state['active_month_key']}</div>",
                unsafe_allow_html=True,
            )
        with m_next:
            if st.button("▶", key="next_month_btn", width="stretch"):
                st.session_state["active_month_key"] = shift_month_key(st.session_state["active_month_key"], 1)
                st.rerun()

        st.divider()

        # Daftar menu navigasi utama (ditampilkan sebagai tombol radio di sidebar)
        nav_pages = [
            "🏠 Beranda",
            "🧾 Pengeluaran Harian",
            "🧮 Anggaran Otomatis",
            "💎 Dompet & Tabungan",
            "✨ Asisten Pintar",
            "⚙️ Pengaturan & Backup",
        ]
        selected_page = st.radio("Navigasi Utama", nav_pages, label_visibility="collapsed")

        st.divider()
        st.caption("⚡ Kontrol Cepat")

        # Tombol pintas ubah tema gelap/terang & mode privasi nominal
        qc1, qc2 = st.columns(2)
        with qc1:
            next_theme = "light" if theme == "dark" else "dark"
            theme_lbl = "☀️ Terang" if theme == "dark" else "🌙 Gelap"
            if st.button(theme_lbl, width="stretch"):
                # Catatan bug: update_user_preferences di database.py memeriksa whitelist huruf kapital
                # sehingga argumen lowercase ini saat ini belum tersimpan ke SQLite.
                db.update_user_preferences(user["id"], theme=next_theme)
                st.rerun()
        with qc2:
            cur_priv = bool(user.get("privacy_mode", 0))
            priv_lbl = "👁️ Tampil" if cur_priv else "🕶️ Privasi"
            if st.button(priv_lbl, width="stretch"):
                db.update_user_preferences(user["id"], privacy_mode=0 if cur_priv else 1)
                st.rerun()

        # Pilihan mata uang aktif (IDR, USD, EUR, SGD, MYR, JPY, SAR, AUD)
        curr_keys = list(CURRENCIES.keys())
        cur_code = user.get("currency", "IDR")
        picked_curr = st.selectbox(
            "Mata Uang",
            curr_keys,
            index=curr_keys.index(cur_code) if cur_code in curr_keys else 0,
            format_func=lambda c: CURRENCIES[c].display_name,
        )
        if picked_curr != cur_code:
            db.update_user_preferences(user["id"], currency=picked_curr)
            st.rerun()

        st.divider()
        # Tombol keluar: membersihkan seluruh session_state lalu rerun kembali ke layar login
        if st.button("🚪 Keluar Akun", width="stretch"):
            st.session_state.clear()
            st.rerun()

    # ------------------------------------------------------------------
    # MAIN PAGE ROUTING
    # ------------------------------------------------------------------
    # Routing halaman utama menggunakan percabangan if/elif berdasarkan menu sidebar
    month_key = st.session_state["active_month_key"]

    if selected_page == "🏠 Beranda":
        render_dashboard(user, month_key)
    elif selected_page == "🧾 Pengeluaran Harian":
        render_expenses(user, month_key)
    elif selected_page == "🧮 Anggaran Otomatis":
        render_budget_planner(user, month_key)
    elif selected_page == "💎 Dompet & Tabungan":
        render_savings_and_wallets(user, month_key)
    elif selected_page == "✨ Asisten Pintar":
        render_smart_assistant(user, month_key)
    elif selected_page == "⚙️ Pengaturan & Backup":
        render_settings(user)


# Guard standar Python agar main() hanya jalan ketika file dieksekusi langsung
if __name__ == "__main__":
    main()
