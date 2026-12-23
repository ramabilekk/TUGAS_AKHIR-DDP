"""Profile, Preferences, Security, Backup & Restore Settings View."""

from __future__ import annotations

import streamlit as st

from src import auth, database as db
from src.models import CURRENCIES


# ==============================================================================
# VIEW: src/views/settings_view.py
# Deskripsi: Halaman Pengaturan Akun, Personalisasi & Backup:
#            - Form ubah profil, tema gelap/terang, mata uang, dan mode privasi
#            - Form ubah kata sandi (memverifikasi kata sandi lama terlebih dahulu)
#            - Ekspor cadangan penuh JSON & impor (Restore) JSON
#            - Tombol muat Data Demo untuk eksplorasi fitur
# ==============================================================================

# Merender halaman Pengaturan & Backup data pengguna
def render_settings(user: dict) -> None:
    uid = user["id"]

    st.markdown("### ⚙️ Pengaturan Akun, Personalisasi & Cadangan Data")

    # Kolom kiri: Profil/personalisasi & keamanan kata sandi; Kolom kanan: Backup/Restore & Data Demo
    c1, c2 = st.columns(2)

    with c1:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("👤 Profil & Personalisasi")
        with st.form("profile_form"):
            new_name = st.text_input("Nama Lengkap", value=user["full_name"])
            new_email = st.text_input("Email", value=user.get("email", ""))
            new_theme = st.selectbox("Tema Antarmuka", ["dark", "light"], index=0 if user.get("theme", "dark") == "dark" else 1, format_func=lambda t: "🌙 Tema Gelap" if t == "dark" else "☀️ Tema Terang")
            curr_keys = list(CURRENCIES.keys())
            cur_code = user.get("currency", "IDR")
            new_curr = st.selectbox("Mata Uang", curr_keys, index=curr_keys.index(cur_code) if cur_code in curr_keys else 0, format_func=lambda c: CURRENCIES[c].display_name)
            new_priv = st.toggle("🕶️ Mode Privasi (Sembunyikan Nominal)", value=bool(user.get("privacy_mode", 0)))
            if st.form_submit_button("💾 Simpan Pengaturan", type="primary", width="stretch"):
                db.update_user_preferences(
                    uid,
                    full_name=new_name.strip() or user["full_name"],
                    email=new_email.strip(),
                    theme=new_theme,
                    currency=new_curr,
                    privacy_mode=1 if new_priv else 0,
                )
                st.toast("Pengaturan profil & tampilan disimpan!", icon="✅")
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🔐 Ubah Kata Sandi")
        with st.form("change_pw_form", clear_on_submit=True):
            old_pw = st.text_input("Kata Sandi Lama", type="password")
            new_pw = st.text_input("Kata Sandi Baru", type="password")
            conf_pw = st.text_input("Konfirmasi Kata Sandi Baru", type="password")
            if st.form_submit_button("🔑 Perbarui Kata Sandi", width="stretch"):
                ok, msg = auth.change_user_password(uid, old_pw, new_pw, conf_pw)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("💾 Backup & Restore Data (JSON)")
        st.caption("Cadangkan seluruh data keuangan akun Anda ke file `.json` lokal, atau pulihkan dari cadangan sebelumnya.")

        backup_str = db.export_user_backup_json(uid)
        st.download_button(
            "⬇️ Unduh Cadangan Penuh (.json)",
            data=backup_str.encode("utf-8"),
            file_name=f"SakuPintar_Backup_{user['username']}.json",
            mime="application/json",
            type="primary",
            width="stretch",
        )

        st.divider()
        restore_file = st.file_uploader("⬆️ Pulihkan dari File Cadangan (.json)", type=["json"], key="restore_json")
        if restore_file is not None:
            if st.button("⚠️ Timpa & Pulihkan Data Akun", width="stretch"):
                try:
                    counts = db.restore_user_backup_json(uid, restore_file.getvalue().decode("utf-8"))
                    st.success(
                        f"Data dipulihkan: {counts['expenses']} transaksi, {counts['budgets']} anggaran, "
                        f"{counts['savings_goals']} celengan, {counts['subscriptions']} langganan, {counts['debts']} utang/piutang."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Gagal memulihkan file JSON: {exc}")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        st.subheader("🧪 Data Demo")
        st.caption("Tambahkan data contoh transaksi, anggaran, celengan impian, langganan, dan tren kekayaan bersih untuk keperluan demonstrasi.")
        if st.button("✨ Muat / Tambah Data Demo SakuPintar", width="stretch"):
            db.seed_demo_data(uid)
            st.toast("Data demo berhasil dimuat!", icon="🎉")
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
