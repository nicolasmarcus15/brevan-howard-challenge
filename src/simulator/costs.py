"""Frais de transaction, en points de base du prix : la moitié de l'écart achat-vente plus une commission.

Un aller-retour coûte 2 * (half_spread + commission), soit 1,4 pb sur 6E. Ce
sont des estimations, un peu au-dessus de l'écart habituel d'un tick sur les futures.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Cost:
    half_spread_bps: float
    commission_bps: float

    @property
    def round_trip_bps(self) -> float:
        return 2 * (self.half_spread_bps + self.commission_bps)


COSTS = {
    "6E": Cost(0.5, 0.2),
    "6J": Cost(0.5, 0.2),
    "GC": Cost(1.0, 0.2),
    "CL": Cost(2.0, 0.2),   # CFD sur le Brent, écart plus large
    "ES": Cost(0.5, 0.2),
    "NQ": Cost(1.0, 0.2),
}
DEFAULT = Cost(2.0, 0.2)


def cost_of(symbol: str) -> Cost:
    return COSTS.get(symbol, DEFAULT)


def fill(symbol: str, quantity: float, price: float, multiplier: float = 1.0) -> tuple:
    """Renvoie (exec_price, commission, cash_change) pour une quantité signée."""
    c = cost_of(symbol)
    side = 1 if quantity > 0 else -1
    exec_price = price * (1 + side * multiplier * c.half_spread_bps / 1e4)
    commission = abs(quantity) * price * multiplier * c.commission_bps / 1e4
    cash_change = -quantity * exec_price - commission
    return exec_price, commission, cash_change
