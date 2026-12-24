"""Évaluer une simulation : P&L, edge, régularité, drawdown et score sur 100.

L'edge est le P&L moins ce qu'aurait rapporté la position moyenne de la
stratégie, gardée toute l'année (les années vont d'octobre à septembre). Rester
acheteur de l'ES toute l'année rapporte de l'argent, mais l'edge est nul.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

NY = "America/New_York"


@dataclass
class Report:
    metrics: dict
    yearly: pd.DataFrame
    daily: pd.DataFrame
    trades: pd.DataFrame


def contest_year(times) -> np.ndarray:
    t = pd.DatetimeIndex(times)
    return np.where(t.month >= 10, t.year + 1, t.year)


def sharpe(daily: pd.Series) -> float:
    sd = daily.std()
    if not len(daily) or not sd or not math.isfinite(sd):
        return 0.0
    return float(daily.mean() / sd * math.sqrt(252))


def max_drawdown(equity: np.ndarray) -> float:
    return float((np.maximum.accumulate(equity) - equity).max()) if len(equity) else 0.0


def score(m: dict) -> float:
    """Score sur 100.

    50 pts  Sharpe de l'edge quotidien (tous les points à partir de 2)
    20 pts  part des mois où l'edge est positif
    15 pts  part du P&L qui ne vient pas des deux meilleurs trades
    15 pts  drawdown max (tous les points à 0 % du capital, aucun à partir de 10 %)

    Sans edge positif, le score est nul. Des positions encore ouvertes à la fin
    coûtent 10 points.
    """
    if m["edge"] <= 0 or m["sharpe_edge"] <= 0:
        return 0.0

    def clip(x):
        return min(max(x, 0.0), 1.0) if math.isfinite(x) else 0.0

    s = (50 * clip(m["sharpe_edge"] / 2)
         + 20 * clip(m["months_positive_edge"])
         + 15 * clip(1 - m["top2_share"])
         + 15 * clip(1 - m["max_drawdown_pct"] / 10))
    if m["open_at_end"]:
        s -= 10
    return round(max(s, 0.0), 1)


def round_trips(fills: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par trade, d'une position nulle à la suivante. Un ordre qui
    retourne la position (acheteur de 5 -> vendeur de 3) clôt un trade et ouvre le suivant."""
    cols = ["symbol", "side", "open_time", "close_time", "minutes", "max_quantity",
            "pnl", "costs", "forced_exit"]
    out = []
    for sym, f in fills.groupby("symbol", sort=False):
        pos, cur = 0.0, None
        for r in f.itertuples(index=False):
            cost = r.commission + abs((r.exec_price - r.price) * r.quantity)
            left = r.quantity
            while abs(left) > 1e-12:
                if cur is None:
                    cur = {"symbol": sym, "side": int(np.sign(left)), "open_time": r.time_utc,
                           "pnl": 0.0, "costs": 0.0, "max_quantity": 0.0}
                if pos == 0 or np.sign(left) == np.sign(pos):
                    take = left
                else:
                    take = np.sign(left) * min(abs(left), abs(pos))
                share = take / r.quantity
                cur["pnl"] += r.cash_change * share
                cur["costs"] += cost * share
                pos += take
                left -= take
                cur["max_quantity"] = max(cur["max_quantity"], abs(pos))
                if abs(pos) < 1e-9:
                    pos = 0.0
                    cur["close_time"] = r.time_utc
                    cur["forced_exit"] = bool(r.forced)
                    out.append(cur)
                    cur = None
    t = pd.DataFrame(out, columns=cols)
    if len(t):
        held = pd.to_datetime(t["close_time"]) - pd.to_datetime(t["open_time"])
        t["minutes"] = held.dt.total_seconds() / 60
        t = t.sort_values("open_time").reset_index(drop=True)
    return t


def passive_pnl(times, positions, marks) -> np.ndarray:
    """P&L, tick par tick, de la position moyenne de chaque année (pondérée par le temps)."""
    years = contest_year(times)
    dt = np.append(np.diff(times).astype("timedelta64[s]").astype(float), 0.0)
    dpx = np.diff(marks, axis=0, prepend=marks[:1])
    dpx[np.vstack([marks[:1], marks[:-1]]) == 0] = 0.0   # pas de mouvement avant la première cotation

    passive = np.zeros(len(times))
    for y in np.unique(years):
        m = years == y
        if dt[m].sum() > 0:
            avg = (positions[m] * dt[m, None]).sum(axis=0) / dt[m].sum()
            passive[m] = dpx[m] @ avg
    return passive


def evaluate(result) -> Report:
    times, capital = result.tape.times, result.session.capital
    pos, marks = result.positions(), result.marks()
    equity = result.cash() + (pos * marks).sum(axis=1)
    pnl = np.diff(equity, prepend=capital)
    passive = passive_pnl(times, pos, marks)
    edge = pnl - passive

    day = pd.DatetimeIndex(times).tz_localize("UTC").tz_convert(NY).date
    daily = (pd.DataFrame({"pnl": pnl, "edge": edge, "equity": equity}, index=pd.Index(day, name="date"))
             .groupby(level=0).agg({"pnl": "sum", "edge": "sum", "equity": "last"}))
    daily.index = pd.to_datetime(daily.index)

    trades = round_trips(result.fills)
    fills = result.fills
    costs = float((fills["commission"]
                   + ((fills["exec_price"] - fills["price"]) * fills["quantity"]).abs()).sum())

    total = float(equity[-1] - capital)
    top2 = float(trades["pnl"].nlargest(2).sum()) if len(trades) else 0.0
    monthly = daily["edge"].groupby(daily.index.to_period("M")).sum()
    active = monthly[monthly.abs() > 1e-9]
    dt = np.append(np.diff(times).astype("timedelta64[s]").astype(float), 0.0)
    in_market = (dt * (np.abs(pos).sum(axis=1) > 0)).sum() / max(dt.sum(), 1)

    years = contest_year(times)
    rows = []
    for y in np.unique(years):
        m = years == y
        tr = trades[contest_year(pd.to_datetime(trades["open_time"])) == y] if len(trades) else trades
        rows.append({
            "year": int(y),
            "pnl": pnl[m].sum(),
            "passive": passive[m].sum(),
            "edge": edge[m].sum(),
            "sharpe_edge": sharpe(daily["edge"][contest_year(daily.index) == y]),
            "max_drawdown": max_drawdown(equity[m]),
            "trades": len(tr),
            "hit_rate": (tr["pnl"] > 0).mean() if len(tr) else float("nan"),
        })
    yearly = pd.DataFrame(rows).set_index("year")

    nan = float("nan")
    metrics = {
        "mode": result.session.mode,
        "window": f"{result.session.start} -> {result.session.end}",
        "capital": capital,
        "pnl": total,
        "return_pct": 100 * total / capital,
        "passive_pnl": float(passive.sum()),
        "edge": float(edge.sum()),
        "sharpe_pnl": sharpe(daily["pnl"]),
        "sharpe_edge": sharpe(daily["edge"]),
        "max_drawdown": max_drawdown(equity),
        "max_drawdown_pct": 100 * max_drawdown(equity) / capital,
        "costs": costs,
        "trades": len(trades),
        "hit_rate": float((trades["pnl"] > 0).mean()) if len(trades) else nan,
        "avg_trade": float(trades["pnl"].mean()) if len(trades) else nan,
        "avg_minutes_held": float(trades["minutes"].mean()) if len(trades) else nan,
        "top2_share": top2 / total if total > 0 else nan,
        "pnl_without_top2": total - top2,
        "months_positive_edge": float((active > 0).mean()) if len(active) else nan,
        "years_positive_edge": float((yearly["edge"] > 0).mean()),
        "time_in_market_pct": 100 * float(in_market),
        "open_at_end": {k: float(v) for k, v in result.open_at_end.items()},
    }
    metrics["score"] = score(metrics)
    return Report(metrics=metrics, yearly=yearly, daily=daily, trades=trades)
