"""Télécharge les statistiques américaines (premier chiffre publié) et leurs dates de publication depuis ALFRED.

ALFRED garde toutes les versions successives d'une série de la FRED. La date de
publication du mois t est celle de la première version qui contient le mois t,
et "actual" est calculé à partir de cette version. C'est donc le chiffre publié
ce jour-là, et pas une révision faite plus tard.
Pas besoin de clé d'API. Les téléchargements sont gardés en cache dans data/raw/alfred/.

    python -m src.data.releases     # -> data/processed/releases.csv
"""
from __future__ import annotations

import csv
import io
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "raw" / "alfred"
OUT = ROOT / "data" / "processed" / "releases.csv"

VINTAGES_URL = "https://alfred.stlouisfed.org/series/downloaddata?seid={series}"
DATA_URL = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={ids}&vintage_date={dates}"
MAX_COLUMNS = 12                  # ALFRED renvoie au plus 12 colonnes par requête
NY = ZoneInfo("America/New_York")

FIRST_VINTAGE = date(2009, 1, 1)  # 2009 sert à la prévision house avant juin 2010


@dataclass(frozen=True)
class Release:
    name: str           # nom utilisé dans les annonces du concours ("CPI", "NFP", ...)
    series: str         # série ALFRED qui donne le chiffre principal et la date
    transform: str      # "pct" : variation mensuelle en %, "diff" : variation du niveau, "level" : niveau
    extras: tuple = ()  # (champ, série, transformation) publiés le même matin


RELEASES = [
    Release("CPI", "CPIAUCSL", "pct",
            extras=(("core", "CPILFESL", "pct"),)),        # hors énergie et alimentation
    Release("CORE_PCE", "PCEPILFE", "pct"),
    Release("RETAIL", "RSAFS", "pct",
            extras=(("core", "RSFSXMV", "pct"),)),         # hors automobile
    Release("NFP", "PAYEMS", "diff",
            extras=(("unemployment", "UNRATE", "level"),
                    ("ahe", "CES0500000003", "pct"))),
]


def get(url: str, path: Path) -> str | None:
    if path.exists():
        return path.read_text()
    for attempt in range(5):
        try:
            req = urllib.request.Request(url)  # agent Python par défaut, ALFRED bloque ceux qui imitent un navigateur
            with urllib.request.urlopen(req, timeout=60) as resp:
                text = resp.read().decode()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            return text
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt == 4:
                raise RuntimeError(f"download failed: {url}: {exc}")
            time.sleep(5 * (attempt + 1))
        except Exception as exc:
            if attempt == 4:
                raise RuntimeError(f"download failed: {url}: {exc}")
            time.sleep(5 * (attempt + 1))


def vintage_dates(series: str) -> list:
    """Toutes les dates de publication et de révision d'une série, lues sur sa page ALFRED."""
    html = get(VINTAGES_URL.format(series=series), CACHE / f"{series}_vintages.html")
    days = {date.fromisoformat(d) for d in re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", html)}
    return sorted(d for d in days if FIRST_VINTAGE <= d <= date.today())


def fetch_vintages(series: str, days: list) -> dict:
    """{jour: {mois: valeur}} : la série telle qu'elle était publiée à chaque jour de `days`."""
    out = {d: {} for d in days}
    for i in range(0, len(days), MAX_COLUMNS):
        chunk = days[i:i + MAX_COLUMNS]
        name = f"{series}_{chunk[0]}_{chunk[-1]}.csv"
        url = DATA_URL.format(ids=",".join([series] * len(chunk)),
                              dates=",".join(d.isoformat() for d in chunk))
        text = get(url, CACHE / name)
        if text is None and len(chunk) > 1:
            # un de ces jours est antérieur aux archives de la série, on demande jour par jour
            for d in chunk:
                out.update(fetch_vintages(series, [d]))
            continue
        if text is None:
            continue
        rows = csv.reader(io.StringIO(text))
        if len(next(rows)) != 1 + len(chunk):
            raise RuntimeError(f"unexpected ALFRED answer for {name}")
        for row in rows:
            month = date.fromisoformat(row[0])
            if month.year < 2008:
                continue
            for d, cell in zip(chunk, row[1:]):
                if cell not in ("", "."):
                    out[d][month] = float(cell)
        print(f"    {name}")
    return out


def prev_month(m: date) -> date:
    return date(m.year - 1, 12, 1) if m.month == 1 else date(m.year, m.month - 1, 1)


def compute(values: dict, month: date, transform: str):
    """Chiffre principal de `month` dans une version de la série."""
    x, prev = values.get(month), values.get(prev_month(month))
    if x is None:
        return None
    if transform == "level":
        return round(x, 2)
    if prev is None:
        return None
    if transform == "pct":
        return round(100 * (x / prev - 1), 2)
    return round(x - prev)


def collect(rel: Release) -> list:
    print(f"{rel.name} ({rel.series})")
    days = vintage_dates(rel.series)
    vint = {s: fetch_vintages(s, days)
            for s in (rel.series,) + tuple(s for _, s, _ in rel.extras)}

    rows, seen = [], set()
    for day in days:
        main = vint[rel.series][day]
        if not main:
            continue
        month = max(main)
        if month in seen:
            continue                   # une révision, pas une nouvelle publication
        seen.add(month)
        if (day - month).days > 120:
            continue                   # un vieux mois qui apparaît tard, ce n'est pas une publication
        row = {
            "release": rel.name,
            "period": f"{month:%Y-%m}",
            "date": day.isoformat(),
            "time_utc": datetime(day.year, day.month, day.day, 8, 30, tzinfo=NY)
                        .astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
            "actual": compute(main, month, rel.transform),
            "previous": compute(main, prev_month(month), rel.transform),
        }
        for field, s, tr in rel.extras:
            row[field] = compute(vint[s][day], month, tr)
        rows.append(row)
    print(f"  {len(rows)} releases, {rows[0]['period']} to {rows[-1]['period']}")
    return rows


def main():
    rows = []
    for rel in RELEASES:
        rows += collect(rel)
    rows.sort(key=lambda r: (r["time_utc"], r["release"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["release", "period", "date", "time_utc", "actual", "previous",
              "core", "unemployment", "ahe"]
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} releases -> {OUT}")


if __name__ == "__main__":
    main()
