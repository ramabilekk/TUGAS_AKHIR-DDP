"""Clean flat theme & UI components using the Plum-Rose-Cream palette (#150016 to #FFE3D8)."""

from __future__ import annotations

import html
from typing import Dict

import streamlit as st


def get_palette(theme: str = "dark") -> Dict[str, str]:
    """Return color tokens derived from #150016, #29104A, #522C5D, #845162, #E3B6B1, #FFE3D8."""
    if theme == "light":
        return {
            "bg": "#FFF6F2",
            "surface": "#FFFFFF",
            "surface_solid": "#FFFFFF",
            "sidebar_bg": "#FFE3D8",
            "input_bg": "#FFFFFF",
            "border": "#E3B6B1",
            "text": "#150016",
            "muted": "#522C5D",
            "primary": "#522C5D",
            "secondary": "#845162",
            "tertiary": "#B76E14",
            "danger": "#C83E4D",
            "safe": "#2E7D5B",
            "hero_bg": "#29104A",
            "hero_border": "#522C5D",
            "hero_text": "#FFE3D8",
            "hero_sub": "#E3B6B1",
            "btn_primary_bg": "#522C5D",
            "btn_primary_hover": "#845162",
            "btn_primary_text": "#FFE3D8",
            "plotly_template": "plotly_white",
            "plotly_text": "#150016",
            "plotly_grid": "rgba(82, 44, 93, 0.12)",
        }
    return {
        "bg": "#150016",
        "surface": "#29104A",
        "surface_solid": "#29104A",
        "sidebar_bg": "#1F0A36",
        "input_bg": "#1E0930",
        "border": "#522C5D",
        "text": "#FFE3D8",
        "muted": "#E3B6B1",
        "primary": "#E3B6B1",
        "secondary": "#C58C97",
        "tertiary": "#FFE3D8",
        "danger": "#F07178",
        "safe": "#7AD3A8",
        "hero_bg": "#29104A",
        "hero_border": "#845162",
        "hero_text": "#FFE3D8",
        "hero_sub": "#E3B6B1",
        "btn_primary_bg": "#845162",
        "btn_primary_hover": "#522C5D",
        "btn_primary_text": "#FFE3D8",
        "plotly_template": "plotly_dark",
        "plotly_text": "#FFE3D8",
        "plotly_grid": "rgba(227, 182, 177, 0.14)",
    }


def inject_liquid_glass_css(theme: str = "dark") -> None:
    """Inject clean solid CSS styling using the selected theme palette (no glassmorphism)."""
    p = get_palette(theme)
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {p['text']};
        }}

        .stApp {{
            background-color: {p['bg']};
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

        /* Hero Card */
        .sp-hero {{
            background-color: {p['hero_bg']};
            border: 1px solid {p['hero_border']};
            border-radius: 16px;
            padding: 24px 28px;
            color: {p['hero_text']} !important;
            margin-bottom: 18px;
        }}
        .sp-hero * {{ color: {p['hero_text']} !important; }}
        .sp-hero-sub {{ color: {p['hero_sub']} !important; font-size: 0.9rem; font-weight: 500; }}
        .sp-hero-amount {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 2.1rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            margin: 6px 0 10px 0;
        }}

        /* Solid Surface Card */
        .sp-card {{
            background-color: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 18px 20px;
            margin-bottom: 14px;
        }}
        .sp-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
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
            letter-spacing: 0.04em;
        }}
        .sp-pill-safe {{ background: rgba(122, 211, 168, 0.16); color: #7AD3A8 !important; border: 1px solid #7AD3A8; }}
        .sp-pill-caution {{ background: rgba(255, 227, 216, 0.16); color: #FFE3D8 !important; border: 1px solid #E3B6B1; }}
        .sp-pill-over {{ background: rgba(240, 113, 120, 0.18); color: #F07178 !important; border: 1px solid #F07178; }}

        /* Progress Bar */
        .sp-prog-track {{
            width: 100%;
            height: 9px;
            border-radius: 999px;
            background: rgba(132, 81, 98, 0.28);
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
            background: rgba(132, 81, 98, 0.22);
            color: {p['primary']};
            border: 1px solid {p['border']};
        }}

        /* Forms & Inputs */
        div[data-testid="stForm"] {{
            background-color: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 20px;
        }}
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div {{
            background-color: {p['input_bg']} !important;
            border-color: {p['border']} !important;
            color: {p['text']} !important;
        }}
        div[data-baseweb="input"] input {{
            color: {p['text']} !important;
        }}

        /* Tabs */
        button[data-baseweb="tab"] {{
            color: {p['muted']} !important;
            font-weight: 600;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: {p['text']} !important;
            border-bottom-color: {p['btn_primary_bg']} !important;
        }}

        /* Buttons */
        div.stButton > button,
        div[data-testid="stFormSubmitButton"] > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid {p['border']};
            background-color: {p['surface']};
            color: {p['text']};
        }}
        div.stButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"] {{
            background-color: {p['btn_primary_bg']} !important;
            color: {p['btn_primary_text']} !important;
            border: 1px solid {p['btn_primary_bg']} !important;
        }}
        div.stButton > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
            background-color: {p['btn_primary_hover']} !important;
            border-color: {p['border']} !important;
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
            width: 60px;
            height: 60px;
            border-radius: 16px;
            background-color: #522C5D;
            border: 1px solid #845162;
            font-size: 1.9rem;
            margin-bottom: 10px;
        }}

        footer {{ visibility: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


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


def status_pill_html(status: str) -> str:
    s = status.upper()
    if s in ("OVER", "BOROS"):
        cls, lbl = "sp-pill-over", "🔴 BOROS / OVER"
    elif s in ("CAUTION", "PERHATIAN"):
        cls, lbl = "sp-pill-caution", "🟡 PERHATIAN"
    else:
        cls, lbl = "sp-pill-safe", "🟢 AMAN"
    return f'<span class="sp-pill {cls}">{lbl}</span>'


def apply_plotly_theme(fig, theme: str = "dark", height: int = 320):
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
    fig.update_yaxes(gridcolor=p["plotly_grid"], showline=False)
    return fig
