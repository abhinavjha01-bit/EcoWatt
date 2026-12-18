"""Optimization: appliance scheduling under ToD tariff + peak cap, and what-if simulator."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .tariff import Tariff

# Approximate hourly grid carbon intensity shape for India (kg/kWh multiplier on the average):
# midday solar makes the grid cleaner; evening peak is coal-heavy.
CARBON_SHAPE = np.array([1.02, 1.02, 1.02, 1.02, 1.03, 1.04, 1.05, 1.04, 1.00, 0.95, 0.90, 0.87,
                         0.85, 0.86, 0.88, 0.92, 0.97, 1.03, 1.08, 1.10, 1.10, 1.08, 1.05, 1.03])


@dataclass
class Job:
    name: str
    power_kw: float
    duration_h: int
    earliest: int       # hour of day it may start
    latest_end: int     # hour of day it must finish by (can be > 24 for next morning)
    current_start: int  # when the user usually runs it


DEFAULT_JOBS = {
    "Household": [
        Job("Washing Machine", 0.6, 2, 6, 23, 19),
        Job("EV Charging", 0.65, 3, 9, 31, 19),       # can run overnight until 7 AM
        Job("Water Pump", 0.75, 1, 5, 18, 6),
        Job("Geyser (pre-heat)", 2.0, 1, 4, 8, 7),
        Job("Dishwasher", 1.2, 2, 13, 31, 21),
    ],
    "Commercial (office)": [
        Job("HVAC pre-cooling", 18, 1, 6, 9, 8),
        Job("Water Pumps", 3.0, 2, 6, 18, 18),
        Job("Server backups / batch IT", 4.0, 2, 0, 24, 19),
        Job("EV fleet charging", 7.0, 3, 9, 31, 18),
    ],
    "Industry (small MSME)": [
        Job("Process Heating batch", 30, 3, 6, 20, 15),
        Job("Grinding / crushing batch", 25, 2, 6, 22, 18),
        Job("Water treatment pumps", 7.5, 3, 0, 24, 18),
        Job("Material handling charging", 10, 3, 9, 31, 18),
    ],
}


def schedule(jobs: list[Job], base_load: np.ndarray, price: np.ndarray, carbon: np.ndarray,
             peak_cap_kw: float | None = None, w_cost: float = 1.0, w_co2: float = 0.0) -> pd.DataFrame:
    """Greedy optimal placement (exhaustive search per job, largest energy first) over a 48h horizon
    so jobs may cross midnight. Respects each job's window and an optional household peak cap.
    Objective = w_cost * Rs + w_co2 * kgCO2 * Rs-per-kg-equivalent."""
    H = 48
    base = np.tile(base_load, 2)[:H].astype(float)
    p, c = np.tile(price, 2)[:H], np.tile(carbon, 2)[:H]
    load = base.copy()
    rows = []
    for j in sorted(jobs, key=lambda j: -j.power_kw * j.duration_h):
        best, best_s = None, None
        starts = list(range(j.earliest, j.latest_end - j.duration_h + 1))
        if j.current_start in starts:              # ties keep the user's habit
            starts.remove(j.current_start)
            starts.insert(0, j.current_start)
        for s in starts:
            hrs = np.arange(s, s + j.duration_h)
            if hrs.max() >= H:
                continue
            if peak_cap_kw and (load[hrs] + j.power_kw > peak_cap_kw).any():
                continue
            score = (w_cost * (p[hrs] * j.power_kw).sum() + w_co2 * 10 * (c[hrs] * j.power_kw).sum())
            if best is None or score < best - 1e-9:
                best, best_s = score, s
        if best_s is None:        # cap impossible -> fall back to cheapest ignoring cap
            best_s = j.earliest
        hrs = np.arange(best_s, best_s + j.duration_h)
        load[hrs] += j.power_kw
        cur = np.arange(j.current_start, j.current_start + j.duration_h)
        rows.append(dict(job=j.name, energy_kwh=j.power_kw * j.duration_h,
                         current_start=j.current_start % 24, new_start=best_s % 24,
                         current_cost=float((p[cur] * j.power_kw).sum()),
                         new_cost=float((p[hrs] * j.power_kw).sum()),
                         current_co2=float((c[cur] * j.power_kw).sum()),
                         new_co2=float((c[hrs] * j.power_kw).sum())))
    plan = pd.DataFrame(rows)
    plan["saving_rs"] = plan["current_cost"] - plan["new_cost"]
    return plan


def daily_profiles(jobs: list[Job], plan: pd.DataFrame, base_load: np.ndarray):
    """24h load before/after, folding next-day hours back onto the clock."""
    before, after = base_load.astype(float).copy(), base_load.astype(float).copy()
    for j in jobs:
        r = plan[plan.job == j.name].iloc[0]
        for k in range(j.duration_h):
            before[(int(r.current_start) + k) % 24] += j.power_kw
            after[(int(r.new_start) + k) % 24] += j.power_kw
    return before, after


# ------------------------------------------------------------------------------ what-if simulator
def solar_profile_kwh_per_kw(index: pd.DatetimeIndex) -> np.ndarray:
    """Hourly generation of 1 kWp rooftop PV in India (~4 kWh/kWp/day, lower in monsoon)."""
    h = index.hour.values + 0.5
    shape = np.clip(np.sin(np.pi * (h - 6.3) / 12.4), 0, None) ** 1.3
    doy = index.dayofyear.values
    season = 1.0 - 0.28 * np.exp(-((doy - 205) / 40) ** 2)          # monsoon clouds
    daily = 4.1 * season
    return daily * shape / 7.35                                       # shape integrates to ~7.35


def what_if(df: pd.DataFrame, tariff: Tariff, co2f: float, *, ac_setpoint: float = 22, led_share: float = 0.0,
            standby_cut: float = 0.0, shift_share: float = 0.0, solar_kw: float = 0.0,
            ac_col: str | None = None) -> pd.DataFrame:
    """Re-simulate the last 12 months with the chosen measures; returns hourly scenario kWh (grid import)."""
    s = df.copy()
    new = s["kwh"].copy()
    if ac_col and ac_col in s:
        # each +1C above 22C saves ~6% of cooling energy (compounding), cap at 28C
        factor = 0.94 ** (ac_setpoint - 22)
        new -= s[ac_col] * (1 - factor)
    if "Lighting" in s:
        new -= s["Lighting"] * 0.5 * led_share
    if "Standby (phantom)" in s:
        new -= s["Standby (phantom)"] * standby_cut * 0.8
    if shift_share > 0:
        flex = [c for c in ("Washing Machine", "EV Charging", "Water Pump", "Process Heating", "Dishwasher") if c in s]
        if flex:
            peak = (s.index.hour >= 18) & (s.index.hour < 22)
            moved = s.loc[peak, flex].sum(axis=1) * shift_share
            new.loc[peak] -= moved
            # re-inject into the same day's solar window (11:00-14:00)
            by_day = moved.groupby(moved.index.normalize()).sum()
            tgt = s.index[(s.index.hour >= 11) & (s.index.hour < 14)]
            add = by_day.reindex(tgt.normalize()).fillna(0).values / 3
            new.loc[tgt] += add
    if solar_kw > 0:
        gen = solar_profile_kwh_per_kw(s.index) * solar_kw
        new = new - gen               # net metering: negative = export credited at same rate
    return new


def scenario_summary(df: pd.DataFrame, scenario: pd.Series, tariff: Tariff, co2f: float) -> dict:
    """Annualised bill / kWh / CO2 before and after. Net-metered months never go below the fixed charge."""
    from .tariff import monthly_bills
    tmp = pd.DataFrame({"kwh": df["kwh"], "scn": scenario})
    b0 = monthly_bills(tmp, tariff, "kwh")
    b1 = monthly_bills(tmp, tariff, "scn")
    b1["total"] = np.where(b1["kwh"] <= 0, tariff.fixed_monthly, b1["total"])
    b1["total"] = b1["total"].clip(lower=tariff.fixed_monthly)
    k = 12 / len(b0)
    net_after = b1["kwh"].clip(lower=0).sum()
    return dict(bill_before=b0["total"].sum() * k, bill_after=b1["total"].sum() * k,
                kwh_before=b0["kwh"].sum() * k, kwh_after=net_after * k,
                co2_before=b0["kwh"].sum() * k * co2f, co2_after=net_after * k * co2f,
                monthly_before=b0["total"], monthly_after=b1["total"])
