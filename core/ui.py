"""EcoWatt visual system: colour tokens, chart template, the score ring and the 24-hour tariff strip.

The CSS itself lives in assets/styles/ (main.css, dark.css, theme.css).

Design idea: the product lives between two things every Indian user already knows,
the electricity bill and the clock. The signature element is a 24-hour strip that
lays the household's typical load over the day's tariff bands (solar-hour amber,
evening-peak coral), so the core insight is visible before anything is read.
"""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

from . import templates

# ------------------------------------------------------------------ tokens
INK = "#102A43"        # text, headings
SLATE = "#52667A"      # secondary text
MIST = "#E3EAF0"       # borders, gridlines
PAPER = "#FFFFFF"      # page
BRAND = "#2E8A4C"      # EcoWatt green (chrome, links, primary buttons)
BRAND_DEEP = "#1F6B37"
BRAND_SOFT = "#E8F4EC"
TEAL = "#0F766E"       # primary / "after" / good
TEAL_SOFT = "#CCE7E4"
SOLAR = "#E9A100"      # cheap solar hours
SOLAR_SOFT = "#FCEFC7"
PEAK = "#D94A3D"       # peak tariff / waste
PEAK_SOFT = "#F8DAD6"
SKY = "#3B82C4"        # weather / temperature
GREY = "#A3B1BF"       # "before" / baseline

FONT_HEAD = "Nunito"
FONT_BODY = "Nunito"

# Global stylesheet: assets/styles/main.css
CSS = templates.css("main")


def register_plotly():
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family=f"{FONT_BODY}, sans-serif", color=INK, size=15),
        title=dict(font=dict(family=f"{FONT_HEAD}, sans-serif", size=18, color=INK), x=0.01, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        colorway=[TEAL, SOLAR, PEAK, SKY, GREY, "#7C5CBF", "#2BA889", "#C2410C", "#64748B", "#0EA5E9", "#A16207"],
        xaxis=dict(gridcolor=MIST, linecolor=MIST, zeroline=False, tickfont=dict(color=SLATE)),
        yaxis=dict(gridcolor=MIST, linecolor=MIST, zeroline=False, tickfont=dict(color=SLATE)),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=MIST, font=dict(color=INK, family=FONT_BODY)),
        legend=dict(orientation="h", y=-0.18, font=dict(color=SLATE)),
        margin=dict(l=12, r=12, t=48, b=12),
    )
    pio.templates["ecowatt"] = t
    pio.templates.default = "ecowatt"


def score_ring(score: int) -> str:
    r, c = 52, 2 * 3.14159 * 52
    col = TEAL if score >= 75 else SOLAR if score >= 55 else PEAK
    verdict = "Efficient" if score >= 75 else "Room to improve" if score >= 55 else "Wasting a lot"
    return templates.svg("score_ring", score=score, verdict=verdict, r=r, track=MIST, color=col,
                         dash=f"{c * score / 100:.1f} {c:.1f}", ink=INK, slate=SLATE)


def day_strip(load_by_hour, multipliers, now_hour: int) -> str:
    """24-hour strip: tariff bands behind, typical load bars in front, 'now' marker."""
    W, H, top, base = 960, 150, 14, 118
    cw = W / 24
    mx = max(max(load_by_hour), 1e-6)
    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" preserveAspectRatio="none" role="img" '
             f'aria-label="Typical load for each hour of the day shown over the tariff bands" style="display:block">']
    for hr in range(24):
        m = multipliers[hr]
        bg = SOLAR_SOFT if m < 1 else PEAK_SOFT if m > 1 else "#F1F4F7"
        parts.append(f'<rect x="{hr * cw:.1f}" y="{top}" width="{cw + .5:.1f}" height="{base - top}" fill="{bg}"/>')
    for hr in range(24):
        m = multipliers[hr]
        col = SOLAR if m < 1 else PEAK if m > 1 else GREY
        hgt = (base - top - 10) * load_by_hour[hr] / mx
        parts.append(f'<rect x="{hr * cw + cw * .2:.1f}" y="{base - hgt:.1f}" width="{cw * .6:.1f}" height="{hgt:.1f}" rx="3" fill="{col}"/>')
    for hr in range(0, 24, 3):
        lab = "12 am" if hr == 0 else "12 pm" if hr == 12 else f"{hr % 12} {'am' if hr < 12 else 'pm'}"
        parts.append(f'<text x="{hr * cw + 2:.1f}" y="{base + 20}" font-family="{FONT_BODY}, system-ui, sans-serif" font-size="13" fill="{SLATE}">{lab}</text>')
    x = (now_hour + .5) * cw
    parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="4" y2="{base + 4}" stroke="{INK}" stroke-width="2"/>'
                 f'<circle cx="{x:.1f}" cy="6" r="4" fill="{INK}"/>'
                 f'<text x="{x + 8:.1f}" y="10" font-family="{FONT_BODY}, system-ui, sans-serif" font-size="12" font-weight="600" fill="{INK}">now</text>')
    parts.append("</svg>")
    return "".join(parts)


# ------------------------------------------------------------------ dark mode
D_BG, D_SURF, D_LINE, D_TEXT, D_MUTED = "#0E1621", "#172330", "#2B3B4B", "#E7EEF5", "#A9B8C6"

# Dark-mode stylesheet: assets/styles/dark.css
DARK_CSS = templates.css("dark")


def set_plot_mode(dark: bool):
    """Chart text and gridlines readable in both modes."""
    t = pio.templates["ecowatt"].layout
    text, muted, grid = (D_TEXT, D_MUTED, D_LINE) if dark else (INK, SLATE, MIST)
    t.font.color = text
    t.title.font.color = text
    for ax in (t.xaxis, t.yaxis):
        ax.gridcolor = grid
        ax.linecolor = grid
        ax.tickfont.color = muted
    t.legend.font.color = muted
    t.hoverlabel.bgcolor = D_SURF if dark else "#FFFFFF"
    t.hoverlabel.font.color = text
