"""AI models: demand forecasting (gradient boosting + quantile bands),
weather sensitivity, and waste / anomaly detection with explanations."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, IsolationForest

from .data import appliance_columns

FEATURES = ["hour", "dow", "month", "weekend", "temp_c", "humidity", "cdd",
            "lag24", "lag168", "roll24", "hour_sin", "hour_cos"]


def make_features(s: pd.Series, weather: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=s.index)
    X["hour"] = s.index.hour
    X["dow"] = s.index.dayofweek
    X["month"] = s.index.month
    X["weekend"] = (X["dow"] >= 5).astype(int)
    X["temp_c"] = weather["temp_c"].reindex(s.index).values
    X["humidity"] = weather["humidity"].reindex(s.index).values
    X["cdd"] = np.clip(X["temp_c"] - 24, 0, None)          # cooling degree hours
    X["lag24"] = s.shift(24)
    X["lag168"] = s.shift(168)
    X["roll24"] = s.shift(24).rolling(24).mean()
    X["hour_sin"] = np.sin(2 * np.pi * X["hour"] / 24)
    X["hour_cos"] = np.cos(2 * np.pi * X["hour"] / 24)
    return X


class DemandForecaster:
    """Point forecast + 10/90% quantile band, recursive day-by-day for multi-day horizons."""

    def __init__(self):
        kw = dict(max_iter=350, learning_rate=0.06, max_leaf_nodes=31, l2_regularization=0.1, random_state=0)
        self.mid = HistGradientBoostingRegressor(loss="squared_error", **kw)
        self.lo = HistGradientBoostingRegressor(loss="quantile", quantile=0.1, **kw)
        self.hi = HistGradientBoostingRegressor(loss="quantile", quantile=0.9, **kw)

    def fit(self, s: pd.Series, weather: pd.DataFrame):
        X = make_features(s, weather).dropna()
        y = s.loc[X.index]
        for m in (self.mid, self.lo, self.hi):
            m.fit(X[FEATURES], y)
        self.history = s.copy()
        return self

    def backtest(self, s: pd.Series, weather: pd.DataFrame, test_days: int = 14) -> dict:
        """Train on everything except the last `test_days`, forecast them recursively, score."""
        cut = s.index[-test_days * 24]
        f = DemandForecaster().fit(s[s.index < cut], weather)
        pred = f.forecast(weather.loc[s.index >= cut], s[s.index < cut])
        actual = s[s.index >= cut]
        naive = s.shift(168).loc[actual.index]               # "same hour last week"
        mape = lambda a, p: float(np.mean(np.abs(a - p)) / np.mean(a) * 100)   # WAPE, robust to zeros
        daily_a, daily_p = actual.resample("D").sum(), pred["forecast"].resample("D").sum()
        return dict(model_wape=mape(actual.values, pred["forecast"].values),
                    naive_wape=mape(actual.values, naive.values),
                    daily_wape=mape(daily_a.values, daily_p.values),
                    actual=actual, pred=pred)

    def forecast(self, future_weather: pd.DataFrame, history: pd.Series | None = None) -> pd.DataFrame:
        hist = (history if history is not None else self.history).copy()
        idx = future_weather.index
        out = []
        for day_start in range(0, len(idx), 24):
            chunk = idx[day_start:day_start + 24]
            ext = pd.concat([hist, pd.Series(np.nan, index=chunk)])
            w = pd.concat([pd.DataFrame(index=hist.index), future_weather.loc[chunk]])
            w = w.reindex(ext.index)
            X = make_features(ext, w).loc[chunk]
            X = X.fillna(X.mean(numeric_only=True)).fillna(0)
            p = pd.DataFrame({"forecast": self.mid.predict(X[FEATURES]),
                              "low": self.lo.predict(X[FEATURES]),
                              "high": self.hi.predict(X[FEATURES])}, index=chunk).clip(lower=0)
            p["low"] = np.minimum(p["low"], p["forecast"])
            p["high"] = np.maximum(p["high"], p["forecast"])
            out.append(p)
            hist = pd.concat([hist, p["forecast"]])
        return pd.concat(out)


def weather_sensitivity(df: pd.DataFrame) -> dict:
    """kWh/day change per +1C of daily mean temperature on hot days (cooling slope)."""
    d = df.resample("D").agg({"kwh": "sum", "temp_c": "mean"}).dropna()
    hot = d[d["temp_c"] > d["temp_c"].median()]
    if len(hot) < 10:
        return dict(slope=0.0, base=float(d["kwh"].mean()), daily=d)
    slope, intercept = np.polyfit(hot["temp_c"], hot["kwh"], 1)
    return dict(slope=float(slope), base=float(intercept), daily=d)


# ------------------------------------------------------------------------------ waste detection
def detect_anomalies(df: pd.DataFrame, contamination: float = 0.01) -> pd.DataFrame:
    """Isolation Forest on consumption vs. its expected value for that hour/day-type/temperature.
    Returns flagged hours with excess kWh and the appliance most responsible."""
    d = df.copy()
    d["hour"], d["weekend"] = d.index.hour, (d.index.dayofweek >= 5).astype(int)
    d["tbin"] = (d["temp_c"] // 3).astype(int)
    expected = d.groupby(["hour", "weekend", "tbin"])["kwh"].transform("median")
    d["expected"] = expected
    d["excess"] = d["kwh"] - expected
    d["ratio"] = d["kwh"] / (expected + 1e-3)
    X = d[["kwh", "expected", "excess", "ratio", "hour", "temp_c"]].values
    iso = IsolationForest(n_estimators=200, contamination=contamination, random_state=0).fit(X)
    d["score"] = -iso.score_samples(X)
    flagged = d[(iso.predict(X) == -1) & (d["excess"] > 0)].copy()
    apps = appliance_columns(df)
    if apps:
        typical = df[apps].groupby([df.index.hour, df.index.dayofweek >= 5]).transform("median")
        diff = (df[apps] - typical).loc[flagged.index]
        flagged["culprit"] = diff.idxmax(axis=1)
    else:
        flagged["culprit"] = "Unknown (whole-home meter)"
    return flagged[["kwh", "expected", "excess", "score", "culprit", "temp_c"]]


def group_events(flagged: pd.DataFrame, gap_hours: int = 3) -> pd.DataFrame:
    """Merge consecutive flagged hours into human-readable events."""
    if flagged.empty:
        return pd.DataFrame(columns=["start", "end", "hours", "excess_kwh", "culprit", "peak_kwh"])
    t = flagged.index.to_series()
    grp = (t.diff() > pd.Timedelta(hours=gap_hours)).cumsum()
    ev = flagged.groupby(grp.values).agg(
        start=("kwh", lambda x: x.index.min()), end=("kwh", lambda x: x.index.max()),
        hours=("kwh", "size"), excess_kwh=("excess", "sum"), peak_kwh=("kwh", "max"),
        culprit=("culprit", lambda x: x.mode().iat[0]))
    return ev.sort_values("excess_kwh", ascending=False).reset_index(drop=True)


def waste_findings(df: pd.DataFrame, rate: float, co2f: float) -> list[dict]:
    """Rule-based, explainable waste findings with Rs and CO2 impact (per year)."""
    apps = appliance_columns(df)
    days = max((df.index.max() - df.index.min()).days, 1)
    yr = 365 / days
    F: list[dict] = []

    def add(title, detail, kwh_year, fix, effort, rs_year=None, co2_year=None):
        rs = kwh_year * rate if rs_year is None else rs_year
        if rs > 50:
            F.append(dict(title=title, detail=detail, kwh_year=kwh_year, rs_year=rs,
                          co2_year=kwh_year * co2f if co2_year is None else co2_year, fix=fix, effort=effort))

    # 1. Always-on / phantom load
    night = df[(df.index.hour >= 1) & (df.index.hour < 5)]["kwh"]
    base_kw = night.quantile(0.1)
    if "Standby (phantom)" in apps:
        sb = df["Standby (phantom)"].mean()
        add("Phantom (standby) load running 24x7",
            f"About {sb*1000:.0f} W is drawn round the clock by devices that are 'off' (set-top box, "
            f"chargers, router, idle machines). That is {sb*24*30:.0f} kWh every month.",
            sb * 8760 * 0.6, "Smart plugs / master-switch strips; switch off at the wall at night", "Easy")
    else:
        add("High always-on baseline",
            f"Even at 1-5 AM the meter never drops below {base_kw*1000:.0f} W.",
            base_kw * 8760 * 0.3, "Audit what stays on overnight; use timers or smart plugs", "Easy")

    # 2. Fridge efficiency drift
    for name in ("Refrigerator",):
        if name in apps and len(df) > 24 * 120:
            recent = df[name].iloc[-30 * 24:].mean()
            before = df[name].iloc[-120 * 24:-30 * 24].mean()
            if recent > before * 1.15:
                add("Refrigerator using more power than usual",
                    f"Last 30 days: {recent*24:.2f} kWh/day vs {before*24:.2f} kWh/day before "
                    f"(+{(recent/before-1)*100:.0f}%). Usually a worn door gasket, dusty condenser coil or frost build-up.",
                    (recent - before) * 8760, "Check door seal, clean rear coil, defrost; service if it persists", "Easy")

    # 3. AC set too cold
    ac = next((a for a in apps if a in ("Air Conditioner", "HVAC")), None)
    if ac:
        ac_kwh_year = df[ac].sum() * yr
        add(f"{ac} set too cold",
            "Cooling load rises steeply with temperature. Each +1°C on the thermostat cuts cooling energy by "
            "roughly 6%. Moving from 22°C to 24-25°C (BEE recommended default) saves ~15-20%.",
            ac_kwh_year * 0.17, "Set AC to 24-25°C, use ceiling fan with it, close curtains in afternoon", "Easy")

    # 4. Shiftable loads in evening peak
    peak = (df.index.hour >= 18) & (df.index.hour < 22)
    shiftable = [a for a in apps if a in ("Washing Machine", "EV Charging", "Water Pump", "Dishwasher", "Process Heating")]
    if shiftable:
        pk = df.loc[peak, shiftable].sum().sum() * yr
        add("Flexible appliances running in peak hours",
            f"{', '.join(shiftable)} use {pk:.0f} kWh/year during the 6-10 PM peak, when power is the most "
            "expensive and the grid is the most carbon-intensive.",
            0.0, "Use the Optimizer tab to auto-schedule them to cheaper hours", "Easy",
            rs_year=pk * rate * 0.35,      # ToD price gap between peak and solar hours
            co2_year=pk * co2f * 0.08)     # cleaner midday grid

    # 5. After-hours lighting / equipment (commercial & industry)
    if "Lighting" in apps and df["Lighting"].max() > 2:
        off = df.index.hour.isin([20, 21, 22, 23, 0, 1, 2, 3, 4, 5]) | (df.index.dayofweek == 6)
        add("Lights left on after hours",
            f"{df.loc[off, 'Lighting'].mean():.1f} kW of lighting stays on outside working hours.",
            df.loc[off, "Lighting"].sum() * yr * 0.8, "Occupancy sensors + scheduled master-off at closing", "Medium")
    if "Air Compressor" in apps:
        off = ~((df.index.dayofweek < 6) & (df.index.hour >= 8) & (df.index.hour < 20))
        add("Compressed-air leaks (compressor cycling when plant is idle)",
            f"Compressor draws {df.loc[off, 'Air Compressor'].mean():.1f} kW with no production running: classic leak signature.",
            df.loc[off, "Air Compressor"].sum() * yr * 0.85, "Ultrasonic leak survey; isolate lines after shift", "Medium")

    # 6. Lighting tech upgrade (household)
    if "Lighting" in apps and df["Lighting"].max() <= 2:
        add("Lighting upgrade",
            "Swapping remaining tubelights/CFLs to LED cuts lighting energy by ~50%.",
            df["Lighting"].sum() * yr * 0.45, "Replace with BEE star-rated LEDs (UJALA-type pricing)", "Medium")

    return sorted(F, key=lambda f: -f["rs_year"])


def green_score(df: pd.DataFrame, findings: list[dict]) -> tuple[int, dict]:
    """0-100 efficiency score from waste share, peak share and load factor."""
    total = df["kwh"].sum()
    days = max((df.index.max() - df.index.min()).days, 1)
    waste_share = sum(f["kwh_year"] for f in findings) / (total * 365 / days)
    peak_share = df.loc[(df.index.hour >= 18) & (df.index.hour < 22), "kwh"].sum() / total
    load_factor = df["kwh"].mean() / df["kwh"].quantile(0.99)
    s = 100 - 150 * min(waste_share, 0.5) - 80 * max(peak_share - 0.15, 0) + 10 * (load_factor - 0.4)
    s = int(np.clip(round(s), 5, 99))
    return s, dict(waste_share=waste_share, peak_share=peak_share, load_factor=load_factor)
