"""Le modèle le plus simple possible. Il sert à vérifier que tout marche, ce n'est pas une vraie stratégie.

À chaque annonce, il suit l'euro (6E) dans le sens de la première minute :
acheteur si l'euro a monté, vendeur s'il a baissé. Il revient à zéro trente
minutes plus tard.

    python -m src.run --trader traders/example.py --start 2024-01-01 --end 2025-01-01

On peut aussi lancer ce fichier directement (bouton Run de VS Code), il se teste sur 2024.
"""
from datetime import timedelta

from src.simulator.api import TraderBase

SYMBOL = "6E"
SIZE = 100_000                  # 100 000 euros, environ 110 000 $
HOLD = timedelta(minutes=30)


class Trader(TraderBase):

    def on_start(self, session):
        self.prev = {}          # prix au tick précédent
        self.exit_at = None     # heure à laquelle on revient à zéro

    def on_tick(self, tick):
        wanted = None

        # sortie au bout de 30 minutes
        if self.exit_at and tick.time >= self.exit_at:
            wanted, self.exit_at = {SYMBOL: 0}, None

        # entrée : une annonce vient de sortir, et 6E a un prix maintenant et au tick d'avant
        release = any(n["type"] == "release" for n in tick.news)
        now, before = tick.prices.get(SYMBOL), self.prev.get(SYMBOL)
        if release and not self.exit_at and now and before and now != before:
            wanted = {SYMBOL: SIZE if now > before else -SIZE}
            self.exit_at = tick.time + HOLD

        self.prev.update(tick.prices)
        return wanted


if __name__ == "__main__":
    from src.run import main
    main(["--trader", __file__, "--start", "2024-01-01", "--end", "2025-01-01"])
