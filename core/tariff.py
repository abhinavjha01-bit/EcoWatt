"""Tariffs (slab + Time-of-Day), bill calculation and carbon accounting.

Rates are illustrative defaults modelled on typical Indian discom structures.
Every number is editable in the app sidebar so judges/users can plug in their
own discom's current tariff order.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

GRID_CO2_KG_PER_KWH = 0.72  # approx. Indian grid average emission factor (editable in app)


@dataclass
class Tariff:
    name: str
    fixed_monthly: float                       # Rs / month
    slabs: list[tuple[float, float]]           # (upto_kwh_per_month, Rs per kWh); last upto = inf
    tod: dict[str, tuple[int, int, float]] = field(default_factory=dict)  # name: (start_h, end_h, multiplier)

    def multiplier(self, hours: np.ndarray) -> np.ndarray:
        m = np.ones(len(hours))
        for start, end, mult in self.tod.values():
            mask = (hours >= start) & (hours < end) if start < end else (hours >= start) | (hours < end)
            m[mask] = mult
        return m

    def slab_energy_cost(self, monthly_kwh: float) -> float:
        cost, prev = 0.0, 0.0
        for upto, rate in self.slabs:
            take = max(0.0, min(monthly_kwh, upto) - prev)
            cost += take * rate
            prev = upto
            if monthly_kwh <= upto:
                break
        return cost

    def avg_rate(self, monthly_kwh: float) -> float:
        return self.slab_energy_cost(monthly_kwh) / max(monthly_kwh, 1e-9)

    def hourly_rate(self, index: pd.DatetimeIndex, monthly_kwh: float) -> np.ndarray:
        """Effective Rs/kWh for each hour (slab average x ToD multiplier)."""
        return self.avg_rate(monthly_kwh) * self.multiplier(index.hour.values)


PRESETS = {
    "Household": Tariff(
        "Domestic slab + ToD (illustrative)", fixed_monthly=130,
        slabs=[(100, 5.0), (300, 9.5), (500, 12.5), (float("inf"), 14.0)],
        tod={"Solar hours (cheaper)": (9, 17, 0.80), "Evening peak": (18, 22, 1.20)}),
    "Commercial (office)": Tariff(
        "Commercial ToD (illustrative)", fixed_monthly=520,
        slabs=[(float("inf"), 13.5)],
        tod={"Solar hours (cheaper)": (9, 17, 0.80), "Evening peak": (18, 22, 1.20)}),
    "Industry (small MSME)": Tariff(
        "Industrial LT ToD (illustrative)", fixed_monthly=1800,
        slabs=[(float("inf"), 9.6)],
        tod={"Solar hours (cheaper)": (9, 17, 0.80), "Evening peak": (18, 22, 1.20),
             "Night (off-peak)": (22, 6, 0.90)}),
}


def monthly_bills(df: pd.DataFrame, tariff: Tariff, col: str = "kwh") -> pd.DataFrame:
    """Bill per calendar month: slab energy charge adjusted for ToD + fixed charge."""
    out = []
    for period, g in df.groupby(df.index.to_period("M")):
        kwh = g[col].sum()
        base = tariff.slab_energy_cost(kwh)
        avg = base / max(kwh, 1e-9)
        tod_adj = float(((tariff.multiplier(g.index.hour.values) - 1) * g[col].values).sum() * avg)
        days = g.index.normalize().nunique()
        out.append(dict(month=period.to_timestamp(), kwh=kwh, energy=base, tod_adj=tod_adj,
                        fixed=tariff.fixed_monthly, total=base + tod_adj + tariff.fixed_monthly, days=days))
    return pd.DataFrame(out).set_index("month")


def co2_kg(kwh: float | np.ndarray, factor: float = GRID_CO2_KG_PER_KWH):
    return np.asarray(kwh) * factor
