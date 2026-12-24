"""Lancer une stratégie sur l'historique (RUN) ou sur l'année cachée (SUBMIT).

    python -m src.run --trader v1
    python -m src.run --trader v1 --start 2018-01-01 --end 2020-01-01
    python -m src.run --trader v1 --cost-mult 2
    python -m src.run --trader v3 --mode submit

Affiche le score, les principaux indicateurs et, en RUN, le résultat de chaque année du concours.
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path

import pandas as pd

from src import scoring
from src.simulator import engine

ROOT = Path(__file__).resolve().parents[1]
SHORT_NAMES = {"v1": "traders/v1.py", "v2": "traders/v2.py", "v3": "traders/v3.py"}


def trader_path(name: str) -> Path:
    path = Path(SHORT_NAMES.get(name, name))
    path = path if path.is_absolute() else ROOT / path
    if not path.exists():
        sys.exit(f"no Trader file at {path}")
    return path


def load_module(path: Path):
    name = f"trader_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module          # les dataclasses cherchent le module pendant son chargement
    spec.loader.exec_module(module)
    return module


def load_trader(path: Path):
    module = load_module(path)
    if not hasattr(module, "Trader"):
        sys.exit(f"{path.name} has no class named Trader")
    return module.Trader()


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--trader", default="traders/example.py",
                   help="v1, v2, v3 ou le chemin d'un fichier .py (par défaut traders/example.py)")
    p.add_argument("--mode", choices=["run", "submit"], default="run")
    p.add_argument("--start", help="RUN seulement : premier jour (par défaut 2010-06-01)")
    p.add_argument("--end", help="RUN seulement : lendemain du dernier jour (par défaut 2025-10-01)")
    p.add_argument("--capital", type=float, default=1_000_000,
                   help="capital de référence pour les rendements et le drawdown en %% (par défaut 1 000 000)")
    p.add_argument("--cost-mult", type=float, default=1.0,
                   help="multiplie tous les frais, pour vérifier la robustesse")
    return p.parse_args(argv)


def window(args) -> tuple:
    mode = args.mode.upper()
    lo, hi = engine.WINDOWS[mode]
    if mode == "SUBMIT":
        if args.start or args.end:
            sys.exit("SUBMIT always scores the whole hidden year: drop --start/--end")
        return lo, hi
    start, end = args.start or lo, args.end or hi
    if not (lo <= start < end <= hi):
        sys.exit(f"RUN dates must satisfy {lo} <= start < end <= {hi}")
    return start, end


def fmt(v) -> str:
    if isinstance(v, float):
        if math.isnan(v):
            return "-"
        return f"{v:,.2f}" if abs(v) < 1000 else f"{v:,.0f}"
    return str(v)


def print_summary(m: dict):
    keys = ["window", "score", "pnl", "return_pct", "passive_pnl", "edge", "sharpe_edge",
            "max_drawdown_pct", "trades", "hit_rate", "avg_minutes_held", "top2_share",
            "months_positive_edge", "time_in_market_pct", "costs", "open_at_end"]
    width = max(map(len, keys))
    for k in keys:
        print(f"  {k:<{width}}  {fmt(m[k])}")


def main(argv=None):
    args = parse_args(argv)
    mode = args.mode.upper()
    start, end = window(args)
    path = trader_path(args.trader)
    name = path.stem

    trader = load_trader(path)
    print(f"{mode} {name}: {start} -> {end}")
    tape = engine.Tape.load(start, end)
    result = engine.run(trader, tape, mode=mode, capital=args.capital,
                        cost_multiplier=args.cost_mult, progress=True)
    report = scoring.evaluate(result)
    m = report.metrics
    print(f"  {len(tape):,} ticks in {result.seconds:.0f} s\n")
    print_summary(m)

    if mode == "RUN":
        print("\nBy contest year (October to September):")
        print(report.yearly.to_string(float_format=lambda x: f"{x:,.2f}"))
    return report


if __name__ == "__main__":
    main()
