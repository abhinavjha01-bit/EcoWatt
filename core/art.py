"""Per-page colour themes, illustrations and page banners.

Each page has its own colour. The drawings are SVG files in assets/illustrations/,
and the banner HTML is in templates/banner.html.
"""
from __future__ import annotations

from . import templates


# page key: (accent, soft tint, deep shade, display name)
THEMES = {
    "home":       ("#2E8A4C", "#E8F4EC", "#1F6B37", "Home"),
    "usage":      ("#2563A8", "#E4EEF9", "#1A4A80", "My usage"),
    "appliances": ("#6D4BC3", "#EEE9FA", "#523494", "Appliances"),
    "forecast":   ("#1D86A6", "#E2F2F7", "#14637B", "Forecast"),
    "waste":      ("#D2453A", "#FBE7E5", "#A3322A", "Waste"),
    "scheduler":  ("#C27C0E", "#FBF0DC", "#93600A", "Scheduler"),
    "whatif":     ("#0F8A6E", "#E1F4EE", "#0B6852", "What-if"),
    "plan":       ("#3F8A2E", "#E8F3E3", "#2F6A22", "Saving plan"),
    "learn":      ("#E0702A", "#FCEBDD", "#B0551E", "Learn"),
    "ask":        ("#B0447B", "#F8E6EF", "#86325D", "Ask"),
    "live":       ("#0E7490", "#E0F1F6", "#0A5870", "Live"),
    "settings":   ("#52667A", "#EDF1F5", "#3B4B5B", "Settings"),
}


# which illustration file each page uses (assets/illustrations/<name>.svg)
ART = dict(usage="usage", appliances="appliances", forecast="forecast", waste="waste", scheduler="scheduler",
           whatif="whatif", plan="plan", learn="learn", ask="ask", live="live", settings="settings", home="usage")


def picture(key: str) -> str:
    a, s, d, _ = THEMES[key]
    return templates.svg(ART[key], a=a, s=s, d=d)


def banner(key: str, title: str, what: str, how: str | None = None) -> str:
    """Coloured page header: templates/banner.html."""
    a, s, d, _ = THEMES[key]
    how_html = templates.html("banner_how", how=how) if how else ""
    return templates.html("banner", soft=s, deep=d, title=title, what=what, how=how_html, picture=picture(key))


def theme_css(key: str) -> str:
    """Sets the page colour variables; the rules that use them are in assets/styles/theme.css."""
    a, s, d, _ = THEMES[key]
    return (f"<style>:root {{ --accent: {a}; --accent-soft: {s}; --accent-deep: {d}; }}</style>"
            + templates.css("theme"))
