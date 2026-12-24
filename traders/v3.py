"""v3 : v2, en lisant toute l'annonce (inflation sous-jacente, chômage, salaires,
révisions) et en adaptant la taille de chaque trade à la force de la surprise.

Comment elle a été construite, ce qui a été essayé et les résultats : docs/research.md.

    python -m src.run --trader v3
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from src.simulator.api import TraderBase


@dataclass
class Surprise:
    sign: Optional[int]          # +1 plus fort que prévu, -1 plus faible, 0 conforme, None inconnu
    strength: float = 0.0        # en nombre de surprises habituelles
    parts: Dict[str, float] = field(default_factory=dict)

    @property
    def known(self) -> bool:
        return self.sign is not None


class SurpriseReader:
    """Résume les chiffres d'une annonce en une seule surprise.

    Chaque chiffre est comparé à son consensus tel qu'il est publié (le marché
    lit 0,3 %, pas 0,26 %), puis divisé par la taille habituelle de ses propres
    surprises, pour pouvoir additionner 50 000 emplois et 0,1 point de chômage.
    """

    history = 60           # nombre de surprises passées qui servent d'échelle
    min_history = 6
    cap = 3.0

    def __init__(self, weights, revisions, rounding=True):
        self.weights = weights
        self.revisions = revisions
        self.rounding = rounding
        self.past = {}           # (annonce, champ) -> |chiffre - consensus| passés
        self.last_print = {}     # annonce -> dernier chiffre principal, tel que publié la première fois

    def read(self, news: List[dict]) -> Surprise:
        total, parts = 0.0, {}
        for n in news:
            name = n["release"]
            for f, weight in self.weights.get(name, {}).items():
                gap = self.gap(n, f)
                if gap is None:
                    continue
                z = self.scaled(name, f, gap)
                parts[f"{name}.{f}"] = round(z, 2)
                total += weight * z
        for n in news:
            if n.get("actual") is not None:
                self.last_print[n["release"]] = n["actual"]
        if not parts:
            return Surprise(None)
        return Surprise((total > 0) - (total < 0), abs(total), parts)

    def gap(self, n, f):
        actual = n.get(f)
        consensus = n.get("consensus" if f == "actual" else f"{f}_consensus")
        if actual is None or consensus is None:
            return None
        if self.rounding:
            actual = round(actual, 1)      # les consensus ont tous une décimale
        gap = actual - consensus
        if f == "actual" and n["release"] in self.revisions:
            gap += self.revisions[n["release"]] * self.revision(n)
        return gap

    def revision(self, n):
        """De combien le chiffre du mois dernier a été révisé depuis sa publication."""
        before, now = self.last_print.get(n["release"]), n.get("previous")
        if before is None or now is None:
            return 0.0
        return now - before

    def scaled(self, name, f, gap):
        past = self.past.setdefault((name, f), [])
        usual = statistics.mean(past[-self.history:]) if len(past) >= self.min_history else 0
        past.append(abs(gap))
        if usual == 0:
            return float((gap > 0) - (gap < 0))
        return max(-self.cap, min(self.cap, gap / usual))


class FirstMinutes:
    """Taille habituelle du mouvement de la première minute les matins d'annonce, par marché."""

    window = 100
    min_history = 10
    default = {"6E": 0.0006, "6J": 0.0008, "GC": 0.0011, "CL": 0.0015, "ES": 0.0008, "NQ": 0.0010}

    def __init__(self):
        self.seen: Dict[str, List[float]] = {}

    def usual(self, symbol, release=None):
        past = self.seen.get(symbol, [])
        if len(past) < self.min_history:
            return self.default.get(symbol, 0.001)
        return statistics.median(past[-self.window:])

    def add(self, symbol, move, release=None):
        self.seen.setdefault(symbol, []).append(abs(move))


@dataclass
class Position:
    symbol: str
    side: int                    # +1 acheteur, -1 vendeur
    quantity: float
    entry: float
    stop: float                  # le prix juste avant l'annonce
    opened: datetime
    exit_at: datetime
    first_move: float
    release: str

    def gain(self, price):
        return (price / self.entry - 1) * self.side

    def check(self, price, now) -> Optional[str]:
        """Pourquoi fermer la position maintenant, ou None."""
        if (price - self.stop) * self.side <= 0:
            return "stop"
        if now >= self.exit_at:
            return "time"
        return None


class Journal:
    """Une ligne par trade, et une par grosse première minute qu'on n'a pas suivie."""

    def __init__(self):
        self.trades: List[dict] = []
        self.skipped: List[dict] = []
        self._open: Dict[str, dict] = {}

    def opened(self, pos: Position, surprise: Surprise, usual: float):
        row = {
            "opened": pos.opened, "symbol": pos.symbol, "release": pos.release,
            "side": pos.side, "quantity": pos.quantity, "entry": pos.entry,
            "stop": pos.stop, "first_move_x": round(pos.first_move / usual, 2),
            "surprise": surprise.sign, "strength": round(surprise.strength, 2),
            "parts": surprise.parts,
        }
        self._open[pos.symbol] = row

    def closed(self, pos: Position, price, now, reason):
        row = self._open.pop(pos.symbol)
        row.update(closed=now, exit=price, reason=reason,
                   gross_pnl=pos.quantity * (price - pos.entry))
        self.trades.append(row)

    def skip(self, now, symbol, release, move_x, why):
        self.skipped.append({"time": now, "symbol": symbol, "release": release,
                             "first_move_x": round(move_x, 2), "why": why})

    def frame(self):
        import pandas as pd
        return pd.DataFrame(self.trades)


class Trader(TraderBase):

    # sens de chaque marché quand les chiffres américains sortent plus forts que prévu
    markets = {"6J": -1, "GC": -1}
    releases = {"CPI", "NFP", "RETAIL"}

    # ce que le marché lit dans chaque annonce, et avec quel poids
    weights = {
        "CPI": {"actual": 0.4, "core": 0.6},
        "NFP": {"actual": 0.5, "unemployment": -0.3, "ahe": 0.2},
        "RETAIL": {"actual": 0.5, "core": 0.5},
    }
    revisions = {"NFP": 1.0}     # la révision du mois dernier compte autant que le nouveau chiffre
    rounding = True
    skip_in_line = True

    threshold = 2.0              # en multiple du mouvement habituel de la première minute
    hold = timedelta(minutes=30)
    risk = 0.005                 # part du capital perdue si le stop est touché
    conviction = (0.5, 1.5)      # bornes du multiplicateur de risque, selon la surprise
    max_leverage = 5.0           # notionnel maximum par marché, en multiple du capital

    def on_start(self, session):
        self.capital = session.capital
        self.reader = SurpriseReader(self.weights, self.revisions, self.rounding)
        self.first_minutes = FirstMinutes()
        self.journal = Journal()
        self.open: Dict[str, Position] = {}
        self.prev: Dict[str, float] = {}
        self.prev_time = None

    def on_tick(self, tick):
        wanted = {}
        self.manage(tick, wanted)
        news = [n for n in tick.news
                if n.get("type") == "release" and n.get("release") in self.releases]
        if news:
            surprise = self.reader.read(news)
            if self.just_after(tick):
                self.react(tick, news, surprise, wanted)
        self.prev.update(tick.prices)
        self.prev_time = tick.time
        return wanted or None

    def just_after(self, tick):
        """Le tick précédent est la minute juste avant l'annonce. Le mouvement mesuré
        est donc la réaction, et pas un écart après un jour férié."""
        return self.prev_time is not None and tick.time - self.prev_time <= timedelta(minutes=2)

    def react(self, tick, news, surprise, wanted):
        release = "+".join(sorted(n["release"] for n in news))
        moves = {}
        for symbol in self.markets:
            now, before = tick.prices.get(symbol), self.prev.get(symbol)
            if now and before:
                moves[symbol] = now / before - 1

        for symbol, move in moves.items():
            usual = self.first_minutes.usual(symbol, release)
            self.first_minutes.add(symbol, move, release)
            if symbol in self.open or abs(move) <= self.threshold * usual:
                continue
            side = 1 if move > 0 else -1
            why = self.reason_to_skip(symbol, side, surprise, moves)
            if why:
                self.journal.skip(tick.time, symbol, release, abs(move) / usual, why)
                continue
            self.enter(tick, symbol, side, abs(move), usual, surprise, release, wanted)

    def reason_to_skip(self, symbol, side, surprise, moves) -> Optional[str]:
        if surprise.sign == 0 and self.skip_in_line:
            return "in line"
        if surprise.sign and side != self.markets[symbol] * surprise.sign:
            return "against the numbers"
        return None

    def size(self, price, move, surprise):
        risk = self.risk
        if surprise.sign:
            low, high = self.conviction
            risk *= max(low, min(high, surprise.strength))
        notional = min(risk * self.capital / move, self.max_leverage * self.capital)
        return notional / price

    def enter(self, tick, symbol, side, move, usual, surprise, release, wanted):
        price, before = tick.prices[symbol], self.prev[symbol]
        quantity = side * self.size(price, move, surprise)
        pos = Position(symbol, side, quantity, price, before,
                       tick.time, tick.time + self.hold, move, release)
        self.open[symbol] = pos
        wanted[symbol] = quantity
        self.journal.opened(pos, surprise, usual)

    def manage(self, tick, wanted):
        for symbol, pos in list(self.open.items()):
            price = tick.prices.get(symbol)
            if price is None:
                continue
            reason = pos.check(price, tick.time)
            if reason:
                self.close(pos, price, tick.time, reason, wanted)

    def close(self, pos, price, now, reason, wanted):
        wanted[pos.symbol] = 0
        self.journal.closed(pos, price, now, reason)
        del self.open[pos.symbol]


if __name__ == "__main__":
    from src.run import main
    main(["--trader", __file__])
