"""Rejoue le marché tick par tick et passe les ordres pour atteindre les positions demandées par la stratégie.

À chaque tick, la stratégie ne reçoit que les prix, les annonces et les positions
du moment, jamais la suite des données. Les ordres passent au prix du tick plus
les frais. Si le marché est fermé, l'ordre passe à la cotation suivante. Ce qui
est encore ouvert à la fin est fermé.
"""
from __future__ import annotations

import json
import math
import numbers
import sys
import time as _time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.simulator import costs
from src.simulator.api import Session, Tick, TraderBase

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"

WINDOWS = {
    "RUN": ("2010-06-01", "2025-10-01"),
    "SUBMIT": ("2025-10-01", "2026-10-01"),
}
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)



@dataclass
class Tape:
    times: np.ndarray
    symbols: list
    prices: np.ndarray       # (n_ticks, n_symbols), NaN quand le marché n'est pas coté
    news: dict               # indice du tick -> liste de dicts

    def __len__(self):
        return len(self.times)

    @classmethod
    def from_frames(cls, tape: pd.DataFrame, news: pd.DataFrame | None = None) -> "Tape":
        tape = tape.sort_values("time_utc").reset_index(drop=True)
        times = pd.to_datetime(tape["time_utc"]).values.astype("datetime64[ns]")
        symbols = [c for c in tape.columns if c != "time_utc"]
        prices = tape[symbols].to_numpy(dtype="float64")
        by_tick: dict = {}
        if news is not None and len(news):
            nt = pd.to_datetime(news["time_utc"]).values.astype("datetime64[ns]")
            idx = np.searchsorted(times, nt)
            ok = (idx < len(times)) & (times[np.minimum(idx, len(times) - 1)] == nt)
            if not ok.all():
                raise ValueError(f"{(~ok).sum()} news items are not on a tick of the tape")
            for i, body in zip(idx, news["body"]):
                by_tick.setdefault(int(i), []).append(json.loads(body))
        return cls(times, symbols, prices, by_tick)

    @classmethod
    def load(cls, start: str, end: str, folder: Path = PROC) -> "Tape":
        if not (folder / "tape.parquet").exists():
            raise FileNotFoundError(f"{folder / 'tape.parquet'} is missing: "
                                    "build the data first (see src/data/README.md)")
        tape = pd.read_parquet(folder / "tape.parquet")
        news = pd.read_csv(folder / "news.csv")
        t0, t1 = pd.Timestamp(start), pd.Timestamp(end)
        tape = tape[(tape["time_utc"] >= t0) & (tape["time_utc"] < t1)]
        nt = pd.to_datetime(news["time_utc"])
        news = news[(nt >= t0) & (nt < t1)]
        if tape.empty:
            raise ValueError(f"no tick between {start} and {end}")
        return cls.from_frames(tape, news)



TRADE_COLUMNS = ["tick", "time_utc", "symbol", "quantity", "price", "exec_price",
                 "commission", "cash_change", "forced"]


@dataclass
class Result:
    session: Session
    tape: Tape
    fills: pd.DataFrame
    open_at_end: dict = field(default_factory=dict)   # positions encore ouvertes avant la fermeture forcée
    seconds: float = 0.0

    def positions(self) -> np.ndarray:
        delta = np.zeros((len(self.tape), len(self.tape.symbols)))
        if len(self.fills):
            col = {s: j for j, s in enumerate(self.tape.symbols)}
            np.add.at(delta, (self.fills["tick"].to_numpy(),
                              self.fills["symbol"].map(col).to_numpy()),
                      self.fills["quantity"].to_numpy())
        pos = np.cumsum(delta, axis=0)
        pos[np.abs(pos) < 1e-9] = 0.0
        return pos

    def marks(self) -> np.ndarray:
        """Dernier prix connu de chaque symbole à chaque tick, 0 avant sa première cotation."""
        return np.nan_to_num(pd.DataFrame(self.tape.prices).ffill().to_numpy(), nan=0.0)

    def cash(self) -> np.ndarray:
        flow = np.zeros(len(self.tape))
        if len(self.fills):
            np.add.at(flow, self.fills["tick"].to_numpy(), self.fills["cash_change"].to_numpy())
        return self.session.capital + np.cumsum(flow)

    def equity(self) -> np.ndarray:
        return self.cash() + (self.positions() * self.marks()).sum(axis=1)


def run(trader: TraderBase, tape: Tape, mode: str = "RUN", capital: float = 1_000_000,
        cost_multiplier: float = 1.0, progress: bool = False) -> Result:
    t_start = _time.time()
    syms, n = tape.symbols, len(tape)
    first = pd.Timestamp(tape.times[0]).date()
    last = pd.Timestamp(tape.times[-1]).date()
    session = Session(mode=mode, start=first, end=last + timedelta(days=1),
                      symbols=list(syms), capital=float(capital))
    micros = tape.times.astype("datetime64[us]").astype("int64").tolist()

    fills = []
    pos = dict.fromkeys(syms, 0.0)
    wanted: dict = {}                  # demandé mais pas encore exécuté (marché fermé)
    last_px: dict = {}

    def trade(i, symbol, quantity, price, forced=False):
        exec_price, commission, cash = costs.fill(symbol, quantity, price, cost_multiplier)
        fills.append((i, tape.times[i], symbol, quantity, price, exec_price,
                      commission, cash, forced))
        pos[symbol] += quantity

    trader.on_start(session)
    rows = tape.prices.tolist()
    step = max(n // 20, 1)
    for i in range(n):
        prices = {s: v for s, v in zip(syms, rows[i]) if v == v}   # enlève les NaN
        last_px.update(prices)
        tick = Tick(time=EPOCH + timedelta(microseconds=micros[i]),
                    prices=dict(prices),
                    news=[dict(b) for b in tape.news.get(i, ())],
                    positions={s: q for s, q in pos.items() if q})

        asked = trader.on_tick(tick)
        if asked:
            wanted.update(_check(asked, syms))
        for s in [s for s in wanted if s in prices]:
            q = wanted.pop(s) - pos[s]
            if abs(q) > 1e-12:
                trade(i, s, q, prices[s])

        if progress and i % step == 0:
            print(f"\r  {str(tick.time)[:10]}  {100 * i / n:3.0f}%", end="", file=sys.stderr)
    if progress:
        print("\r" + " " * 30 + "\r", end="", file=sys.stderr)

    open_at_end = {s: q for s, q in pos.items() if abs(q) > 1e-9}
    for s, q in open_at_end.items():
        trade(n - 1, s, -q, last_px[s], forced=True)

    return Result(session=session, tape=tape,
                  fills=pd.DataFrame(fills, columns=TRADE_COLUMNS),
                  open_at_end=open_at_end, seconds=_time.time() - t_start)


def _check(asked, symbols) -> dict:
    if not isinstance(asked, dict):
        raise TypeError(f"on_tick must return a dict {{symbol: quantity}} or None, "
                        f"not {type(asked).__name__}")
    out = {}
    for s, q in asked.items():
        if s not in symbols:
            raise ValueError(f"unknown symbol {s!r}: the markets are {symbols}")
        if isinstance(q, bool) or not isinstance(q, numbers.Real) or not math.isfinite(q):
            raise ValueError(f"position for {s} must be a finite number, not {q!r}")
        out[s] = float(q)
    return out
