"""Vérifie les données construites. À lancer après src.data.tape.

Le plus important est l'heure : si les horaires sont justes, le plus gros
mouvement d'une minute d'un matin d'annonce tombe sur le tick qui porte
l'annonce (8h31 à New York).

Usage :
    python -m src.data.check
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

PROC = Path(__file__).resolve().parents[2] / "data" / "processed"
SUBMIT_START = pd.Timestamp("2025-10-01")


def main():
    tape = pd.read_parquet(PROC / "tape.parquet").set_index("time_utc")
    news = pd.read_csv(PROC / "news.csv", parse_dates=["time_utc"])
    body = news["body"].map(json.loads)
    news["type"] = body.map(lambda b: b["type"])
    news["release"] = body.map(lambda b: b["release"])
    rel = news[news["type"] == "release"]

    # 1) le saut doit tomber sur le tick de l'annonce, en été comme en hiver
    moves = np.log(tape).diff().abs()
    rows = []
    for t in rel["time_utc"]:
        i = tape.index.get_loc(t)
        dst = bool(t.tz_localize("UTC").tz_convert("America/New_York").dst())
        for off in (-2, -1, 0, 1, 2):
            if 0 <= i + off < len(tape):
                rows.append({"summer": dst, "offset": off, **moves.iloc[i + off].to_dict()})
    table = (pd.DataFrame(rows).groupby(["summer", "offset"]).median() * 1e4).round(1)
    print("Median |1-minute move| in basis points; offset 0 = release tick")
    print(table.to_string(), "\n")
    for summer in (False, True):
        t = table.loc[summer]
        ok = (t.loc[0] > 2 * t.loc[-1]).all()
        print(f"{'summer' if summer else 'winter'} timing: {'OK' if ok else 'PROBLEM'}")

    # 2) nombre d'annonces par période
    window = np.where(rel["time_utc"] >= SUBMIT_START, "SUBMIT", "RUN")
    print("\nReleases per window:")
    print(pd.crosstab(rel["release"], window, margins=True).to_string())

    # 3) ticks dans l'ordre, et chaque annonce tombe sur un tick
    assert tape.index.is_monotonic_increasing, "ticks out of order"
    assert news["time_utc"].isin(tape.index).all(), "news on a missing tick"
    print("\nTape:", tape.index[0], "->", tape.index[-1], f"({len(tape):,} ticks)")


if __name__ == "__main__":
    main()
