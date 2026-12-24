"""Ce que reçoit et renvoie une stratégie.

    class Trader(TraderBase):
        def on_tick(self, tick):
            if tick.news:
                return {"6E": -100_000}   # vendre 100 000 euros
            return None                   # garder les positions telles quelles
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class Tick:
    """
    time       datetime UTC, fin de la barre
    prices     {symbole: prix}, seulement les marchés cotés à cet instant
    news       liste de dicts, vide la plupart du temps :
                 {"type": "release", "release": "CPI", "period": "2024-05",
                  "actual": 0.01, "house": 0.38, "consensus": 0.1, "previous": 0.31,
                  "core": 0.16, "core_consensus": 0.3}
                 {"type": "forecast", "release": "CPI", "period": "2024-05", "house": 0.38}
               "consensus" est la prévision des économistes. CPI et RETAIL ont
               aussi "core", NFP "unemployment" et "ahe", chacun avec son
               "_consensus". Toute valeur peut être None.
    positions  {symbole: quantité} détenue en ce moment
    """
    time: datetime
    prices: Dict[str, float]
    news: List[dict] = field(default_factory=list)
    positions: Dict[str, float] = field(default_factory=dict)

    @property
    def ny(self) -> datetime:
        return self.time.astimezone(NY)


@dataclass(frozen=True)
class Session:
    mode: str
    start: date
    end: date            # exclu
    symbols: List[str]
    capital: float


class TraderBase:

    def on_start(self, session: Session) -> None:
        pass

    def on_tick(self, tick: Tick) -> Optional[Dict[str, float]]:
        """Renvoie les positions voulues {symbole: quantité signée}, ou None.

        La quantité est en unités du prix (notionnel = quantité * prix).
        Un symbole absent garde sa position, 0 la ferme.
        """
        return None
