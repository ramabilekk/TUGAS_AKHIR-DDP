"""Liquid Glass (Glassmorphism) theme & UI components faithfully inspired by SakuPintar v3.0."""

from __future__ import annotations

import html
from typing import Dict

import streamlit as st


def get_palette(theme: str = "dark") -> Dict[str, str]:
    if theme == "light":
        return {
            "bg": "#EAF2F5",
            "surface": "rgba(255, 255, 255, 0.78)",
            "surface_solid": "#FFFFFF",
            "sidebar_bg": "rgba(244, 249, 251, 0.92)",
            "border": "rgba(180, 208, 218, 0.72)",
            "text": "#0D1D22",
            "muted": "#4B646B",
            "primary": "#0A876A",
            "secondary": "#0284C7",
            "tertiary": "#B76E14",
            "danger": "#E04848",
            "safe": "#0E9F77",
            "hero_grad": "linear-gradient(135deg, #0C2324 0%, #0A5A4A 52%, #0369A1 100%)",
            "mesh": (
                "radial-gradient(circle at 12% 14%, rgba(45, 212, 191, 0.22), transparent 40%),"
                "radial-gradient(circle at 86% 18%, rgba(56, 189, 248, 0.20), transparent 42%),"
                "radial-gradient(circle at 50% 92%, rgba(129, 140, 248, 0.14), transparent 45%)"
            ),
            "plotly_template": "plotly_white",
            "plotly_text": "#0D1D22",
            "plotly_grid": "rgba(13, 29, 34, 0.08)",
        }
    return {
        "bg": "#050A14",
        "surface": "rgba(15, 25, 43, 0.74)",
        "surface_solid": "#0F192B",
        "sidebar_bg": "rgba(10, 17, 32, 0.92)",
        "border": "rgba(148, 168, 194, 0.20)",
        "text": "#F8FAFC",
        "muted": "#94A8C2",
        "primary": "#34D399",
        "secondary": "#38BDF8",
        "tertiary": "#FBBF24",
        "danger": "#F87171",
        "safe": "#34D399",
        "hero_grad": "linear-gradient(135deg, #081C24 0%, #0D3B3E 50%, #0C2D48 100%)",
        "mesh": (
            "radial-gradient(circle at 10% 12%, rgba(16, 185, 129, 0.20), transparent 40%),"
            "radial-gradient(circle at 88% 15%, rgba(14, 165, 233, 0.19), transparent 42%),"
            "radial-gradient(circle at 52% 94%, rgba(99, 102, 241, 0.15), transparent 44%)"
        ),
        "plotly_template": "plotly_dark",
        "plotly_text": "#F8FAFC",
        "plotly_grid": "rgba(248, 250, 252, 0.09)",
    }


def inject_liquid_glass_css(theme: str = "dark") -> None:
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
            background-image: {p['mesh']};
            background-attachment: fixed;
            color: {p['text']};
        }}

        section[data-testid="stSidebar"] {{
            background: {p['sidebar_bg']} !important;
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-right: 1px solid {p['border']};
        }}

        section[data-testid="stSidebar"] * {{
            color: {p['text']};
        }}

        /* Liquid Glass Hero Vault Card */
        .sp-hero {{
            background: {p['hero_grad']};
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 22px;
            padding: 24px 28px;
            color: #F8FAFC !important;
            box-shadow: 0 18px 42px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.25);
            margin-bottom: 18px;
            position: relative;
            overflow: hidden;
        }}
        .sp-hero * {{ color: #F8FAFC !important; }}
        .sp-hero-sub {{ color: rgba(226, 244, 240, 0.84) !important; font-size: 0.9rem; font-weight: 500; }}
        .sp-hero-amount {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 2.15rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            margin: 6px 0 10px 0;
        }}

        /* Glass Surface Card */
        .sp-card {{
            background: {p['surface']};
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
            border: 1px solid {p['border']};
            border-radius: 18px;
            padding: 18px 20px;
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.10), inset 0 1px 0 rgba(255, 255, 255, 0.12);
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
        .sp-pill-safe {{ background: rgba(16, 185, 129, 0.22); color: #34D399 !important; border: 1px solid rgba(52, 211, 153, 0.45); }}
        .sp-pill-caution {{ background: rgba(245, 158, 11, 0.22); color: #FBBF24 !important; border: 1px solid rgba(251, 191, 36, 0.45); }}
        .sp-pill-over {{ background: rgba(239, 68, 68, 0.22); color: #F87171 !important; border: 1px solid rgba(248, 113, 113, 0.45); }}

        /* Progress Bar */
        .sp-prog-track {{
            width: 100%;
            height: 9px;
            border-radius: 999px;
            background: rgba(148, 163, 184, 0.20);
            overflow: hidden;
            margin-top: 8px;
        }}
        .sp-prog-fill {{
            height: 100%;
            border-radius: 999px;
            transition: width 0.35s ease;
        }}

        /* Tag chip */
        .sp-tag {{
            display: inline-block;
            padding: 2px 9px;
            margin-right: 4px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background: rgba(56, 189, 248, 0.16);
            color: {p['secondary']};
            border: 1px solid rgba(56, 189, 248, 0.35);
        }}

        /* Buttons polish */
        div.stButton > button {{
            border-radius: 12px;
            font-weight: 600;
            border: 1px solid {p['border']};
            transition: transform 0.12s ease, box-shadow 0.15s ease;
        }}
        div.stButton > button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 6px 16px rgba(10, 135, 106, 0.20);
        }}
        div.stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #0A876A 0%, #0284C7 100%);
            color: #FFFFFF !important;
            border: none;
        }}

        /* Auth Container */
        .sp-auth-brand {{
            text-align: center;
            padding: 22px 12px 10px 12px;
        }}
        .sp-auth-logo {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 64px;
            height: 64px;
            border-radius: 20px;
            background: linear-gradient(135deg, #0A876A, #0284C7);
            font-size: 2rem;
            box-shadow: 0 12px 30px rgba(10, 135, 106, 0.38);
            margin-bottom: 10px;
        }}

        /* Hide default Streamlit footer */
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
