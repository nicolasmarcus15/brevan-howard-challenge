"""Consensus des économistes pour chaque annonce, tiré du calendrier ForexFactory.

La colonne « Forecast » de ForexFactory donne le consensus. On utilise une
copie publique sur Hugging Face (Ehsanrs2/Forex_Factory_Calendar, licence MIT),
qui va de 2007 à mars 2025. À partir d'avril 2025, le consensus vient de
src/data/consensus_news.csv : les prévisions citées par la presse le jour même
(Reuters, Dow Jones, Bloomberg), avec la source de chaque chiffre.

En plus du chiffre principal, on garde ceux que le marché lit dans la même
annonce : le CPI hors énergie et alimentation, le taux de chômage et les
salaires horaires pour l'emploi, les ventes au détail hors automobile.

    python -m src.data.consensus     # -> data/processed/consensus.csv
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "forexfactory" / "forex_factory_cache.csv"
NEWS = ROOT / "src" / "data" / "consensus_news.csv"
OUT = ROOT / "data" / "processed" / "consensus.csv"
URL = ("https://huggingface.co/datasets/Ehsanrs2/Forex_Factory_Calendar/"
       "resolve/main/forex_factory_cache.csv")

# événement ForexFactory -> (annonce, colonne)
EVENTS = {
    "CPI m/m": ("CPI", "consensus"),
    "Core CPI m/m": ("CPI", "core_consensus"),
    "Non-Farm Employment Change": ("NFP", "consensus"),
    "Unemployment Rate": ("NFP", "unemployment_consensus"),
    "Average Hourly Earnings m/m": ("NFP", "ahe_consensus"),
    "Core PCE Price Index m/m": ("CORE_PCE", "consensus"),
    "Retail Sales m/m": ("RETAIL", "consensus"),
    "Core Retail Sales m/m": ("RETAIL", "core_consensus"),
}
COLUMNS = ["consensus", "core_consensus", "unemployment_consensus", "ahe_consensus"]


def number(text):
    """'0.4%' -> 0.4, '143K' -> 143, '-1.2M' -> -1200, '' -> None"""
    if not isinstance(text, str) or not text.strip():
        return None
    t = text.strip().replace("%", "").replace(",", "")
    scale = {"K": 1, "M": 1000, "B": 1e6}.get(t[-1], None)
    if scale is not None:
        t = t[:-1]
    try:
        return float(t) * (scale or 1)
    except ValueError:
        return None


def main():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {URL}")
        urllib.request.urlretrieve(URL, RAW)
    ff = pd.read_csv(RAW)
    ff = ff[(ff["Currency"] == "USD") & ff["Event"].isin(EVENTS)]
    long = pd.DataFrame({
        "release": ff["Event"].map(lambda e: EVENTS[e][0]),
        "column": ff["Event"].map(lambda e: EVENTS[e][1]),
        "date": ff["DateTime"].str[:10],     # date locale de l'annonce, telle qu'affichée
        "value": ff["Forecast"].map(number),
    }).dropna(subset=["value"]).drop_duplicates(["release", "date", "column"])
    out = long.pivot(index=["release", "date"], columns="column", values="value")
    out = out.reindex(columns=COLUMNS).dropna(subset=["consensus"])
    if NEWS.exists():
        out = add_news(out)
    out = out.reset_index().sort_values(["date", "release"])
    out.to_csv(OUT, index=False)
    print(f"{len(out)} releases with a consensus, {out['date'].min()} to {out['date'].max()} -> {OUT}")


def add_news(ff):
    """Prévisions de la presse là où ForexFactory n'a rien. Là où on a les deux, affiche combien sont identiques."""
    news = pd.read_csv(NEWS).dropna(subset=["consensus"])
    news = news.pivot(index=["release", "date"], columns="field", values="consensus").reindex(columns=COLUMNS)
    both = ff.index.intersection(news.index)
    a, b = ff.loc[both].stack(), news.loc[both].stack()
    common = a.index.intersection(b.index)
    same = (a[common] - b[common]).abs() < 1e-9
    print(f"press vs ForexFactory: {same.sum()} of {len(common)} values identical on {len(both)} common releases")
    for idx in common[~same.to_numpy()]:
        print(f"    {idx}: ForexFactory {a[idx]}, press {b[idx]}")
    return pd.concat([ff, news.drop(both)])


if __name__ == "__main__":
    main()
