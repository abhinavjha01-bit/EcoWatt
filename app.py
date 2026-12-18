"""EcoWatt: AI-based smart electricity consumption optimization & energy-saving platform (PS29).

Multi-page app: a Home page with a horizontal setup bar and feature cards; each feature opens as its
own page (own URL, so it can also be opened in a separate browser tab).
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import art, coach, data, extras, models, optimize, templates, ui
import plotly.io as pio
from core.tariff import PRESETS, Tariff, monthly_bills

st.set_page_config(page_title="EcoWatt: AI energy optimizer", page_icon="⚡", layout="wide",
                   initial_sidebar_state="collapsed")
ui.register_plotly()
GREEN, AMBER, RED, BLUE, GREY = ui.TEAL, ui.SOLAR, ui.PEAK, ui.SKY, ui.GREY
PLOT = dict(height=340)
st.markdown(ui.CSS, unsafe_allow_html=True)

# =============================================================================== settings kept across pages
cfg = st.session_state.setdefault("cfg", dict(profile="Household", city="Pune", source="Demo data", lang="English",
                                              upload=None, upload_name=None, tariffs={}, co2f=0.72, llm={}))
if cfg.get("dark"):
    st.markdown(ui.DARK_CSS, unsafe_allow_html=True)
try:
    st.logo("assets/logo_dark.svg" if cfg.get("dark") else "assets/logo.svg", size="large")
except Exception:
    pass
ui.set_plot_mode(bool(cfg.get("dark")))
WHO = {"Household": "Home", "Commercial (office)": "Office", "Industry (small MSME)": "Factory"}
PROFILE_OF = {v: k for k, v in WHO.items()}


STRIP = [("usage", "Usage"), ("appliances", "Appliances"), ("forecast", "Forecast"), ("waste", "Waste"),
         ("scheduler", "Scheduler"), ("whatif", "What-if"), ("plan", "Plan"),
         ("live", "Live")]


def quick_strip():
    """Removed: the top menu is the only menu now."""
    return
    with st.container(key="qstrip"):
        cols = st.columns(len(STRIP), gap="small")
        for col, (k, label) in zip(cols, STRIP):
            col.page_link(P[k], label=label)


def setup_bar(page_key: str):
    """Quick links, then the horizontal row of main choices, at the top of every page."""
    quick_strip()
    setup_bar_inner()


def setup_bar_inner():
    with st.container(border=True, key="setup_box"):
        c1, c2, c3, c4 = st.columns([1.45, 0.95, 1.5, 1.0], vertical_alignment="bottom")
        with c1:
            who = extras._seg(":material/apartment: I want to check my", ["Home", "Office", "Factory"], WHO[cfg["profile"]], "bar_who")
        city = c2.selectbox(":material/location_on: City", list(data.CITIES), index=list(data.CITIES).index(cfg["city"]), key="bar_city")
        with c3:
            src = extras._seg(":material/database: Using", ["Demo data", "My meter CSV"], cfg["source"], "bar_src")
        langs = list(coach.LANGS)
        lang = c4.selectbox(":material/translate: Language", langs, index=langs.index(cfg["lang"]), key="bar_lang")
        changed = (PROFILE_OF[who], city, src, lang) != (cfg["profile"], cfg["city"], cfg["source"], cfg["lang"])
        cfg.update(profile=PROFILE_OF[who], city=city, source=src, lang=lang)
        if src == "My meter CSV":
            up = st.file_uploader("Upload a CSV with a timestamp column and a kWh column (appliance columns optional)",
                                  type="csv", key="bar_up")
            if up is not None and up.getvalue() != cfg["upload"]:
                cfg["upload"], cfg["upload_name"] = up.getvalue(), up.name
                changed = True
            if cfg["upload"] is None:
                st.info("Upload your CSV above. Not sure of the format? Switch to Demo data, then download its CSV from Settings.")
            else:
                st.caption(f"Using **{cfg['upload_name']}**")
    if changed:
        st.rerun()


def theme(key: str):
    """Apply the page's own colour to buttons, controls and charts."""
    global GREEN
    accent = art.THEMES[key][0]
    GREEN = accent
    ui.TEAL = accent
    pio.templates["ecowatt"].layout.colorway = [accent, ui.SOLAR, ui.PEAK, ui.SKY, ui.GREY, "#7C5CBF", "#2BA889", "#C2410C", "#64748B"]
    st.markdown(art.theme_css(key), unsafe_allow_html=True)


def header(key: str, title: str, what: str, how: str | None = None):
    st.markdown(art.banner(key, title, what, how), unsafe_allow_html=True)


# =============================================================================== data + models
@st.cache_data(show_spinner=False)
def get_demo(profile, city):
    return data.generate(profile, city)


@st.cache_data(show_spinner=False)
def get_upload(bytes_, city):
    return data.load_csv(io.BytesIO(bytes_), city)


@st.cache_resource(show_spinner=False)
def get_models(key, _df):
    s, w = _df["kwh"], _df[["temp_c", "humidity"]]
    bt = models.DemandForecaster().backtest(s, w, test_days=14)
    fc = models.DemandForecaster().fit(s, w)
    future_idx = pd.date_range(s.index[-1] + pd.Timedelta(hours=1), periods=7 * 24, freq="h")
    fw, wsrc = data.fetch_weather(future_idx, key[1])
    return bt, fc.forecast(fw), fw, wsrc


@st.cache_data(show_spinner=False)
def get_anomalies(key, _df):
    return models.group_events(models.detect_anomalies(_df))



def tariff_for(profile):
    return cfg["tariffs"].get(profile) or PRESETS[profile]


profile, city, lang, co2f = cfg["profile"], cfg["city"], cfg["lang"], cfg["co2f"]
tariff = tariff_for(profile)
llm_cfg = cfg["llm"]
events_truth = []
if cfg["source"] == "My meter CSV" and cfg["upload"] is not None:
    df, wsrc_hist = get_upload(cfg["upload"], city)
    key = ("upload", city, hash(cfg["upload"]))
else:
    df, events_truth = get_demo(profile, city)
    wsrc_hist = "climate model"
    key = ("demo", city, profile)

apps = data.appliance_columns(df)
months = monthly_bills(df, tariff)
full_months = months[months["days"] >= 27] if (months["days"] >= 27).any() else months
avg_kwh_month = full_months["kwh"].mean()
avg_bill = full_months["total"].mean()
rate = tariff.avg_rate(avg_kwh_month)
findings = models.waste_findings(df, rate, co2f)
score, score_parts = models.green_score(df, findings)
potential = sum(f["rs_year"] for f in findings)

with st.spinner("Training forecasting model & fetching weather…"):
    bt, fc, fw, wsrc = get_models(key, df)
anoms = get_anomalies(key, df)

ac_col = next((a for a in apps if a in ("Air Conditioner", "HVAC")), None)


# =============================================================================== pages
SEARCH = [
    (("ac", "air con", "cool", "fridge", "refrigerator", "geyser", "fan", "appliance", "tv", "pump"), "appliances"),
    (("bill", "usage", "month", "heatmap", "weather"), "usage"),
    (("forecast", "predict", "next week", "tomorrow"), "forecast"),
    (("waste", "standby", "phantom", "left on", "leak"), "waste"),
    (("schedule", "washing", "when", "time", "ev", "charging"), "scheduler"),
    (("solar", "what if", "change", "led", "thermostat"), "whatif"),
    (("plan", "office", "factory", "industry", "commercial", "payback"), "plan"),
    (("live", "meter", "alert", "sensor"), "live"),
    (("tariff", "setting", "report", "download"), "settings"),
]

TOPICS = [
    ("AC settings", "The right temperature saves the most.", "appliances"),
    ("Fridge health", "Spot a fridge that's using more power.", "waste"),
    ("Geyser timing", "Heat water only when you need it.", "scheduler"),
    ("Phantom load", "Devices that use power while 'off'.", "waste"),
    ("Rooftop solar", "What solar would do to your bill.", "whatif"),
    ("LED lighting", "Half the power for the same light.", "plan"),
    ("Peak-hour tariff", "Why 6-10 PM costs more.", "usage"),
    ("Monthly bill", "Your bill month by month.", "usage"),
    ("Next week", "AI forecast for the next 7 days.", "forecast"),
    ("Office savings", "HVAC, lights and computers.", "plan"),
    ("Factory savings", "Motors, compressors, heating.", "plan"),
]


def page_home():
    theme("home")
    quick_strip()
    with st.container(key="hero_box"):
        st.markdown(templates.html("welcome"), unsafe_allow_html=True)
        _, mid, _ = st.columns([1, 3, 1])
        with mid:
            with st.container(key="hsearch"):
                search_kw = dict(placeholder="Search a topic: AC, solar, standby, washing machine, quiz…",
                                 label_visibility="collapsed")
                try:
                    q = st.text_input("Search", icon=":material/search:", **search_kw)
                except TypeError:   # older Streamlit without the icon option
                    q = st.text_input("Search", **search_kw)
            if q:
                ql = q.lower()
                hit = next((k for words, k in SEARCH if any(w in ql for w in words)), None)
                if hit:
                    st.switch_page(P[hit])
                st.warning("No match. Try a word like AC, bill, solar, waste or quiz.")
            b1, b2 = st.columns(2)
            if b1.button("Check my bill", type="primary", width="stretch", key="hero_bill", icon=":material/receipt_long:"):
                st.switch_page(P["usage"])
            if b2.button("Find wasted power", type="primary", width="stretch", key="hero_waste", icon=":material/bolt:"):
                st.switch_page(P["waste"])

    st.markdown(templates.html("section_title", title="Set up"), unsafe_allow_html=True)
    setup_bar_inner()

    # ---- snapshot
    who = WHO[profile]
    top = findings[0] if findings else None
    typical_day = df["kwh"].groupby(df.index.hour).mean().values
    mults = tariff.multiplier(np.arange(24))
    pct_bill = potential / (avg_bill * 12) * 100
    st.markdown(templates.html("section_title", title="Your energy snapshot"), unsafe_allow_html=True)
    st.markdown(templates.html(
        "hero", who=who, city=city, potential=f"{potential:,.0f}", pct_bill=f"{pct_bill:.0f}",
        leak=(f"<div class='ew-leak'><b>Biggest leak:</b> {top['title'].lower()}</div>" if top else ""),
        verdict=("Efficient" if score >= 75 else "Room to improve" if score >= 55 else "Wasting a lot"),
        verdict_color=(ui.TEAL if score >= 75 else "#93600A" if score >= 55 else ui.PEAK),
        verdict_bg=("#E3F3F1" if score >= 75 else "#FBF0DC" if score >= 55 else "#FBE7E5"),
        score_ring=ui.score_ring(score), solar=ui.SOLAR, peak=ui.PEAK, grey=ui.GREY,
        day_strip=ui.day_strip(typical_day, mults, pd.Timestamp.now().hour),
        avg_bill=f"{avg_bill:,.0f}", kwh_month=f"{avg_kwh_month:,.0f}", fc_kwh=f"{fc['forecast'].sum():,.0f}",
        fc_cost=f"{(fc['forecast'] * tariff.hourly_rate(fc.index, avg_kwh_month)).sum():,.0f}",
        peak_share=f"{score_parts['peak_share'] * 100:.0f}", co2_t=f"{avg_kwh_month * 12 * co2f / 1000:,.1f}"),
        unsafe_allow_html=True)


    # ---- explore topics
    st.markdown(templates.html("section_title", title="Explore"), unsafe_allow_html=True)
    topic_css = "".join(f".stApp .st-key-topic_{i} {{ --tc: {art.THEMES[k][0]}; --tc-soft: {art.THEMES[k][1]}; }}"
                        for i, (_, _, k) in enumerate(TOPICS))
    st.markdown(f"<style>{topic_css}</style>", unsafe_allow_html=True)
    for row in range(0, len(TOPICS), 4):
        cols = st.columns(4, gap="medium")
        for i, (col, (t, d, k)) in enumerate(zip(cols, TOPICS[row:row + 4])):
            with col.container(border=True, key=f"topic_{row + i}"):
                st.markdown(templates.html("topic", title=t, text=d, soft=art.THEMES[k][1], picture=art.picture(k)),
                            unsafe_allow_html=True)
                st.page_link(P[k], label="View more", icon=":material/arrow_forward:")

    # ---- features
    st.markdown(templates.html("section_title", title="Features"), unsafe_allow_html=True)
    nxt = fc["forecast"].sum()
    cards = [
        ("usage", "See my usage", "Bills by month, costly hours, weather effect.", "Beginner", f"₹{avg_bill:,.0f}/month"),
        ("appliances", "Check my appliances", "Click an appliance to see its cost and fixes.", "Beginner", f"Biggest: {df[apps].sum().idxmax() if apps else 'home'}"),
        ("forecast", "Predict next week", "AI forecast of the next 7 days and this month's bill.", "AI model", f"{nxt:,.0f} kWh ahead"),
        ("waste", "Find wasted power", "Things left on, a failing fridge, AC too cold.", "AI model", f"₹{potential:,.0f}/yr found"),
        ("scheduler", "Plan when to run appliances", "Cheapest hours for washing machine, pump, EV.", "Optimizer", "Lower peak"),
        ("whatif", "Try a change", "Sliders for AC, LEDs and solar; see next year's bill.", "Simulator", "Instant result"),
        ("plan", "Make a saving plan", "Tick actions for home, office or factory.", "All levels", "Payback shown"),
    ]
    for row in range(0, len(cards), 3):
        cols = st.columns(3, gap="medium")
        for col, (k, title, desc, level, stat) in zip(cols, cards[row:row + 3]):
            a, soft, deep, _ = art.THEMES[k]
            with col.container(border=True, key=f"card_{k}"):
                st.markdown(templates.html("feature_card", soft=soft, picture=art.picture(k), ink=ui.INK, title=title,
                                           text=desc, level=level, stat=stat), unsafe_allow_html=True)
                if st.button("Explore now", key=f"open_{k}", type="primary", width="stretch"):
                    st.switch_page(P[k])

    # ---- must explore
    st.markdown(templates.html("section_title", title="Must explore"), unsafe_allow_html=True)
    must = [("live", "Live meter", "Watch power use every 2 seconds."), ("settings", "Download report", "Your savings report as a file.")]
    cols = st.columns(4, gap="small")
    for i, (col, (k, t, d)) in enumerate(zip(cols, must)):
        with col.container(border=True, key=f"topic_m{i}"):
            st.markdown(templates.html("topic", title=t, text=d, soft=art.THEMES[k][1], picture=art.picture(k)),
                        unsafe_allow_html=True)
            st.page_link(P[k], label="Open", icon=":material/arrow_forward:")


def page_usage():
    theme("usage")
    setup_bar("usage")
    header("usage", "My usage", "Where your money goes: bill by month, which appliances use the most, and which hours are busiest.",
           "Hover over any bar or block to see exact numbers. Red-dotted hours on the heatmap are the costly peak tariff.")
    c1, c2 = st.columns([3, 2])
    m = months.copy()
    m["label"] = m.index.strftime("%b %y")
    fig = go.Figure(go.Bar(x=m["label"], y=m["total"], marker_color=[GREEN if d >= 27 else GREY for d in m["days"]],
                           text=[f"₹{v:,.0f}" for v in m["total"]], textposition="outside",
                           customdata=m["kwh"], hovertemplate="%{x}<br>₹%{y:,.0f}<br>%{customdata:,.0f} kWh"))
    fig.update_layout(title="Monthly electricity bill", **PLOT, yaxis_title="₹")
    c1.plotly_chart(fig, width="stretch")
    if apps:
        share = df[apps].sum().sort_values(ascending=False)
        fig = px.pie(values=share.values, names=share.index, hole=0.55, title="Where your electricity goes")
        fig.update_layout(**{**PLOT, "legend": dict(orientation="v")})
        c2.plotly_chart(fig, width="stretch")
    else:
        c2.info("Upload appliance-level columns (or use smart plugs) to see the appliance breakdown.")

    c1, c2 = st.columns(2)
    hm = df["kwh"].groupby([df.index.dayofweek, df.index.hour]).mean().unstack()
    hm.index = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    fig = px.imshow(hm, aspect="auto", color_continuous_scale=["#F1F4F7", ui.SOLAR_SOFT, ui.SOLAR, ui.PEAK], labels=dict(x="Hour of day", color="kWh"),
                    title="When you use power (avg kWh per hour)")
    for name, (s0, e0, mlt) in tariff.tod.items():
        if mlt > 1:
            fig.add_vrect(x0=s0 - .5, x1=e0 - .5, line=dict(color=RED, width=2, dash="dot"),
                          annotation_text="peak tariff", annotation_position="top left")
    fig.update_layout(**PLOT)
    c1.plotly_chart(fig, width="stretch")

    sens = models.weather_sensitivity(df)
    d = sens["daily"]
    fig = px.scatter(d, x="temp_c", y="kwh", opacity=0.6, trendline=None, labels=dict(temp_c="Daily mean temp (°C)", kwh="kWh/day"),
                     title=f"Weather impact: +1°C ⇒ +{sens['slope']:.2f} kWh/day on hot days")
    xs = np.linspace(d["temp_c"].median(), d["temp_c"].max(), 20)
    fig.add_trace(go.Scatter(x=xs, y=sens["base"] + sens["slope"] * xs, mode="lines", line=dict(color=RED, width=3), name="cooling trend"))
    fig.update_traces(marker=dict(color=GREEN), selector=dict(mode="markers"))
    fig.update_layout(**PLOT)
    c2.plotly_chart(fig, width="stretch")



def page_appliances():
    theme("appliances")
    setup_bar("appliances")
    extras.render_appliances(profile, rate, co2f)


def page_forecast():
    theme("forecast")
    setup_bar("forecast")
    header("forecast", "Predict next week", "Our AI model learned your pattern and the weather. Here's what it expects for the next 7 days.",
           "The green line is the forecast; the shaded band is the likely range. The orange dotted line is the temperature.")
    c1, c2, c3, c4 = st.columns(4)
    acc = 100 - bt["daily_wape"]
    c1.metric("Daily forecast accuracy", f"{acc:.1f}%", help="100 − WAPE on the last 14 days, never seen in training")
    c2.metric("Hourly error vs naive", f"{bt['model_wape']:.1f}%", f"{bt['naive_wape'] - bt['model_wape']:.1f} pts better than 'same as last week'")
    nxt = fc["forecast"].sum()
    c3.metric("Next 7 days", f"{nxt:,.0f} kWh", f"≈ ₹{(fc['forecast'] * tariff.hourly_rate(fc.index, avg_kwh_month)).sum():,.0f}")
    daily_fc = fc.resample("D").sum()
    c4.metric("Peak day ahead", daily_fc["forecast"].idxmax().strftime("%a %d %b"), f"{daily_fc['forecast'].max():,.1f} kWh", delta_color="off")

    fig = go.Figure()
    hist = df["kwh"].iloc[-7 * 24:]
    fig.add_trace(go.Scatter(x=hist.index, y=hist, name="Actual (last 7 days)", line=dict(color=GREY)))
    fig.add_trace(go.Scatter(x=fc.index, y=fc["high"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=fc.index, y=fc["low"], fill="tonexty", fillcolor="rgba(14,159,110,.18)",
                             line=dict(width=0), name="80% confidence band"))
    fig.add_trace(go.Scatter(x=fc.index, y=fc["forecast"], name="AI forecast", line=dict(color=GREEN, width=2.5)))
    fig.add_trace(go.Scatter(x=fw.index, y=fw["temp_c"], name="Temp forecast (°C)", yaxis="y2", line=dict(color=AMBER, dash="dot")))
    fig.update_layout(title="7-day hourly demand forecast (weather-aware)", **{**PLOT, "height": 420},
                      yaxis=dict(title="kWh"), yaxis2=dict(title="°C", overlaying="y", side="right", showgrid=False))
    st.plotly_chart(fig, width="stretch", config=dict(displayModeBar=False))

    c1, c2 = st.columns(2)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=bt["actual"].index, y=bt["actual"], name="Actual", line=dict(color=GREY)))
    fig.add_trace(go.Scatter(x=bt["pred"].index, y=bt["pred"]["forecast"], name="Predicted", line=dict(color=GREEN)))
    fig.update_layout(title="Backtest: model vs reality (last 14 days, unseen)", **PLOT)
    c1.plotly_chart(fig, width="stretch")
    # month-end projection
    now = df.index[-1]
    mtd = df.loc[df.index >= now.replace(day=1, hour=0), "kwh"].sum()
    days_left = (now + pd.offsets.MonthEnd(0)).day - now.day
    proj_kwh = mtd + daily_fc["forecast"].mean() * days_left
    proj_bill = tariff.slab_energy_cost(proj_kwh) + tariff.fixed_monthly
    with c2:
        st.markdown("#### 📅 This month's bill projection")
        st.metric(f"{now:%B} projected", f"₹{proj_bill:,.0f}", f"{proj_kwh:,.0f} kWh ({mtd:,.0f} used so far)", delta_color="off")
        nxt_slab = next((u for u, _ in tariff.slabs if u > proj_kwh), None)
        prev_slab = max([u for u, _ in tariff.slabs if u <= proj_kwh] or [0])
        if prev_slab and proj_kwh - prev_slab < 60 and profile == "Household":
            st.warning(f"You're projected to cross the **{prev_slab:.0f} kWh slab** by just "
                       f"{proj_kwh - prev_slab:.0f} kWh. Every unit above it costs more. Cutting ~{(proj_kwh - prev_slab) / max(days_left, 1):.1f} kWh/day keeps you below.")
        elif nxt_slab and nxt_slab != float("inf") and nxt_slab - proj_kwh < 40:
            st.warning(f"Only {nxt_slab - proj_kwh:.0f} kWh away from the next price slab ({nxt_slab:.0f} kWh).")
        else:
            st.success("No slab jump expected this month.")
        hot = fw["temp_c"].resample("D").max()
        if hot.max() > 33:
            st.info(f"Heat alert: {hot.idxmax():%a} will reach {hot.max():.0f}°C, so expect higher cooling load. Pre-cool in the afternoon solar hours.")



def page_waste():
    theme("waste")
    setup_bar("waste")
    header("waste", "Find wasted power", "Things left on, appliances going bad and settings that cost more than they should, ranked by rupees.",
           "Read the list on the left first. On the right, pick an unusual event to see exactly when power was wasted.")
    st.markdown(f"### ₹{potential:,.0f} a year is avoidable")
    st.caption(f"{sum(f['kwh_year'] for f in findings):,.0f} kWh and {sum(f['co2_year'] for f in findings):,.0f} kg CO₂ a year, "
               "ranked by how much each fix saves.")
    c1, c2 = st.columns([3, 2])
    with c1:
        for f in findings:
            color = {"Easy": ui.TEAL, "Medium": ui.SOLAR}.get(f["effort"], ui.SKY)
            st.markdown(templates.html("waste_item", color=color, title=f["title"], rupees=f"{f['rs_year']:,.0f}",
                                       detail=f["detail"], effort=f["effort"], fix=f["fix"]), unsafe_allow_html=True)
    with c2:
        st.markdown("#### Unusual events")
        st.caption("Found by an Isolation Forest model: hours far above normal for that time, day and temperature.")
        if anoms.empty:
            st.success("No abnormal events found.")
        else:
            show = anoms.head(8).copy()
            show["when"] = show["start"].dt.strftime("%d %b %H:%M")
            show["lasted"] = show["hours"].astype(str) + " h"
            show["extra ₹"] = (show["excess_kwh"] * rate).round(0)
            st.dataframe(show[["when", "lasted", "culprit", "excess_kwh", "extra ₹"]].rename(columns={"excess_kwh": "extra kWh"}),
                         hide_index=True, width="stretch")
            pick = st.selectbox("Inspect event", show.index, format_func=lambda i: f"{show.loc[i, 'when']} · {show.loc[i, 'culprit']}")
            e = anoms.loc[pick]
            win = df.loc[e["start"] - pd.Timedelta(hours=24): e["end"] + pd.Timedelta(hours=24)]
            typical = df["kwh"].groupby([df.index.hour, df.index.dayofweek >= 5]).median()
            exp = [typical.loc[(t.hour, t.dayofweek >= 5)] for t in win.index]
            fig = go.Figure([go.Scatter(x=win.index, y=exp, name="Normal", line=dict(color=GREY, dash="dot")),
                             go.Scatter(x=win.index, y=win["kwh"], name="Actual", line=dict(color=RED))])
            fig.add_vrect(x0=e["start"], x1=e["end"] + pd.Timedelta(hours=1), fillcolor=RED, opacity=0.1, line_width=0)
            fig.update_layout(**{**PLOT, "height": 260}, title=f"{e['culprit']}: {e['excess_kwh']:.1f} kWh wasted")
            st.plotly_chart(fig, width="stretch", config=dict(displayModeBar=False))
        if events_truth:
            with st.expander("Check against the faults hidden in the demo data"):
                st.caption("Waste events deliberately hidden in the demo data, to show the detector finds them on its own:")
                for ev in events_truth:
                    st.write(f"• {ev['start']:%d %b %H:%M}: {ev['note']}")



def page_scheduler():
    theme("scheduler")
    setup_bar("scheduler")
    header("scheduler", "Plan when to run appliances", "Some appliances can run at any time. EcoWatt moves them to the cheapest, cleanest hours tomorrow.",
           "Edit the table if your appliances are different, move the peak-limit slider, and read the moves at the bottom.")
    jobs_df = pd.DataFrame([j.__dict__ for j in optimize.DEFAULT_JOBS[profile]])
    jobs_df = jobs_df.rename(columns={"name": "Appliance", "power_kw": "kW", "duration_h": "Hours",
                                      "earliest": "Earliest start", "latest_end": "Finish by (24+ = next day)",
                                      "current_start": "You usually start at"})
    c1, c2 = st.columns([3, 1])
    edited = c1.data_editor(jobs_df, num_rows="dynamic", hide_index=True, width="stretch")
    tomorrow = fc.iloc[:24]
    base_load = tomorrow["forecast"].values
    # remove the flexible loads already in the forecast so they aren't counted twice
    flex_cols = [c for c in ("Washing Machine", "EV Charging", "Water Pump") if c in df]
    if flex_cols:
        flex_hour = df[flex_cols].sum(axis=1).groupby(df.index.hour).mean().values
        base_load = np.clip(base_load - flex_hour, 0.05, None)
    hour_order = np.roll(np.arange(24), -tomorrow.index[0].hour)
    base_by_clock = np.zeros(24)
    base_by_clock[hour_order] = base_load
    price = tariff.avg_rate(avg_kwh_month) * tariff.multiplier(np.arange(24))
    carbon = co2f * optimize.CARBON_SHAPE
    max_cap = float(np.ceil(base_by_clock.max() + edited["kW"].sum()))
    cap = c2.slider("Peak limit (kW)", float(np.ceil(base_by_clock.max() + edited["kW"].max())), max_cap,
                    float(np.ceil(base_by_clock.max() + edited["kW"].max() + 0.5)) if max_cap > base_by_clock.max() + edited["kW"].max() + 0.5 else max_cap)
    w = c2.slider("Optimize for", 0.0, 1.0, 0.2, help="0 = cheapest, 1 = lowest CO₂")
    c2.caption("0 = cheapest, 1 = lowest carbon")
    jobs = [optimize.Job(r["Appliance"], float(r["kW"]), int(r["Hours"]), int(r["Earliest start"]),
                         int(r["Finish by (24+ = next day)"]), int(r["You usually start at"]))
            for _, r in edited.dropna().iterrows()]
    if jobs:
        plan = optimize.schedule(jobs, base_by_clock, price, carbon, cap, 1 - w, w)
        before, after = optimize.daily_profiles(jobs, plan, base_by_clock)
        day_saving = plan["saving_rs"].sum()
        runs_per_month = 18 if profile == "Household" else 22
        a, b, c, d = st.columns(4)
        a.metric("Saving per day of use", f"₹{day_saving:,.1f}")
        b.metric("Saving per year", f"₹{day_saving * runs_per_month * 12:,.0f}")
        c.metric("Peak demand", f"{after.max():.1f} kW", f"{after.max() - before.max():+.1f} kW", delta_color="inverse")
        d.metric("CO₂ avoided / year", f"{(plan['current_co2'] - plan['new_co2']).sum() * runs_per_month * 12:,.0f} kg")
        fig = go.Figure()
        hrs = list(range(24))
        fig.add_trace(go.Bar(x=hrs, y=before, name="Before", marker_color=GREY, opacity=0.6))
        fig.add_trace(go.Bar(x=hrs, y=after, name="After AI schedule", marker_color=GREEN))
        fig.add_trace(go.Scatter(x=hrs, y=price, name="Tariff ₹/kWh", yaxis="y2", line=dict(color=RED, shape="hv")))
        fig.add_hline(y=cap, line=dict(color=AMBER, dash="dash"), annotation_text="peak limit")
        fig.update_layout(barmode="overlay", title="Tomorrow's load profile", **{**PLOT, "height": 380},
                          xaxis=dict(title="Hour", dtick=2), yaxis=dict(title="kW"),
                          yaxis2=dict(title="₹/kWh", overlaying="y", side="right", showgrid=False))
        st.plotly_chart(fig, width="stretch", config=dict(displayModeBar=False))
        p = plan.copy()
        p["Move"] = p.apply(lambda r: f"{int(r.current_start):02d}:00 → **{int(r.new_start):02d}:00**", axis=1)
        p["Saving"] = p["saving_rs"].map(lambda v: f"₹{v:,.1f}")
        st.markdown("".join(templates.html("schedule_move", job=r.job, old=f"{int(r.current_start):02d}",
                                           new=f"{int(r.new_start):02d}", saving=f"{r.saving_rs:,.1f}")
                            for r in p.itertuples()), unsafe_allow_html=True)



def page_whatif():
    theme("whatif")
    setup_bar("whatif")
    header("whatif", "Try a change", "Move a slider and EcoWatt re-runs the last 12 months hour by hour to show your new bill.",
           "Start with the AC temperature, then add LEDs or solar and watch the bill and CO₂ fall.")
    c1, c2 = st.columns([1, 2])
    with c1:
        sp = st.slider("AC / HVAC thermostat (°C)", 18, 28, 22, disabled=ac_col is None)
        led = st.slider("Switch lighting to LED (%)", 0, 100, 0) / 100
        sb = st.slider("Cut standby load with smart plugs (%)", 0, 100, 0) / 100
        sh = st.slider("Shift flexible loads out of peak (%)", 0, 100, 0) / 100
        default_solar = {"Household": 0.0, "Commercial (office)": 0.0, "Industry (small MSME)": 0.0}[profile]
        solar_max = {"Household": 10.0, "Commercial (office)": 60.0, "Industry (small MSME)": 200.0}[profile]
        sol = st.slider("Rooftop solar (kWp)", 0.0, solar_max, default_solar, 0.5)
        cost_kw = st.number_input("Solar cost ₹/kWp (after any subsidy)", value=50000, step=5000)
    scn = optimize.what_if(df, tariff, co2f, ac_setpoint=sp, led_share=led, standby_cut=sb, shift_share=sh,
                           solar_kw=sol, ac_col=ac_col)
    res = optimize.scenario_summary(df, scn, tariff, co2f)
    saving = res["bill_before"] - res["bill_after"]
    with c2:
        a, b, c = st.columns(3)
        a.metric("Yearly bill", f"₹{res['bill_after']:,.0f}", f"-₹{saving:,.0f}", delta_color="inverse")
        b.metric("Energy from grid", f"{res['kwh_after']:,.0f} kWh", f"{res['kwh_after'] - res['kwh_before']:+,.0f}", delta_color="inverse")
        c.metric("CO₂", f"{res['co2_after'] / 1000:,.2f} t", f"{(res['co2_after'] - res['co2_before']) / 1000:+.2f} t", delta_color="inverse")
        mb, ma = res["monthly_before"], res["monthly_after"]
        fig = go.Figure([go.Bar(x=mb.index.strftime("%b"), y=mb.values, name="Today", marker_color=GREY),
                         go.Bar(x=ma.index.strftime("%b"), y=ma.values, name="With changes", marker_color=GREEN)])
        fig.update_layout(title="Monthly bill: today vs. with your changes", barmode="group", **PLOT)
        st.plotly_chart(fig, width="stretch", config=dict(displayModeBar=False))
        if sol > 0:
            solar_saving = saving - (optimize.scenario_summary(df, optimize.what_if(
                df, tariff, co2f, ac_setpoint=sp, led_share=led, standby_cut=sb, shift_share=sh, ac_col=ac_col),
                tariff, co2f)["bill_before"] - optimize.scenario_summary(df, optimize.what_if(
                    df, tariff, co2f, ac_setpoint=sp, led_share=led, standby_cut=sb, shift_share=sh, ac_col=ac_col),
                    tariff, co2f)["bill_after"])
            payback = sol * cost_kw / max(solar_saving, 1)
            st.info(f"{sol:g} kWp solar ≈ ₹{sol * cost_kw:,.0f} investment, saves ≈ ₹{solar_saving:,.0f}/yr → "
                    f"**payback ≈ {payback:.1f} years**, then ~20 more years of near-free power.")
        trees = (res["co2_before"] - res["co2_after"]) / 21
        if trees > 0:
            st.success(f"That's equal to planting about **{trees:,.0f} trees** every year.")



def page_plan():
    theme("plan")
    setup_bar("plan")
    extras.render_sectors(profile, avg_bill, co2f)


def page_learn():
    theme("learn")
    setup_bar("learn")
    extras.render_learn(tariff, co2f)


def page_ask():
    theme("ask")
    setup_bar("ask")
    header("ask", "Ask EcoWatt", "Ask a question in English, Hindi or Marathi. Answers use your own numbers.",
           "Tap a ready-made question or type your own at the bottom. Change the language in the bar above.")
    stats = dict(
        bill=avg_bill, kwh=avg_kwh_month,
        top_app=(df[apps].sum().idxmax() if apps else "base load"),
        top_share=(df[apps].sum().max() / df["kwh"].sum() * 100 if apps else 0),
        peak_month=months["total"].idxmax().strftime("%B %Y"),
        cheap=", ".join(f"{s:02d}:00-{e:02d}:00" for s, e, m in tariff.tod.values() if m < 1) or "night",
        peak=", ".join(f"{s:02d}:00-{e:02d}:00" for s, e, m in tariff.tod.values() if m > 1) or "evening",
        gap=(max([m for *_, m in tariff.tod.values()] + [1]) / min([m for *_, m in tariff.tod.values()] + [1]) - 1) * 100,
        ac_rs=(df[ac_col].sum() * 365 / max((df.index[-1] - df.index[0]).days, 1) * (1 - 0.94 ** 3) * rate) if ac_col else 0,
        kw={"Household": 3, "Commercial (office)": 30, "Industry (small MSME)": 100}[profile],
        fc=fc["forecast"].sum(), fc_rs=(fc["forecast"] * rate).sum(), fc_day=fc.resample("D").sum()["forecast"].idxmax().strftime("%A %d %b"),
        green_score=score, savings_found_rs_year=round(potential), consumer_type=profile, city=city,
        weather_slope_kwh_per_degC=round(models.weather_sensitivity(df)["slope"], 2),
        findings=findings,
    )
    stats["gen"] = optimize.solar_profile_kwh_per_kw(df.index).sum() * 365 / max((df.index[-1] - df.index[0]).days, 1) * stats["kw"]
    stats["pct"] = stats["gen"] / (avg_kwh_month * 12) * 100
    if "chat" not in st.session_state:
        st.session_state.chat = []
    qs = {"English": ["Why is my bill so high?", "How can I save money?", "When should I run my washing machine?",
                      "What AC temperature should I use?", "Is rooftop solar worth it?", "What will next week look like?"],
          "हिंदी (Hindi)": ["मेरा बिल ज़्यादा क्यों है?", "बचत कैसे करूँ?", "वॉशिंग मशीन कब चलाऊँ? समय", "AC तापमान कितना रखूँ?",
                            "क्या सोलर लगाना चाहिए?", "अगले हफ़्ते का अनुमान?"],
          "मराठी (Marathi)": ["माझे बिल जास्त का आहे?", "पैसे कसे वाचवू?", "वॉशिंग मशीन कधी चालवू?", "AC तापमान किती ठेवू?",
                              "सोलर लावावा का?", "पुढील आठवड्याचा अंदाज?"]}[lang]
    cols = st.columns(3)
    clicked = None
    for i, q in enumerate(qs):
        if cols[i % 3].button(q, key=f"q{i}", width="stretch"):
            clicked = q
    for msg in st.session_state.chat:
        st.chat_message(msg["role"], avatar="⚡" if msg["role"] == "assistant" else None).markdown(msg["content"])
    q = st.chat_input("Ask anything about your electricity…") or clicked
    if q:
        st.chat_message("user").markdown(q)
        ans = coach.ask_llm(q, stats, lang, st.session_state.chat, llm_cfg) or coach.offline_answer(q, stats, lang)
        st.chat_message("assistant", avatar="⚡").markdown(ans)
        st.session_state.chat += [{"role": "user", "content": q}, {"role": "assistant", "content": ans}]



def page_live():
    theme("live")
    setup_bar("live")
    header("live", "Live meter", "Watch your power use update every 2 seconds, with an alert if something is left on.",
           "Turn on the stream, then switch on 'Simulate: appliance left ON' to see the alert.")
    c1, c2 = st.columns([1, 3])
    run = c1.toggle("Start live stream", value=False)
    inject = c1.toggle("Simulate: appliance left ON", value=False)
    alert_kw = c1.number_input("Alert above (kW)", value=float(round(df["kwh"].quantile(0.97), 1)), step=0.1)
    c1.caption("Connect an ESP32 + PZEM-004T sensor to replace the simulated reading.")
    st.session_state.setdefault("live", [])
    typical = df["kwh"].groupby(df.index.hour).mean()

    def read_meter():
        now = pd.Timestamp.now()
        return now, typical.iloc[now.hour] * np.random.uniform(0.85, 1.15) + (1.6 if inject else 0)

    with c2:
        @st.fragment(run_every="2s" if run else None)
        def live_panel():
            if run:
                st.session_state.live.append(read_meter())
                st.session_state.live = st.session_state.live[-90:]
            L = pd.DataFrame(st.session_state.live, columns=["t", "kw"])
            if L.empty:
                st.info("Turn on the live stream to start.")
                return
            a, b, c = st.columns(3)
            cur = L["kw"].iloc[-1]
            a.metric("Now", f"{cur * 1000:,.0f} W")
            b.metric("Cost per hour at this rate", f"₹{cur * tariff.hourly_rate(pd.DatetimeIndex([L['t'].iloc[-1]]), avg_kwh_month)[0]:.2f}")
            c.metric("Normal for this hour", f"{typical.iloc[pd.Timestamp.now().hour] * 1000:,.0f} W")
            if cur > alert_kw:
                st.error(f"Usage {cur:.2f} kW is above your {alert_kw:.1f} kW limit. Something may have been left on.")
            fig = go.Figure(go.Scatter(x=L["t"], y=L["kw"], mode="lines+markers", line=dict(color=GREEN)))
            fig.add_hline(y=alert_kw, line=dict(color=RED, dash="dash"))
            fig.update_layout(height=300, yaxis_title="kW")
            st.plotly_chart(fig, width="stretch", config=dict(displayModeBar=False), key=f"live{len(L)}")

        live_panel()


def page_settings():
    theme("settings")
    quick_strip()
    header("settings", "Settings", "Choose light or dark mode, read about EcoWatt, and see how to use each page.")

    st.markdown("#### Appearance")
    mode = extras._seg("Mode", ["Light", "Dark"], "Dark" if cfg.get("dark") else "Light", "mode_pick")
    if (mode == "Dark") != bool(cfg.get("dark")):
        cfg["dark"] = mode == "Dark"
        st.rerun()

    st.markdown("#### About EcoWatt")
    st.markdown("""
EcoWatt is an AI-based platform that helps homes, offices and factories understand and cut their electricity use.
It was built for **PS29: AI-Based Smart Electricity Consumption Optimization and Energy Saving Platform**.

**What it does**
- Reads 12 months of electricity data, appliance use, local weather and the electricity tariff.
- Predicts the next 7 days of demand with a machine-learning model (gradient boosting) that also uses the weather forecast.
- Finds wasted power: things left on, standby load, a fridge losing efficiency, AC set too cold.
- Moves flexible appliances to cheaper, cleaner hours, and shows the saving in ₹, units and CO₂.

**Built with** Python, scikit-learn, Streamlit, Plotly and Open-Meteo weather data.

**Please note:** demo data is simulated for a typical home, office or factory. Tariffs, savings and CO₂ figures are estimates.
Check your electricity board's current tariff before acting on exact amounts.
""")

    st.markdown("#### User manual")
    manual = [
        ("Getting started", "1. Run `streamlit run app.py` and open the address it shows (usually http://localhost:8501).\n"
                            "2. On Home, use **Set up** to choose Home, Office or Factory, your city, and Demo data or your own CSV.\n"
                            "3. Open any page from the menu at the top. Your choices stay the same on every page."),
        ("Using your own data", "Choose **My meter CSV** in Set up and upload a CSV with a timestamp column and a kWh column. "
                                "Columns for each appliance are optional; with them you also get the appliance breakdown."),
        ("Home", "Shows how much you could save, your efficiency score and your typical day against the tariff. "
                 "Type a topic in the search box (AC, solar, standby…) to jump to the right page."),
        ("My usage", "Monthly bills, which appliances use the most, which hours are busiest, and how temperature changes your use. "
                     "Hover over charts to see exact numbers."),
        ("Appliances", "Click a bar or a name to open an appliance. Change its watts, hours and star rating, and tick saving tips to see the saving."),
        ("Forecast", "The AI forecast for the next 7 days with a likely range, this month's projected bill and a warning if you're near a price slab."),
        ("Waste", "Avoidable costs ranked by rupees, with the fix for each. On the right, pick an unusual event to see when it happened."),
        ("Scheduler", "Edit the appliance table, set a peak limit, and choose cheapest or lowest-carbon. The list at the bottom shows when to run each appliance."),
        ("What-if", "Move the sliders (AC temperature, LEDs, standby, load shifting, solar) to see next year's bill and solar payback."),
        ("Saving plan", "Tick the actions you'll take. The new bill, yearly saving, payback and a chart update. Download the plan at the bottom."),
        ("Live", "Turn on the stream to watch power use every 2 seconds. Turn on 'Simulate: appliance left ON' to see the alert."),
        ("Settings", "Switch between light and dark mode, and read this manual."),
    ]
    for title, body in manual:
        with st.expander(title):
            st.markdown(body)
    st.download_button("Download user manual", "EcoWatt user manual\n\n" + "\n\n".join(f"{t}\n{b}" for t, b in manual),
                       "ecowatt_user_manual.txt")


# =============================================================================== navigation
P = dict(
    home=st.Page(page_home, icon=":material/home:", title="Home", default=True, url_path="home"),
    usage=st.Page(page_usage, icon=":material/bar_chart:", title="My usage", url_path="usage"),
    appliances=st.Page(page_appliances, icon=":material/power:", title="Appliances", url_path="appliances"),
    forecast=st.Page(page_forecast, icon=":material/trending_up:", title="Forecast", url_path="forecast"),
    waste=st.Page(page_waste, icon=":material/report:", title="Waste", url_path="waste"),
    scheduler=st.Page(page_scheduler, icon=":material/schedule:", title="Scheduler", url_path="scheduler"),
    whatif=st.Page(page_whatif, icon=":material/tune:", title="What-if", url_path="what-if"),
    plan=st.Page(page_plan, icon=":material/checklist:", title="Saving plan", url_path="saving-plan"),
    ask=st.Page(page_ask, icon=":material/chat:", title="Ask", url_path="ask"),
    live=st.Page(page_live, icon=":material/speed:", title="Live", url_path="live"),
    settings=st.Page(page_settings, icon=":material/settings:", title="Settings", url_path="settings"),
)
GROUPS = {"": [P["home"]], "Analyse": [P["usage"], P["appliances"], P["forecast"], P["waste"]],
          "Save money": [P["scheduler"], P["whatif"], P["plan"]], "Ask": [P["ask"]],
          "Tools": [P["live"], P["settings"]]}
try:
    nav = st.navigation(GROUPS, position="top")
except TypeError:   # Streamlit older than 1.46: falls back to sidebar menu
    nav = st.navigation(list(P.values()))
nav.run()

with st.container(key="footer"):
    st.markdown(templates.html("footer_brand"), unsafe_allow_html=True)
    f1, f2, f3, f4 = st.columns(4)
    f1.markdown("**Analyse**")
    for k in ("usage", "appliances", "forecast", "waste"):
        f1.page_link(P[k])
    f2.markdown("**Save money**")
    for k in ("scheduler", "whatif", "plan"):
        f2.page_link(P[k])
    f4.markdown("**Tools**")
    for k in ("live", "settings"):
        f4.page_link(P[k])
    st.caption("© 2026 EcoWatt. Built with Python, scikit-learn, Streamlit, Plotly and Open-Meteo.")
