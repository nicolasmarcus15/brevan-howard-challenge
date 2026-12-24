"""Prévision house : moyenne des 3 derniers chiffres publiés, connus cinq jours
ouvrés avant l'annonce. Volontairement naïve, comme celle du concours.

    python -m src.data.forecast     # releases.csv -> events.csv
"""
from __future__ import annotations

from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from pandas.tseries.offsets import BDay

ROOT = Path(__file__).resolve().parents[2]
IN = ROOT / "data" / "processed" / "releases.csv"
OUT = ROOT / "data" / "processed" / "events.csv"

LOOKBACK = 3          # nombre de chiffres passés dans la moyenne
LEAD_DAYS = 5         # prévision envoyée 5 jours ouvrés avant l'annonce
NY = ZoneInfo("America/New_York")


def main():
    rel = pd.read_csv(IN, parse_dates=["date"])
    out = []
    for name, grp in rel.groupby("release"):
        grp = grp.sort_values("date").reset_index(drop=True)
        for i, row in grp.iterrows():
            sent = (row["date"] - BDay(LEAD_DAYS)).date()
            known = grp[(grp["date"].dt.date < sent) & grp["actual"].notna()]
            if len(known) < LOOKBACK:
                continue
            house = round(known["actual"].iloc[-LOOKBACK:].mean(), 2)
            sent_utc = (datetime.combine(sent, time(8, 30), tzinfo=NY)
                        .astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"))
            out.append({**row.to_dict(), "house": house, "forecast_time_utc": sent_utc})
    df = pd.DataFrame(out).sort_values("time_utc")
    df["date"] = df["date"].dt.date
    df.to_csv(OUT, index=False)
    print(f"{len(df)} events with a house forecast -> {OUT}")


if __name__ == "__main__":
    main()
