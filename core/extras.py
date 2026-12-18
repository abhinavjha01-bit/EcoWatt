"""Interactive sections: appliance explorer, sector saving planner, and the student Learn zone."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import art, ui
from .knowledge import APPLIANCES, CHALLENGE, MEASURES, QUIZ, ROOM_DEVICES

NOBAR = dict(displayModeBar=False)
SECTOR_OF = {"Household": "Home", "Commercial (office)": "Office", "Industry (small MSME)": "Factory"}
TYPICAL_BILL = {"Home": 3000, "Office": 120000, "Factory": 350000}
TYPICAL_RATE = {"Home": 8.0, "Office": 12.0, "Factory": 9.0}


def _ss(key, default):
    if key not in st.session_state:
        st.session_state[key] = default
    return st.session_state[key]


def _seg(label, options, default, key):
    """segmented_control on new Streamlit, radio on older versions. Never returns None."""
    if hasattr(st, "segmented_control"):
        v = st.segmented_control(label, options, default=default, key=key)
    else:
        v = st.radio(label, options, index=options.index(default), horizontal=True, key=key)
    return v or default


# =================================================================================== appliances
def _app_state(sector, name):
    icon, w, h, sb, tips, up, up_share = APPLIANCES[sector][name]
    return _ss(f"app::{sector}::{name}", dict(w=w, h=h, qty=1, stars=3, tips=[False] * len(tips), upgrade=False))


def _app_kwh_month(sector, name, s, with_savings=True):
    icon, w, h, sb, tips, up, up_share = APPLIANCES[sector][name]
    star_factor = 1 - 0.07 * (s["stars"] - 3)
    kwh = (s["w"] * s["h"] + sb * max(24 - s["h"], 0)) * 30 / 1000 * s["qty"] * star_factor
    if with_savings:
        for on, (_, share) in zip(s["tips"], tips):
            if on:
                kwh *= 1 - share
        if s["upgrade"]:
            kwh *= 1 - up_share
    return kwh


def render_appliances(profile: str, rate_home: float, co2f: float):
    st.markdown(art.banner("appliances", "Check my appliances", "Which appliances cost you the most, and what you'd save by "
                           "using each one differently.", "click a bar or a name to open that appliance, then change its hours "
                           "or stars and tick the saving tips."), unsafe_allow_html=True)
    sector = SECTOR_OF[profile]
    st.caption(f"Showing typical {sector.lower()} appliances. Switch Home / Office / Factory in the bar above.")
    rate = rate_home if sector == SECTOR_OF[profile] else TYPICAL_RATE[sector]

    names = list(APPLIANCES[sector])
    rows = []
    for n in names:
        s = _app_state(sector, n)
        base = _app_kwh_month(sector, n, s, with_savings=False)
        now = _app_kwh_month(sector, n, s)
        rows.append(dict(name=n, icon=APPLIANCES[sector][n][0], kwh=base, kwh_after=now, rs=base * rate))
    t = pd.DataFrame(rows).sort_values("kwh")
    total = t["kwh"].sum()

    sel_key = f"sel::{sector}"
    _ss(sel_key, t.iloc[-1]["name"])
    c1, c2 = st.columns([5, 4], gap="large")
    with c1:
        fig = go.Figure()
        fig.add_trace(go.Bar(y=[r.name for r in t.itertuples()], x=t["rs"], orientation="h",
                             marker_color=[ui.PEAK if r.name == st.session_state[sel_key] else ui.TEAL for r in t.itertuples()],
                             text=[f"₹{v:,.0f}" for v in t["rs"]], textposition="outside", cliponaxis=False,
                             customdata=np.stack([t["kwh"], t["kwh"] / total * 100], axis=1),
                             hovertemplate="%{y}<br>₹%{x:,.0f} a month<br>%{customdata[0]:,.0f} units (%{customdata[1]:.0f}%)<extra></extra>"))
        fig.update_layout(height=60 + 42 * len(t), title="Cost per month (click a bar)", xaxis_title="₹ per month",
                          margin=dict(l=10, r=60, t=48, b=10), showlegend=False)
        ev = st.plotly_chart(fig, width="stretch", config=NOBAR, on_select="rerun", selection_mode="points", key=f"bar_{sector}")
        try:
            pts = ev.selection.points if ev else []
            if pts:
                label = pts[0]["y"]
                clicked = label
                if clicked != st.session_state[sel_key]:
                    st.session_state[sel_key] = clicked
                    st.rerun()
        except Exception:
            pass
        if hasattr(st, "pills"):
            pick = st.pills("Or pick one", names, default=st.session_state[sel_key], key=f"pill_{sector}_{st.session_state[sel_key]}")
            if pick and pick != st.session_state[sel_key]:
                st.session_state[sel_key] = pick
                st.rerun()

    name = st.session_state[sel_key]
    icon, w0, h0, sb, tips, up, up_share = APPLIANCES[sector][name]
    s = _app_state(sector, name)
    with c2:
        st.markdown(f"<h3 style='color:{art.THEMES['appliances'][2]};margin-top:0'>{name}</h3>", unsafe_allow_html=True)
        a, b = st.columns(2)
        s["w"] = a.number_input("Power (watts)", 1, 500000, int(s["w"]), step=max(int(w0 * .1), 1), key=f"w::{sector}::{name}")
        s["qty"] = b.number_input("How many", 1, 500, int(s["qty"]), key=f"q::{sector}::{name}")
        s["h"] = st.slider("Hours used per day", 0.0, 24.0, float(s["h"]), 0.5, key=f"h::{sector}::{name}")
        s["stars"] = st.select_slider("BEE star rating", [1, 2, 3, 4, 5], value=s["stars"], key=f"s::{sector}::{name}",
                                      format_func=lambda v: "★" * v)
        base = _app_kwh_month(sector, name, s, with_savings=False)
        st.markdown("**Saving tips: tick what you'll do**")
        for i, (tip, share) in enumerate(tips):
            s["tips"][i] = st.checkbox(f"{tip}" + (f"  (saves ~{share * 100:.0f}%)" if share else "  (cheaper hours)"),
                                       value=s["tips"][i], key=f"t::{sector}::{name}::{i}")
        s["upgrade"] = st.toggle(f"Upgrade to: {up} (~{up_share * 100:.0f}% less)", value=s["upgrade"], key=f"u::{sector}::{name}")
        after = _app_kwh_month(sector, name, s)
        save_y = (base - after) * 12 * rate
        m1, m2, m3 = st.columns(3)
        m1.metric("Units a month", f"{base:,.0f}", f"{after - base:+,.0f}" if after < base else None, delta_color="inverse")
        m2.metric("Cost a month", f"₹{base * rate:,.0f}", f"-₹{(base - after) * rate:,.0f}" if after < base else None, delta_color="inverse")
        m3.metric("Share of total", f"{base / total * 100:.0f}%")
        if save_y > 0:
            st.success(f"You'd save **₹{save_y:,.0f} a year** and **{(base - after) * 12 * co2f:,.0f} kg CO₂** on this appliance.")
        if sb:
            st.caption(f"Standby draw when 'off': {sb} W, which is {sb * (24 - s['h']) * 365 / 1000 * s['qty']:,.0f} units a year.")

    tot_after = sum(_app_kwh_month(sector, n, _app_state(sector, n)) for n in names)
    st.markdown(f"**All {sector.lower()} appliances:** {total:,.0f} units/month (₹{total * rate:,.0f}). "
                f"With your ticked changes: {tot_after:,.0f} units (₹{tot_after * rate:,.0f}), "
                f"saving **₹{(total - tot_after) * rate * 12:,.0f} a year**.")


# =================================================================================== sector planner
def render_sectors(profile: str, avg_bill: float, co2f: float):
    st.markdown(art.banner("plan", "Make a saving plan", "Pick the actions you'll take and see your new bill, yearly saving "
                           "and payback.", "tick actions on the left; the numbers and chart on the right update. Switch "
                           "Home / Office / Factory in the bar above."), unsafe_allow_html=True)
    sector = SECTOR_OF[profile]
    c0, c00 = st.columns([2, 3])
    with c0:
        st.markdown(f"**Plan for: {sector}**")
    default_bill = avg_bill if sector == SECTOR_OF[profile] else TYPICAL_BILL[sector]
    bill = c00.number_input("Monthly electricity bill (₹)", 100, 50_000_000, int(default_bill), step=500, key=f"bill_{sector}")
    effort_filter = st.multiselect("Show", ["Free", "Low cost", "Investment"], ["Free", "Low cost", "Investment"], key=f"eff_{sector}")

    remaining, invest, picked = 1.0, 0, []
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        for i, (name, why, share, cost, effort) in enumerate(MEASURES[sector]):
            if effort not in effort_filter:
                continue
            col = {"Free": ui.TEAL, "Low cost": ui.SOLAR, "Investment": ui.SKY}[effort]
            k1, k2 = st.columns([6, 2])
            on = k1.checkbox(f"**{name}**", key=f"m::{sector}::{i}")
            k1.caption(why)
            k2.markdown(f"<div style='text-align:right;color:{col};font-weight:700'>{effort}</div>"
                        f"<div style='text-align:right;color:{ui.SLATE};font-size:.85rem'>~{share * 100:.0f}% of bill"
                        f"{'' if not cost else f'<br>₹{cost:,.0f} to do'}</div>", unsafe_allow_html=True)
            if on:
                saved = bill * remaining * share
                remaining *= 1 - share
                invest += cost
                picked.append((name, saved, cost))
    with c2:
        new_bill = bill * remaining
        save_m = bill - new_bill
        st.metric("New monthly bill", f"₹{new_bill:,.0f}", f"-₹{save_m:,.0f}" if save_m else None, delta_color="inverse")
        st.metric("Saved per year", f"₹{save_m * 12:,.0f}")
        st.metric("Payback", "Instant" if invest == 0 and save_m else (f"{invest / (save_m * 12):.1f} yrs" if save_m else "–"))
        rate = TYPICAL_RATE[sector]
        st.metric("CO₂ avoided per year", f"{save_m * 12 / rate * co2f / 1000:,.1f} t")
        if picked:
            fig = go.Figure(go.Waterfall(
                x=["Bill now"] + [p[0][:22] + ("…" if len(p[0]) > 22 else "") for p in picked] + ["New bill"],
                y=[bill] + [-p[1] for p in picked] + [0],
                measure=["absolute"] + ["relative"] * len(picked) + ["total"],
                decreasing=dict(marker=dict(color=ui.TEAL)), increasing=dict(marker=dict(color=ui.PEAK)),
                totals=dict(marker=dict(color=ui.INK)), connector=dict(line=dict(color=ui.MIST))))
            fig.update_layout(height=360, title="How each action cuts the bill", showlegend=False, yaxis_title="₹ / month")
            st.plotly_chart(fig, width="stretch", config=NOBAR)
            plan = "\n".join(f"- {n}: saves about Rs {s:,.0f}/month" + (f", costs Rs {c:,.0f}" if c else "") for n, s, c in picked)
            st.download_button("Download my action plan",
                               f"EcoWatt saving plan ({sector})\nBill now: Rs {bill:,.0f}/month\nNew bill: Rs {new_bill:,.0f}/month\n\n{plan}\n",
                               f"ecowatt_plan_{sector.lower()}.txt", key=f"dl_{sector}")
        else:
            st.info("Tick an action on the left to start your plan.")


# =================================================================================== learn
LESSONS = ["What is a unit?", "Switch-off game", "Why evenings cost more", "Star labels", "Quiz", "7-day challenge"]


def render_learn(tariff, co2f: float):
    st.markdown(art.banner("learn", "Learn to save electricity", "For students: short lessons you can play with, a game, "
                           "a quiz and a weekly challenge.", "pick a lesson below. Each one changes as you move the controls."),
                unsafe_allow_html=True)
    lesson = _seg("Choose a lesson", LESSONS, LESSONS[0], "lesson")
    {"What is a unit?": _lesson_unit, "Switch-off game": _lesson_game, "Why evenings cost more": _lesson_peak,
     "Star labels": _lesson_stars, "Quiz": _lesson_quiz, "7-day challenge": _lesson_challenge}[lesson](tariff, co2f)


def _lesson_unit(tariff, co2f):
    c1, c2 = st.columns([2, 3], gap="large")
    with c1:
        st.markdown("#### 1 unit = 1 kWh")
        st.write("Your bill counts **units**. One unit is the energy a **1000-watt** appliance uses in **1 hour**.")
        st.latex(r"\text{units} = \frac{\text{watts} \times \text{hours}}{1000}")
        home = APPLIANCES["Home"]
        name = st.selectbox("Pick an appliance", list(home), key="unit_app")
        w = st.slider("Its power (watts)", 5, 3000, home[name][1], 5, key=f"unit_w_{name}")
        h = st.slider("Hours it runs", 0.5, 24.0, 2.0, 0.5, key="unit_h")
    units = w * h / 1000
    with c2:
        st.markdown(f"<div class='ew-big' style='font-size:2.6rem'>{units:.2f} units</div>"
                    f"<p class='ew-sub'>{w} W × {h:g} h ÷ 1000. That costs about <b>₹{units * 8:,.1f}</b> "
                    f"and puts <b>{units * co2f:.2f} kg CO₂</b> in the air.</p>", unsafe_allow_html=True)
        st.markdown("**The same energy could…**")
        a, b, c = st.columns(3)
        a.metric("Charge a phone", f"{units / 0.012:,.0f} times")
        b.metric("Light a 9 W LED", f"{units * 1000 / 9:,.0f} hours")
        c.metric("Run a ceiling fan", f"{units * 1000 / 75:,.0f} hours")
        st.caption("Phone charge ≈ 12 Wh. Numbers are approximate.")


def _lesson_game(tariff, co2f):
    st.markdown("#### Leaving the house: switch off what's wasting power")
    st.caption("Click a device to switch it off. Careful: some things must stay on.")
    state = _ss("game", {d[0]: True for d in ROOM_DEVICES})
    cols = st.columns(5)
    for i, (name, icon, w, should_off) in enumerate(ROOM_DEVICES):
        on = state[name]
        with cols[i % 5]:
            color = ui.PEAK if on else ui.TEAL
            st.markdown(f"<div style='background:#fff;border:1px solid {ui.MIST};border-top:4px solid {color};border-radius:10px;"
                        f"padding:10px 12px;margin-top:8px;min-height:124px'>"
                        f"<div style='font-size:1.6rem'>{icon}</div><div style='font-weight:600;color:{ui.INK};line-height:1.25'>{name}</div>"
                        f"<div style='color:{color};font-size:.85rem;font-weight:600'>{'ON' if on else 'OFF'} · {w:,} W</div></div>",
                        unsafe_allow_html=True)
            if st.button("Switch off" if on else "Switch on", key=f"g_{i}", width="stretch", type="primary" if on else "secondary"):
                state[name] = not on
                st.rerun()
    saved = sum(w for n, _, w, off in ROOM_DEVICES if off and not state[n])
    wrong = [n for n, _, _, off in ROOM_DEVICES if not off and not state[n]]
    possible = sum(w for _, _, w, off in ROOM_DEVICES if off)
    st.progress(saved / possible, text=f"Waste stopped: {saved:,} W of {possible:,} W")
    for n in wrong:
        st.warning(f"**{n}** should stay on: " + ("food would spoil." if "Refrigerator" in n else "it keeps the house safe."))
    if saved == possible and not wrong:
        st.success(f"Perfect! You stopped {saved:,} W. If that waste happened 8 hours every day, "
                   f"that's about **{saved * 8 * 365 / 1000:,.0f} units, ₹{saved * 8 * 365 / 1000 * 8:,.0f} a year**.")
        if not st.session_state.get("game_won"):
            st.session_state.game_won = True
            st.balloons()
    if st.button("Reset the house", key="g_reset"):
        st.session_state.game = {d[0]: True for d in ROOM_DEVICES}
        st.session_state.game_won = False
        st.rerun()


def _lesson_peak(tariff, co2f):
    st.markdown("#### Everyone switches on at the same time")
    hours = np.arange(24)
    demand = 100 + 18 * np.exp(-((hours - 20) / 2.2) ** 2) + 10 * np.exp(-((hours - 11) / 3) ** 2) - 12 * np.exp(-((hours - 4) / 3) ** 2)
    solar = np.clip(np.sin(np.pi * (hours - 6.5) / 12), 0, None) * 25
    hr = st.slider("Move through the day", 0, 23, 20, format="%d:00", key="peak_h")
    mult = tariff.multiplier(np.array([hr]))[0]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hours, y=demand, name="Electricity demand in the country", line=dict(color=ui.INK, width=3), fill="tozeroy",
                             fillcolor="rgba(16,42,67,.06)"))
    fig.add_trace(go.Bar(x=hours, y=solar, name="Solar power available", marker_color=ui.SOLAR, opacity=.6))
    fig.add_vline(x=hr, line=dict(color=ui.PEAK, width=3))
    fig.update_layout(height=320, yaxis=dict(title="Relative level", range=[0, 135]), xaxis=dict(title="Hour", dtick=2), title=f"At {hr}:00")
    st.plotly_chart(fig, width="stretch", config=NOBAR)
    if mult > 1:
        st.error(f"**{hr}:00 is peak time.** Everyone is home: lights, TV, AC, cooking. Extra, costlier power plants run, so "
                 f"many tariffs charge **{(mult - 1) * 100:.0f}% more** now. Run the washing machine or pump later.")
    elif mult < 1:
        st.success(f"**{hr}:00 is in the solar hours.** Lots of solar power is available, so power is cheaper "
                   f"(**{(1 - mult) * 100:.0f}% less**) and cleaner. Good time for heavy appliances.")
    else:
        st.info(f"**{hr}:00 is a normal-rate hour.**")


def _lesson_stars(tariff, co2f):
    st.markdown("#### Stars on the BEE label")
    st.write("India's Bureau of Energy Efficiency gives appliances 1 to 5 stars. More stars = less electricity for the same work.")
    app = _seg("Appliance", ["Air conditioner", "Refrigerator", "Ceiling fan"], "Air conditioner", "star_app")
    base_units = {"Air conditioner": 1100, "Refrigerator": 450, "Ceiling fan": 220}[app]
    pick = st.select_slider("Choose stars", [1, 2, 3, 4, 5], 3, format_func=lambda v: "★" * v, key="star_pick")
    units = [base_units * (1 - 0.08 * (s - 1)) for s in range(1, 6)]
    fig = go.Figure(go.Bar(x=["★" * s for s in range(1, 6)], y=units, text=[f"{u:,.0f} units<br>₹{u * 8:,.0f}" for u in units],
                           textposition="outside", marker_color=[ui.TEAL if s == pick else ui.GREY for s in range(1, 6)]))
    fig.update_layout(height=320, title=f"Typical yearly use of an {app.lower()}", yaxis=dict(title="Units per year", range=[0, base_units * 1.25]))
    st.plotly_chart(fig, width="stretch", config=NOBAR)
    diff = units[0] - units[pick - 1]
    st.markdown(f"A **{pick}-star** {app.lower()} saves about **{diff:,.0f} units (₹{diff * 8:,.0f}) a year** compared with 1 star, "
                f"and about **₹{diff * 8 * 10:,.0f}** over a 10-year life.")
    st.caption("Illustrative: about 8% less energy per extra star. Check the actual label in the shop.")


def _lesson_quiz(tariff, co2f):
    q = _ss("quiz", dict(i=0, score=0, answered=False, choice=None))
    if q["i"] >= len(QUIZ):
        st.markdown(f"<div class='ew-big' style='font-size:2.6rem'>{q['score']} / {len(QUIZ)}</div>", unsafe_allow_html=True)
        badge = "Energy Champion" if q["score"] >= 9 else "Power Saver" if q["score"] >= 6 else "Learner"
        st.success(f"You earned the **{badge}** badge.")
        if q["score"] >= 6 and not st.session_state.get("quiz_ballooned"):
            st.session_state.quiz_ballooned = True
            st.balloons()
        if st.button("Play again", key="quiz_again"):
            st.session_state.quiz = dict(i=0, score=0, answered=False, choice=None)
            st.session_state.quiz_ballooned = False
            st.rerun()
        return
    question, options, correct, why = QUIZ[q["i"]]
    st.progress(q["i"] / len(QUIZ), text=f"Question {q['i'] + 1} of {len(QUIZ)} · score {q['score']}")
    st.markdown(f"#### {question}")
    choice = st.radio("Your answer", options, index=None, key=f"quiz_r_{q['i']}", disabled=q["answered"], label_visibility="collapsed")
    if not q["answered"]:
        if st.button("Check answer", type="primary", disabled=choice is None, key=f"quiz_c_{q['i']}"):
            q["answered"], q["choice"] = True, choice
            if options.index(choice) == correct:
                q["score"] += 1
            st.rerun()
    else:
        if options.index(q["choice"]) == correct:
            st.success(f"Correct! {why}")
        else:
            st.error(f"Not quite. The answer is **{options[correct]}**. {why}")
        if st.button("Next question", type="primary", key=f"quiz_n_{q['i']}"):
            q.update(i=q["i"] + 1, answered=False, choice=None)
            st.rerun()


def _lesson_challenge(tariff, co2f):
    st.markdown("#### 7-day energy saver challenge")
    st.caption("Tick each habit once you've done it this week. Share the badge with your class.")
    done = [st.checkbox(c, key=f"ch_{i}") for i, c in enumerate(CHALLENGE)]
    n = sum(done)
    st.progress(n / len(CHALLENGE), text=f"{n} of {len(CHALLENGE)} done")
    est = n * 1.5
    st.write(f"Estimated saving this week: **{est:.1f} units, ₹{est * 8:,.0f}, {est * co2f:.1f} kg CO₂**.")
    if n == len(CHALLENGE):
        st.success("Challenge complete! You're an **EcoWatt Energy Saver**.")
        if not st.session_state.get("ch_done"):
            st.session_state.ch_done = True
            st.balloons()
        name = st.text_input("Your name for the certificate", key="ch_name")
        if name:
            st.download_button("Download certificate",
                               f"EcoWatt Energy Saver certificate\n\nThis certifies that {name} completed the 7-day energy saver "
                               f"challenge and helped save about {est:.1f} units of electricity.\n", "ecowatt_certificate.txt")
