"""v2 : suivre les grosses premières minutes du yen et de l'or, quand elles vont
dans le sens de la surprise par rapport au consensus. v3 lit l'annonce plus en
détail. Résultats et idées testées : docs/research.md.

    python -m src.run --trader v2
"""
from __future__ import annotations

import statistics
from datetime import timedelta

from src.simulator.api import TraderBase

# sens de chaque marché quand un chiffre sort au-dessus du consensus
MARKETS = {"6J": -1, "GC": -1}
RELEASES = {"CPI", "NFP", "RETAIL"}

THRESHOLD = 2.0                 # en multiple du mouvement habituel de la première minute
HOLD = timedelta(minutes=30)
RISK = 0.005                    # part du capital perdue si le stop est touché
MAX_LEVERAGE = 5.0              # notionnel maximum par marché, en multiple du capital

# mouvement habituel de la première minute, en attendant d'avoir vu MIN_HISTORY annonces
DEFAULT_MOVE = {"6J": 0.0008, "GC": 0.0011}
MIN_HISTORY = 10


class Trader(TraderBase):

    def on_start(self, session):
        self.capital = session.capital
        self.prev = {}
        self.prev_time = None
        self.moves = {s: [] for s in MARKETS}
        self.open = {}

    def on_tick(self, tick):
        wanted = {}
        self.exits(tick, wanted)
        if self.first_minute_of_release(tick):
            self.entries(tick, self.surprise(tick), wanted)
        self.prev.update(tick.prices)
        self.prev_time = tick.time
        return wanted or None

    def first_minute_of_release(self, tick):
        """Une annonce vient de sortir et le tick précédent est la minute juste avant.
        Le mouvement mesuré est donc la réaction, et pas un écart après un week-end."""
        released = {n.get("release") for n in tick.news if n.get("type") == "release"}
        just_before = self.prev_time is not None and tick.time - self.prev_time <= timedelta(minutes=2)
        return bool(released & RELEASES) and just_before

    def surprise(self, tick):
        """+1 au-dessus du consensus, -1 en dessous, 0 si les chiffres se contredisent
        ou tombent pile, None si on n'a pas le consensus."""
        total, known = 0, False
        for n in tick.news:
            if n.get("type") != "release" or n.get("release") not in RELEASES:
                continue
            actual, consensus = n.get("actual"), n.get("consensus")
            if actual is None or consensus is None:
                continue
            known = True
            total += (actual > consensus) - (actual < consensus)
        return ((total > 0) - (total < 0)) if known else None

    def usual_move(self, s):
        past = self.moves[s]
        if len(past) < MIN_HISTORY:
            return DEFAULT_MOVE.get(s, 0.001)
        return statistics.median(past[-100:])

    def entries(self, tick, surprise, wanted):
        for s, reaction in MARKETS.items():
            now, before = tick.prices.get(s), self.prev.get(s)
            if not now or not before:
                continue
            move = now / before - 1
            big = abs(move) > THRESHOLD * self.usual_move(s)
            self.moves[s].append(abs(move))
            side = 1 if move > 0 else -1
            if s in self.open or not big:
                continue
            if surprise is not None and side != reaction * surprise:
                continue

            notional = min(RISK * self.capital / abs(move), MAX_LEVERAGE * self.capital)
            wanted[s] = side * notional / now
            self.open[s] = {"side": side, "stop": before, "exit_at": tick.time + HOLD}

    def exits(self, tick, wanted):
        for s, p in list(self.open.items()):
            price = tick.prices.get(s)
            if price is None:
                continue
            stopped = (price - p["stop"]) * p["side"] <= 0
            if stopped or tick.time >= p["exit_at"]:
                wanted[s] = 0
                del self.open[s]


if __name__ == "__main__":
    from src.run import main
    main(["--trader", __file__])
