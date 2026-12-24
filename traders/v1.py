"""v1 : on trade la surprise par rapport au consensus des économistes, comme au concours.

Un chiffre au-dessus du consensus veut dire que les taux vont rester hauts. On
vend alors l'euro, le yen et l'or, avec un stop à 0,2 %, et on sort au bout de
30 minutes. Pourquoi ça perd de l'argent : docs/research.md.

    python -m src.run --trader v1
"""
from __future__ import annotations

from datetime import timedelta

from src.simulator.api import TraderBase

# sens de chaque marché quand un chiffre sort au-dessus du consensus
MARKETS = {"6E": -1, "6J": -1, "GC": -1}
RELEASES = {"CPI", "NFP", "RETAIL", "CORE_PCE"}

HOLD = timedelta(minutes=30)
STOP = 0.002
RISK = 0.001


class Trader(TraderBase):

    def on_start(self, session):
        self.capital = session.capital
        self.open = {}

    def on_tick(self, tick):
        wanted = {}
        self.exits(tick, wanted)
        surprise = self.surprise(tick)
        if surprise:
            self.entries(tick, surprise, wanted)
        return wanted or None

    def surprise(self, tick):
        """+1 si les chiffres de ce tick sont au-dessus du consensus, -1 s'ils sont en dessous,
        0 si on ne trade pas (pas d'annonce, chiffre manquant ou chiffres qui se contredisent)."""
        total = 0
        for n in tick.news:
            if n.get("type") != "release" or n.get("release") not in RELEASES:
                continue
            actual, expected = n.get("actual"), n.get("consensus")
            if actual is None or expected is None or actual == expected:
                continue
            total += 1 if actual > expected else -1
        return (total > 0) - (total < 0)

    def entries(self, tick, surprise, wanted):
        for s, reaction in MARKETS.items():
            price = tick.prices.get(s)
            if not price or s in self.open:
                continue
            side = surprise * reaction
            notional = RISK / STOP * self.capital
            wanted[s] = side * notional / price
            self.open[s] = {"side": side,
                            "stop": price * (1 - side * STOP),
                            "exit_at": tick.time + HOLD}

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
