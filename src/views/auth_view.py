"""Local Login & Register Gate Screen for SakuPintar v3.0."""

from __future__ import annotations

import streamlit as st

from src import auth, database as db


def render_auth_screen() -> None:
    col_l, col_c, col_r = st.columns([1, 1.55, 1])
    with col_c:
        st.markdown(
            """
            <div class="sp-auth-brand">
                <div class="sp-auth-logo">💎</div>
                <h1 style="margin:0;font-weight:800;letter-spacing:-0.02em;">SakuPintar <span style="font-size:0.55em;opacity:0.75;">v3.0</span></h1>
                <p style="opacity:0.78;margin-top:6px;">
                    Pengelola Keuangan Pribadi · Anggaran Otomatis · Asisten Pintar Offline
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="sp-card">', unsafe_allow_html=True)
        tab_login, tab_register = st.tabs(["🔐 Masuk Akun", "✨ Daftar Akun Baru"])

        with tab_login:
            with st.form("login_form", clear_on_submit=False):
                username = st.text_input("Username", placeholder="contoh: rama_dev")
                password = st.text_input("Kata Sandi", type="password", placeholder="Minimal 6 karakter")
                submitted = st.form_submit_button("Masuk ke Dashboard", type="primary", width="stretch")
                if submitted:
                    ok, msg, user = auth.authenticate_user(username, password)
                    if ok and user:
                        st.session_state["user_id"] = user["id"]
                        st.session_state["flash_success"] = msg
                        st.rerun()
                    else:
                        st.error(msg)

        with tab_register:
            with st.form("register_form", clear_on_submit=False):
                reg_name = st.text_input("Nama Lengkap", placeholder="contoh: Rama Saputra")
                reg_user = st.text_input("Username", placeholder="huruf/angka tanpa spasi, mis. rama24")
                reg_email = st.text_input("Email (Opsional)", placeholder="rama@email.com")
                reg_pass = st.text_input("Kata Sandi", type="password", placeholder="Minimal 6 karakter")
                reg_confirm = st.text_input("Konfirmasi Kata Sandi", type="password", placeholder="Ulangi kata sandi")
                seed_demo = st.checkbox("Isi data demo otomatis agar langsung terlihat grafik & fitur lengkap", value=True)
                reg_submit = st.form_submit_button("Buat Akun & Masuk", type="primary", width="stretch")
                if reg_submit:
                    ok, msg, user = auth.register_user(reg_user, reg_name, reg_email, reg_pass, reg_confirm)
                    if ok and user:
                        if seed_demo:
                            db.seed_demo_data(user["id"])
                        st.session_state["user_id"] = user["id"]
                        st.session_state["flash_success"] = msg
                        st.rerun()
                    else:
                        st.error(msg)

        st.markdown("</div>", unsafe_allow_html=True)
        st.caption("🔒 Data tersimpan aman secara lokal di SQLite (`sakupintar.db`) dengan enkripsi kata sandi PBKDF2-SHA256.")
