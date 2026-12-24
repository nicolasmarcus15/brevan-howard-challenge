"""
Télécharge les prix minute par minute de HistData.com (gratuits) et les range par symbole.

Au concours, on tradait sur des futures du CME. Leur historique minute par minute est
payant, donc on prend les instruments gratuits les plus proches, cotés presque
24 heures sur 24 (ils bougent donc à 8h30 à New York) :

    symbole   équivalent gratuit   remarque
    6E  euro          EURUSD       même sous-jacent
    6J  yen           USDJPY       converti en dollars pour 10 000 ¥, comme 6J
    GC  or            XAUUSD       or au comptant
    CL  pétrole WTI   BCOUSD       CFD sur le Brent (pas de WTI chez HistData de janvier 2024 à mai 2026)
    ES  S&P 500       SPXUSD       CFD sur indice
    NQ  Nasdaq 100    NSXUSD       CFD sur indice

Pas de source gratuite pour les futures sur les obligations d'État américaines
(ZT, ZF, ZN, ZB), le cuivre (HG) et le Russell (RTY).

La documentation de HistData dit que ses horaires sont à l'heure d'hiver de New
York toute l'année (UTC-5). C'est faux, ils suivent aussi l'heure d'été. On
convertit donc depuis America/New_York vers UTC.

Usage :
    python -m src.data.prices        # writes data/processed/prices/<SYM>.parquet
"""
from __future__ import annotations

import io
import re
import socket
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import date
from http.cookiejar import CookieJar
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "histdata"
OUT = ROOT / "data" / "processed" / "prices"

PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{pair}/{period}"
GET = "https://www.histdata.com/get.php"

SYMBOLS = {          # symbole du concours -> paire HistData
    "6E": "EURUSD",
    "6J": "USDJPY",
    "GC": "XAUUSD",
    "CL": "BCOUSD",   # WTIUSD a un trou de 2024 à mai 2026
    "ES": "SPXUSD",
    "NQ": "NSXUSD",
}
FIRST_YEAR = 2010
LAST_FULL_YEAR = 2025   # les années suivantes n'existent qu'en fichiers mensuels
LAST_MONTH = date(2026, 11, 1)

socket.setdefaulttimeout(60)


def periods():
    """'2010' ... '2025', puis '2026/1' ... '2026/11'."""
    for y in range(FIRST_YEAR, LAST_FULL_YEAR + 1):
        yield str(y)
    m = date(LAST_FULL_YEAR + 1, 1, 1)
    while m <= LAST_MONTH:
        yield f"{m.year}/{m.month}"
        m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)


def download(pair: str, period: str) -> Path | None:
    """Télécharge un zip (une année ou un mois), gardé en cache dans data/raw/histdata/."""
    path = RAW / f"{pair}_{period.replace('/', '-')}.zip"
    if path.exists():
        return path
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    opener.addheaders = [("User-Agent", "Mozilla/5.0")]
    page_url = PAGE.format(pair=pair.lower(), period=period)
    for attempt in range(4):
        try:
            html = opener.open(page_url, timeout=60).read().decode("utf-8", "ignore")
            form = dict(re.findall(r'name="(tk|date|datemonth|platform|timeframe|fxpair)"'
                                   r'[^>]*value="([^"]*)"', html))
            if not form.get("tk"):
                print(f"  {pair} {period}: not available")
                return None
            req = urllib.request.Request(GET, data=urllib.parse.urlencode(form).encode(),
                                         headers={"Referer": page_url})
            data = opener.open(req, timeout=120).read()
            zipfile.ZipFile(io.BytesIO(data))  # erreur si ce n'est pas un zip
            RAW.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            print(f"  {pair} {period}: {len(data) / 1e6:.1f} MB")
            time.sleep(1)  # pour ne pas surcharger un service gratuit
            return path
        except Exception as exc:
            print(f"  {pair} {period}: retry ({exc})")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"HistData failed for {pair} {period}")


def read_zip(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        df = pd.read_csv(z.open(name), sep=";", header=None,
                         names=["t", "open", "high", "low", "close", "volume"])
    # heure de New York (avec l'heure d'été) -> UTC. L'heure qui se répète au
    # passage à l'heure d'hiver est ambiguë, on enlève ces barres.
    t = (pd.to_datetime(df["t"], format="%Y%m%d %H%M%S")
         .dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
         .dt.tz_convert("UTC").dt.tz_localize(None))
    out = pd.DataFrame({"time_utc": t, "open": df["open"], "high": df["high"],
                        "low": df["low"], "close": df["close"]})
    return out.dropna(subset=["time_utc"])


def build(symbol: str, pair: str) -> pd.DataFrame:
    frames = [read_zip(p) for p in (download(pair, per) for per in periods()) if p]
    df = (pd.concat(frames).drop_duplicates("time_utc")
          .sort_values("time_utc").reset_index(drop=True))
    if symbol == "6J":
        # 6J est coté en dollars pour 10 000 ¥ : on inverse USD/JPY (le haut et le bas s'échangent)
        o, h, l, c = (10_000 / df[k] for k in ("open", "low", "high", "close"))
        df["open"], df["high"], df["low"], df["close"] = o, h, l, c
    for k in ("open", "high", "low", "close"):
        df[k] = df[k].astype("float64")
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for symbol, pair in SYMBOLS.items():
        print(f"{symbol} ({pair})")
        df = build(symbol, pair)
        df.to_parquet(OUT / f"{symbol}.parquet", index=False)
        print(f"  {len(df):,} bars, {df.time_utc.iloc[0]} to {df.time_utc.iloc[-1]}")


if __name__ == "__main__":
    main()
