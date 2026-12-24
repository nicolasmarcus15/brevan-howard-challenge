"""Construit les données que rejoue le simulateur : les prix et les annonces.

Un tick toutes les 5 minutes, et toutes les minutes de 8h00 à 10h30 (heure de
New York) les matins d'annonce. L'heure d'un tick est la fin de sa barre, donc
son prix est déjà connu à cette heure-là. Les chiffres arrivent au premier tick
après 8h30, la prévision house cinq jours ouvrés avant.

    python -m src.data.tape     # -> data/processed/tape.parquet, news.csv
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
SYMBOLS = ["6E", "6J", "GC", "CL", "ES", "NQ"]

START = pd.Timestamp("2010-06-01")
END = pd.Timestamp("2026-10-01")          # fin de l'année SUBMIT (septembre 2026)
STALE = pd.Timedelta(minutes=30)          # un prix plus ancien n'est pas repris dans le tick
NY = "America/New_York"

# chiffres publiés avec le chiffre principal, envoyés dans la même annonce
DETAILS = {"CPI": ("core",), "RETAIL": ("core",), "NFP": ("unemployment", "ahe")}


def tick_times(release_days) -> pd.DatetimeIndex:
    """Un tick toutes les 5 minutes, et toutes les minutes de 8h00 à 10h30 les jours d'annonce."""
    coarse = pd.date_range(START, END, freq="5min")
    fine = []
    for day in release_days:
        a = pd.Timestamp(f"{day} 08:01").tz_localize(NY).tz_convert("UTC").tz_localize(None)
        fine.append(pd.date_range(a, a + pd.Timedelta(minutes=149), freq="1min"))
    return coarse.union(pd.DatetimeIndex(np.concatenate(fine)) if fine else coarse)


def main():
    events = pd.read_csv(PROC / "events.csv")
    if (PROC / "consensus.csv").exists():
        events = events.merge(pd.read_csv(PROC / "consensus.csv"), on=["release", "date"], how="left")
    for col in ["consensus"] + [f"{f}_consensus" for fields in DETAILS.values() for f in fields]:
        if col not in events:
            events[col] = np.nan
    t_rel = pd.to_datetime(events["time_utc"])
    events = events[(t_rel >= START) & (t_rel < END)]
    times = tick_times(sorted(set(events["date"])))
    tape = pd.DataFrame({"time_utc": times})

    for sym in SYMBOLS:
        px = pd.read_parquet(PROC / "prices" / f"{sym}.parquet", columns=["time_utc", "close"])
        # une barre d'une minute qui ouvre à t est complète (et connue) à t + 1 minute
        px = px.assign(known_at=px["time_utc"] + pd.Timedelta(minutes=1))[["known_at", "close"]]
        merged = pd.merge_asof(tape[["time_utc"]], px, left_on="time_utc",
                               right_on="known_at", direction="backward")
        fresh = (merged["time_utc"] - merged["known_at"]) <= STALE
        tape[sym] = merged["close"].where(fresh)
        print(f"  {sym}: quoted on {fresh.mean():.0%} of ticks")

    tape = tape[tape[SYMBOLS].notna().any(axis=1)].reset_index(drop=True)
    tape.to_parquet(PROC / "tape.parquet", index=False)
    print(f"{len(tape):,} ticks -> {PROC / 'tape.parquet'}")

    t = tape["time_utc"].values
    def next_tick(ts: str):
        i = np.searchsorted(t, np.datetime64(pd.Timestamp(ts)), side="right")
        return pd.Timestamp(t[i]) if i < len(t) else None

    news = []
    for _, e in events.iterrows():
        common = {"release": e["release"], "period": e["period"]}
        ft = next_tick(e["forecast_time_utc"])
        if ft is not None and START <= pd.Timestamp(e["forecast_time_utc"]):
            news.append({"time_utc": ft, "body": json.dumps(
                {"type": "forecast", **common, "house": e["house"]})})
        rt = next_tick(e["time_utc"])
        if rt is not None:
            body = {"type": "release", **common, "actual": e["actual"],
                    "house": e["house"], "consensus": e["consensus"],
                    "previous": e["previous"]}
            for f in DETAILS.get(e["release"], ()):
                body[f] = e[f]
                body[f"{f}_consensus"] = e[f"{f}_consensus"]
            body = {k: (None if isinstance(v, float) and np.isnan(v) else v)
                    for k, v in body.items()}
            news.append({"time_utc": rt, "body": json.dumps(body)})
    news = pd.DataFrame(news).sort_values("time_utc")
    news.to_csv(PROC / "news.csv", index=False)
    print(f"{len(news):,} news items -> {PROC / 'news.csv'}")


if __name__ == "__main__":
    main()
