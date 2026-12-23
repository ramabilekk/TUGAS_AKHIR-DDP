"""Clean Light & Dark UI theme"""

from __future__ import annotations

import html
from typing import Dict

import streamlit as st


# ==============================================================================
# MODUL: src/ui_theme.py
# Deskripsi: Sistem tema antarmuka Light & Dark (token warna, injeksi CSS kustom,
#            komponen kartu KPI, badge status kesehatan, dan tema grafik Plotly).
# Catatan konsep DDP: Tidak ada fungsi rekursif; hanya memakai percabangan tema
#            dan f-string HTML/CSS dengan html.escape() untuk mencegah XSS.
# ==============================================================================

# Mengembalikan kamus token warna sesuai tema ('light' atau 'dark')
# Catatan: pada mode 'light', nilai "secondary": "#46FF" tampak terpotong (hex 4 digit)
def get_palette(theme: str = "dark") -> Dict[str, str]:
    """Return Light & Dark color tokens matching the CUBIC dashboard aesthetic."""
    if theme == "light":
        return {
            "bg": "#F5F6FA",
            "surface": "#FFFFFF",
            "surface_solid": "#FFFFFF",
            "sidebar_bg": "#FFFFFF",
            "input_bg": "#FFFFFF",
            "border": "#E8EBF2",
            "shadow": "0 2px 10px rgba(17, 24, 39, 0.04)",
            "text": "#181A24",
            "muted": "#6B7280",
            "primary": "#7C5CFA",
            "secondary": "#46FF",
            "tertiary": "#F5B749",
            "danger": "#F8595C",
            "safe": "#34C77B",
            "pill_safe_bg": "rgba(52, 199, 123, 0.14)",
            "pill_safe_text": "#47D48B",
            "pill_caution_bg": "rgba(245, 183, 73, 0.16)",
            "pill_caution_text": "#B7791F",
            "pill_over_bg": "rgba(241, 96, 99, 0.14)",
            "pill_over_text": "#D64545",
            "hero_bg": "#FFFFFF",
            "hero_border": "#E8EBF2",
            "hero_text": "#181A24",
            "hero_sub": "#6B7280",
            "nav_active_bg": "#F1ECFE",
            "btn_bg": "#FFFFFF",
            "btn_hover_bg": "#F5F6FA",
            "btn_primary_bg": "#7C5CFA",
            "btn_primary_hover": "#6946F5",
            "btn_primary_text": "#FFFFFF",
            "plotly_template": "plotly_white",
            "plotly_text": "#181A24",
            "plotly_grid": "rgba(24, 26, 36, 0.07)",
        }
    return {
        "bg": "#111218",
        "surface": "#1A1C24",
        "surface_solid": "#1A1C24",
        "sidebar_bg": "#171921",
        "input_bg": "#232632",
        "border": "#272A36",
        "shadow": "0 2px 12px rgba(0, 0, 0, 0.25)",
        "text": "#F4F5F8",
        "muted": "#8F95A8",
        "primary": "#7C5CFA",
        "secondary": "#4DA6FF",
        "tertiary": "#F5B749",
        "danger": "#F16063",
        "safe": "#34C77B",
        "pill_safe_bg": "rgba(52, 199, 123, 0.16)",
        "pill_safe_text": "#4ADE80",
        "pill_caution_bg": "rgba(245, 183, 73, 0.16)",
        "pill_caution_text": "#F5B749",
        "pill_over_bg": "rgba(241, 96, 99, 0.16)",
        "pill_over_text": "#F16063",
        "hero_bg": "#1A1C24",
        "hero_border": "#272A36",
        "hero_text": "#F4F5F8",
        "hero_sub": "#8F95A8",
        "nav_active_bg": "rgba(124, 92, 250, 0.16)",
        "btn_bg": "#232632",
        "btn_hover_bg": "#2C3040",
        "btn_primary_bg": "#7C5CFA",
        "btn_primary_hover": "#6946F5",
        "btn_primary_text": "#FFFFFF",
        "plotly_template": "plotly_dark",
        "plotly_text": "#F4F5F8",
        "plotly_grid": "rgba(244, 245, 248, 0.08)",
    }


# Menyuntikkan CSS kustom ke halaman Streamlit untuk kartu, tombol, sidebar, dan form
def inject_liquid_glass_css(theme: str = "dark") -> None:
    """Inject clean Light & Dark CSS styling inspired by the CUBIC dashboard."""
    p = get_palette(theme)
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {p['text']};
        }}

        .stApp,
        div[data-testid="stAppViewContainer"],
        section[data-testid="stMain"] {{
            background-color: {p['bg']} !important;
            color: {p['text']} !important;
        }}

        div[data-testid="stMarkdownContainer"] h1,
        div[data-testid="stMarkdownContainer"] h2,
        div[data-testid="stMarkdownContainer"] h3,
        div[data-testid="stMarkdownContainer"] h4,
        div[data-testid="stMarkdownContainer"] p,
        div[data-testid="stCaptionContainer"] p {{
            color: {p['text']};
        }}

        header[data-testid="stHeader"] {{
            background-color: {p['bg']} !important;
        }}

        section[data-testid="stSidebar"] {{
            background-color: {p['sidebar_bg']} !important;
            border-right: 1px solid {p['border']};
        }}

        section[data-testid="stSidebar"] * {{
            color: {p['text']};
        }}

        /* Sidebar Navigation Radio Highlight */
        section[data-testid="stSidebar"] div[role="radiogroup"] label {{
            padding: 8px 12px;
            border-radius: 10px;
            margin-bottom: 2px;
            transition: background-color 0.15s ease;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
            background-color: {p['nav_active_bg']};
            border-left: 3px solid {p['primary']};
            font-weight: 700;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {{
            color: {p['primary']} !important;
            font-weight: 700;
        }}

        /* Hero Summary Card */
        .sp-hero {{
            background-color: {p['hero_bg']};
            border: 1px solid {p['hero_border']};
            border-left: 4px solid {p['primary']};
            border-radius: 16px;
            padding: 22px 26px;
            color: {p['hero_text']} !important;
            box-shadow: {p['shadow']};
            margin-bottom: 18px;
        }}
        .sp-hero * {{ color: {p['hero_text']}; }}
        .sp-hero-sub {{ color: {p['hero_sub']} !important; font-size: 0.88rem; font-weight: 500; }}
        .sp-hero-amount {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 2.1rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            margin: 6px 0 10px 0;
            color: {p['hero_text']} !important;
        }}

        /* Clean Surface Card */
        .sp-card {{
            background-color: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 18px 20px;
            box-shadow: {p['shadow']};
            margin-bottom: 14px;
        }}
        .sp-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {p['muted']};
            margin-bottom: 6px;
        }}
        .sp-kpi-value {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.38rem;
            font-weight: 700;
            color: {p['text']};
        }}
        .sp-kpi-sub {{
            font-size: 0.8rem;
            color: {p['muted']};
            margin-top: 4px;
        }}

        /* Status Pills */
        .sp-pill {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
            letter-spacing: 0.03em;
        }}
        .sp-pill-safe {{ background: {p['pill_safe_bg']}; color: {p['pill_safe_text']} !important; }}
        .sp-pill-caution {{ background: {p['pill_caution_bg']}; color: {p['pill_caution_text']} !important; }}
        .sp-pill-over {{ background: {p['pill_over_bg']}; color: {p['pill_over_text']} !important; }}

        /* Progress Bar */
        .sp-prog-track {{
            width: 100%;
            height: 8px;
            border-radius: 999px;
            background: rgba(124, 92, 250, 0.14);
            overflow: hidden;
            margin-top: 8px;
        }}
        .sp-prog-fill {{
            height: 100%;
            border-radius: 999px;
        }}

        /* Tag chip */
        .sp-tag {{
            display: inline-block;
            padding: 2px 9px;
            margin-right: 4px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background: {p['nav_active_bg']};
            color: {p['primary']};
            border: 1px solid rgba(124, 92, 250, 0.25);
        }}

        /* Forms & Inputs */
        div[data-testid="stForm"] {{
            background-color: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 20px;
            box-shadow: {p['shadow']};
        }}
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div,
        div[data-baseweb="textarea"] > div {{
            background-color: {p['input_bg']} !important;
            border-color: {p['border']} !important;
            color: {p['text']} !important;
            border-radius: 10px !important;
        }}
        div[data-baseweb="input"] input,
        div[data-baseweb="textarea"] textarea {{
            color: {p['text']} !important;
        }}
        label, .stTextInput label p, .stSelectbox label p, .stNumberInput label p, .stDateInput label p {{
            color: {p['text']} !important;
        }}

        /* Tabs */
        button[data-baseweb="tab"] {{
            color: {p['muted']} !important;
            font-weight: 600;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: {p['primary']} !important;
            border-bottom-color: {p['primary']} !important;
        }}

        /* Buttons */
        div.stButton > button,
        div[data-testid="stFormSubmitButton"] > button,
        div.stDownloadButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid {p['border']} !important;
            background-color: {p['btn_bg']} !important;
            color: {p['text']} !important;
        }}
        div.stButton > button:hover,
        div.stDownloadButton > button:hover {{
            background-color: {p['btn_hover_bg']} !important;
            border-color: {p['primary']} !important;
        }}
        div.stButton > button[kind="primary"],
        div.stDownloadButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"] {{
            background-color: {p['btn_primary_bg']} !important;
            color: {p['btn_primary_text']} !important;
            border: 1px solid {p['btn_primary_bg']} !important;
        }}
        div.stButton > button[kind="primary"]:hover,
        div.stDownloadButton > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
            background-color: {p['btn_primary_hover']} !important;
            border-color: {p['btn_primary_hover']} !important;
        }}

        /* Auth Container */
        .sp-auth-brand {{
            text-align: center;
            padding: 20px 12px 10px 12px;
        }}
        .sp-auth-logo {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 58px;
            height: 58px;
            border-radius: 15px;
            background-color: #7C5CFA;
            color: #FFFFFF;
            font-size: 1.85rem;
            margin-bottom: 10px;
            box-shadow: 0 6px 18px rgba(124, 92, 250, 0.30);
        }}

        footer {{ visibility: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# Merender kartu metrik KPI dengan escaping HTML agar input teks aman ditampilkan
def render_glass_kpi(label: str, value: str, subtitle: str = "", accent: str = "") -> None:
    val_style = f"style='color:{accent};'" if accent else ""
    st.markdown(
        f"""
        <div class="sp-card">
            <div class="sp-kpi-label">{html.escape(label)}</div>
            <div class="sp-kpi-value" {val_style}>{html.escape(value)}</div>
            <div class="sp-kpi-sub">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# Mengubah kode status ('SAFE'/'CAUTION'/'OVER' atau ID) menjadi badge pill HTML berwarna
def status_pill_html(status: str) -> str:
    s = status.upper()
    if s in ("OVER", "BOROS"):
        cls, lbl = "sp-pill-over", "🔴 BOROS / OVER"
    elif s in ("CAUTION", "PERHATIAN"):
        cls, lbl = "sp-pill-caution", "🟡 PERHATIAN"
    else:
        cls, lbl = "sp-pill-safe", "🟢 AMAN"
    return f'<span class="sp-pill {cls}">{lbl}</span>'


# Menyeragamkan tampilan grafik Plotly (background transparan, font, tinggi, grid) sesuai tema
# Jika privacy_mode aktif, label angka sumbu Y dan nominal hover ikut disamarkan
def apply_plotly_theme(fig, theme: str = "dark", height: int = 320, privacy_mode: bool = False):
    p = get_palette(theme)
    fig.update_layout(
        template=p["plotly_template"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Plus Jakarta Sans, sans-serif", color=p["plotly_text"], size=12),
        height=height,
        margin=dict(l=14, r=14, t=30, b=14),
    )
    fig.update_xaxes(gridcolor=p["plotly_grid"], showline=False)
    fig.update_yaxes(gridcolor=p["plotly_grid"], showline=False, showticklabels=not privacy_mode)
    if privacy_mode:
        for trace in fig.data:
            if trace.type == "pie":
                trace.hovertemplate = "%{label}<br><b>••••••</b> (%{percent})<extra></extra>"
            else:
                trace.hovertemplate = "%{x}<br><b>••••••</b><extra></extra>"
    return fig
