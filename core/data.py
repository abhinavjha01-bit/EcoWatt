"""Data layer: realistic synthetic meter data, CSV loading and weather.

The synthetic generator models each appliance physically (power rating x duty
cycle driven by time of day, season and outdoor temperature), so the data
behaves like real smart-meter data, including injected waste events that the
detector has to find.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import requests

CITIES = {
    # name: (lat, lon, annual mean temp C, seasonal amplitude C, diurnal swing C, mean humidity %)
    "Pune": (18.52, 73.86, 25.5, 4.5, 11, 60),
    "Mumbai": (19.08, 72.88, 27.5, 2.5, 6, 75),
    "Delhi": (28.61, 77.21, 25.0, 9.5, 12, 55),
    "Bengaluru": (12.97, 77.59, 24.0, 2.5, 10, 65),
    "Chennai": (13.08, 80.27, 29.0, 3.5, 8, 72),
    "Nagpur": (21.15, 79.09, 27.0, 7.0, 13, 50),
}

PROFILES = ["Household", "Commercial (office)", "Industry (small MSME)"]


# --------------------------------------------------------------------------- weather
def synthetic_weather(index: pd.DatetimeIndex, city: str, seed: int = 7) -> pd.DataFrame:
    lat, lon, mean_t, amp, swing, hum = CITIES[city]
    rng = np.random.default_rng(seed)
    doy = index.dayofyear.values
    hour = index.hour.values
    # India: hottest around mid-May (doy ~135), coolest mid-Jan.
    seasonal = amp * np.cos(2 * np.pi * (doy - 135) / 365)
    diurnal = swing / 2 * np.cos(2 * np.pi * (hour - 15) / 24)
    # slow weather fronts (multi-day anomalies)
    days = len(index) // 24 + 2
    front = np.repeat(np.convolve(rng.normal(0, 1.6, days), np.ones(3) / 3, "same"), 24)[: len(index)]
    temp = mean_t + seasonal + diurnal + front + rng.normal(0, 0.6, len(index))
    # monsoon humidity bump Jun-Sep
    monsoon = 18 * np.exp(-((doy - 205) / 45) ** 2)
    humidity = np.clip(hum + monsoon - 0.8 * diurnal * 2 + rng.normal(0, 4, len(index)), 15, 100)
    return pd.DataFrame({"temp_c": temp.round(1), "humidity": humidity.round(0)}, index=index)


def fetch_weather(index: pd.DatetimeIndex, city: str) -> tuple[pd.DataFrame, str]:
    """Real hourly weather from Open-Meteo (archive + forecast). Falls back to the climate model."""
    lat, lon, *_ = CITIES[city]
    start, end = index.min(), index.max()
    today = pd.Timestamp.now().normalize()
    frames = []
    try:
        if start < today - pd.Timedelta(days=5):
            r = requests.get(
                "https://archive-api.open-meteo.com/v1/archive",
                params=dict(latitude=lat, longitude=lon, hourly="temperature_2m,relative_humidity_2m",
                            start_date=start.date().isoformat(),
                            end_date=min(end, today - pd.Timedelta(days=5)).date().isoformat(),
                            timezone="Asia/Kolkata"), timeout=8)
            r.raise_for_status()
            frames.append(_om_to_df(r.json()))
        if end >= today - pd.Timedelta(days=5):
            r = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params=dict(latitude=lat, longitude=lon, hourly="temperature_2m,relative_humidity_2m",
                            past_days=7, forecast_days=8, timezone="Asia/Kolkata"), timeout=8)
            r.raise_for_status()
            frames.append(_om_to_df(r.json()))
        w = pd.concat(frames)
        w = w[~w.index.duplicated(keep="last")].reindex(index).interpolate(limit_direction="both")
        if w.isna().any().any():
            raise ValueError("gaps")
        return w, "Open-Meteo (live)"
    except Exception:
        return synthetic_weather(index, city), "climate model (offline)"


def _om_to_df(js: dict) -> pd.DataFrame:
    h = js["hourly"]
    return pd.DataFrame({"temp_c": h["temperature_2m"], "humidity": h["relative_humidity_2m"]},
                        index=pd.to_datetime(h["time"]))


# --------------------------------------------------------------------------- generators
def _on(hours, start, end):
    """Boolean mask for hour-of-day window; handles wrap-around (e.g. 22->6)."""
    return (hours >= start) & (hours < end) if start < end else (hours >= start) | (hours < end)


def generate(profile: str = "Household", city: str = "Pune", days: int = 365,
             seed: int = 42, end: pd.Timestamp | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """Return (hourly dataframe with per-appliance kWh + weather, list of injected waste events)."""
    rng = np.random.default_rng(seed)
    end = (end or pd.Timestamp.now().floor("h")).floor("h")
    idx = pd.date_range(end=end, periods=days * 24, freq="h")
    w = synthetic_weather(idx, city, seed)
    T = w["temp_c"].values
    h = idx.hour.values
    dow = idx.dayofweek.values
    month = idx.month.values
    n = len(idx)
    df = pd.DataFrame(index=idx)
    events: list[dict] = []
    noise = lambda s=0.08: np.clip(rng.normal(1, s, n), 0.5, 1.6)

    if profile == "Household":
        # Fridge: compressor duty rises with room temperature; degrades in last 35 days (dirty coil / seal)
        fridge = (0.055 + 0.0022 * np.clip(T - 20, 0, None)) * noise(0.1)
        degrade_start = max(n - 35 * 24, 0)
        fridge[degrade_start:] *= np.linspace(1.0, 1.45, n - degrade_start)
        events.append(dict(kind="fridge_drift", start=idx[degrade_start], note="Fridge consumption creeping up"))
        df["Refrigerator"] = fridge

        # AC 1.5 ton inverter, setpoint 22C: evenings + nights when hot
        setpoint = 22.0
        ac_window = _on(h, 21, 7) | (_on(h, 13, 17) & (dow >= 5))
        duty = np.clip((T + 3 - setpoint) / 11, 0, 1)  # indoor heat gain adds ~3C
        hot_day = pd.Series(T, idx).resample("D").transform("max").values > 30
        df["Air Conditioner"] = 1.45 * duty * ac_window * hot_day * noise(0.12)

        # Fans (4 x 70W) when warm and nobody on AC
        fans_on = (T > 25) & (_on(h, 7, 24) | _on(h, 0, 6))
        df["Fans"] = 0.07 * np.clip((T - 23) / 6, 0, 4) * fans_on * noise()

        # Geyser 2kW, mornings, winter-heavy
        winter = np.isin(month, [11, 12, 1, 2])
        mild = np.isin(month, [10, 3])
        g = np.zeros(n)
        g[(h == 7)] = 2.0 * rng.uniform(0.5, 0.9, (h == 7).sum())
        g[(h == 6)] = 2.0 * rng.uniform(0.2, 0.5, (h == 6).sum())
        g *= np.where(winter, 1.0, np.where(mild, 0.55, 0.18))
        df["Geyser"] = g

        # Lighting: evening peak, more in winter (earlier dusk)
        light = 0.06 * _on(h, 6, 8) + 0.20 * _on(h, 18, 23) + 0.05 * _on(h, 23, 24)
        df["Lighting"] = light * (1 + 0.15 * winter) * noise()

        # Kitchen (mixer, microwave, induction)
        kitchen = 0.35 * (h == 7) + 0.25 * (h == 8) + 0.30 * (h == 13) + 0.45 * (h == 20)
        df["Kitchen"] = kitchen * noise(0.25)

        # TV / entertainment
        df["TV & Entertainment"] = (0.11 * _on(h, 19, 23) + 0.08 * (_on(h, 11, 14) & (dow >= 5))) * noise()

        # Washing machine: ~4 cycles/week, family habit = evening peak (shiftable!)
        wm = np.zeros(n)
        day_starts = np.where(h == 0)[0]
        for d0 in day_starts:
            if rng.random() < 4 / 7:
                start_h = rng.choice([19, 20, 9, 10], p=[0.4, 0.3, 0.15, 0.15])
                if d0 + start_h + 1 < n:
                    wm[d0 + start_h] += 0.55
                    wm[d0 + start_h + 1] += 0.25
        df["Washing Machine"] = wm

        # Water pump 0.75 kW, 40 min each morning
        df["Water Pump"] = 0.5 * (h == 6) * noise(0.15)

        # EV scooter: charges ~3 nights/week right after coming home (peak hours)
        ev = np.zeros(n)
        for d0 in day_starts:
            if rng.random() < 3 / 7:
                for k in range(3):
                    if d0 + 19 + k < n:
                        ev[d0 + 19 + k] = 0.65
        df["EV Charging"] = ev

        # Standby / phantom load: set-top box, router, chargers, microwave clock
        df["Standby (phantom)"] = (0.045 + rng.normal(0, 0.004, n)).clip(0.03)

        # Waste event: AC left running while family away (needs > 60 days of history)
        a0 = n - 52 * 24 + 10 if n > 60 * 24 else 0
        while T[a0] < 29 and a0 >= 24:
            a0 -= 24
        if n > 60 * 24:
            df.iloc[a0:a0 + 30, df.columns.get_loc("Air Conditioner")] = 1.35 * rng.uniform(0.85, 1, 30)
            events.append(dict(kind="ac_left_on", start=idx[a0], note="AC left on while house empty"))
        # Waste event: geyser left on for hours
        g0 = n - 12 * 24
        while h[g0] != 6:
            g0 += 1
        df.iloc[g0:g0 + 4, df.columns.get_loc("Geyser")] = 1.9
        events.append(dict(kind="geyser_left_on", start=idx[g0], note="Geyser left on ~4 hours"))

    elif profile == "Commercial (office)":
        work = (dow < 5) & _on(h, 9, 19)
        sat = (dow == 5) & _on(h, 10, 14)
        occ = work | sat
        duty = np.clip((T + 4 - 24) / 10, 0.15, 1)
        hvac = 18 * duty * occ
        hvac += 18 * duty * 0.6 * ((dow < 5) & (h == 8))          # pre-cooling
        df["HVAC"] = hvac * noise(0.1)
        light = 6.5 * occ + 2.2 * ((dow < 5) & _on(h, 19, 23))   # lights left on after hours (waste)
        df["Lighting"] = light * noise()
        df["Computers & IT"] = (7 * occ + 1.8) * noise(0.07)        # 1.8 kW servers/always-on
        df["Lifts & Pumps"] = (1.6 * occ + 0.3) * noise(0.2)
        df["Pantry & Misc"] = (0.9 * occ + 0.35 * _on(h, 12, 14)) * noise(0.2)
        df["Standby (phantom)"] = (1.1 + rng.normal(0, 0.08, n)).clip(0.8)
        # waste: HVAC running all weekend once
        s0 = n - 20 * 24
        while dow[s0] != 5 or h[s0] != 0:
            s0 += 1
        df.iloc[s0:s0 + 48, df.columns.get_loc("HVAC")] = 14 * np.clip((T[s0:s0 + 48] + 4 - 24) / 10, 0.3, 1)
        events.append(dict(kind="hvac_weekend", start=idx[s0], note="HVAC ran through the weekend"))

    else:  # Industry (small MSME)
        shift = (dow < 6) & _on(h, 8, 20)
        df["Motors & Drives"] = 55 * shift * noise(0.12)
        df["Air Compressor"] = (22 * shift + 6.5 * ~shift) * noise(0.1)   # leaks keep it cycling off-shift
        df["Process Heating"] = (30 * ((dow < 6) & _on(h, 9, 17))) * noise(0.15)
        df["Lighting"] = (5 * shift + 1.8 * ~shift) * noise()
        df["HVAC & Ventilation"] = 8 * shift * np.clip((T - 22) / 10, 0.2, 1) * noise()
        df["Standby (phantom)"] = (3.5 + rng.normal(0, 0.2, n)).clip(2.8)
        events.append(dict(kind="compressor_leak", start=idx[0], note="Compressor runs off-shift (air leaks)"))

    df = df.clip(lower=0).round(4)
    df["kwh"] = df.sum(axis=1).round(4)
    df = df.join(w)
    return df, events


def appliance_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in ("kwh", "temp_c", "humidity")]


# --------------------------------------------------------------------------- CSV upload
def load_csv(file, city: str) -> tuple[pd.DataFrame, str]:
    """Accepts any CSV with a timestamp column and a kWh column (+ optional appliance columns)."""
    raw = pd.read_csv(file)
    cols = {c.lower().strip(): c for c in raw.columns}
    tcol = next((cols[c] for c in cols if c in ("timestamp", "datetime", "time", "date")), raw.columns[0])
    kcol = next((cols[c] for c in cols if c in ("kwh", "consumption", "energy", "units", "usage")), None)
    t = pd.to_datetime(raw[tcol], errors="coerce", format="ISO8601")
    if t.isna().mean() > 0.2:                       # e.g. 18/12/2026 14:00 (Indian format)
        t = pd.to_datetime(raw[tcol], errors="coerce", dayfirst=True, format="mixed")
    raw[tcol] = t
    raw = raw.dropna(subset=[tcol]).set_index(tcol).sort_index()
    num = raw.select_dtypes("number")
    if kcol is None:
        kcol = num.columns[0] if len(num.columns) == 1 else None
    df = num.resample("h").sum(min_count=1).interpolate(limit=6)
    if kcol is None:
        df["kwh"] = df.sum(axis=1)
    else:
        df = df.rename(columns={kcol: "kwh"})
    df = df.drop(columns=[c for c in ("temp_c", "humidity") if c in df], errors="ignore").dropna(subset=["kwh"])
    weather, src = fetch_weather(df.index, city)
    return df.join(weather), src
