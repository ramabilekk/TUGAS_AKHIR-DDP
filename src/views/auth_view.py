"""Local Login & Register Gate Screen for SakuPintar v3.0."""

from __future__ import annotations

import streamlit as st

from src import auth


# ==============================================================================
# VIEW: src/views/auth_view.py
# Deskripsi: Halaman gerbang autentikasi lokal (tab Masuk Akun & Daftar Akun Baru).
#            Menyimpan user_id ke session_state setelah login/registrasi sukses
#            lalu memanggil st.rerun() agar app.py menampilkan halaman utama.
# ==============================================================================

# Merender tampilan Login & Register terpusat di tengah layar
def render_auth_screen() -> None:
    col_l, col_c, col_r = st.columns([1, 1.55, 1])
    with col_c:
        st.markdown(
            """
            <div class="sp-auth-brand">
                <div class="sp-auth-logo">💎</div>
                <h1 style="margin:0;font-weight:800;letter-spacing:-0.02em;">SakuPintar</h1>
                <p style="opacity:0.82;margin-top:6px;">
                    Pengelola Keuangan Pribadi · Anggaran Otomatis · Asisten Pintar Offline
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Dua tab utama: Login untuk pengguna lama, Register untuk membuat akun baru
        tab_login, tab_register = st.tabs(["🔐 Masuk Akun", "✨ Daftar Akun Baru"])

        # --- Tab Masuk Akun ---
        with tab_login:
            with st.form("login_form", clear_on_submit=False):
                username = st.text_input("Username")
                password = st.text_input("Kata Sandi", type="password")
                submitted = st.form_submit_button("Masuk", type="primary", width="stretch")
                if submitted:
                    ok, msg, user = auth.authenticate_user(username, password)
                    if ok and user:
                        st.session_state["user_id"] = user["id"]
                        st.session_state["flash_success"] = msg
                        st.rerun()
                    else:
                        st.error(msg)

        # --- Tab Daftar Akun Baru ---
        with tab_register:
            with st.form("register_form", clear_on_submit=False):
                reg_name = st.text_input("Nama Lengkap")
                reg_user = st.text_input("Username")
                reg_email = st.text_input("Email (Opsional)")
                reg_pass = st.text_input("Kata Sandi", type="password")
                reg_confirm = st.text_input("Konfirmasi Kata Sandi", type="password")
                reg_submit = st.form_submit_button("Buat Akun & Masuk", type="primary", width="stretch")
                if reg_submit:
                    ok, msg, user = auth.register_user(reg_user, reg_name, reg_email, reg_pass, reg_confirm)
                    if ok and user:
                        st.session_state["user_id"] = user["id"]
                        st.session_state["flash_success"] = msg
                        st.rerun()
                    else:
                        st.error(msg)
