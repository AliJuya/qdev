"""Run forensic per-event analyses for a picked day.

Reads the pipeline artifacts already saved for that day, then runs forensics
on a set of selected events. Prints to stdout and saves .txt files.

Usage:
    python -m research.scripts.forensics_day --date 2026-02-07
    python -m research.scripts.forensics_day --date 2026-02-07 --symbols SIRENUSDT,APRUSDT
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from research.phase2.forensics import forensic_report, write_forensic_reports


# Diverse forensic selection on 2026-02-07
DEFAULT_PICKS_BY_DATE: dict[str, list[str]] = {
    "2026-02-07": [
        "SIRENUSDT",     # +656%, monster, mature, anchor on D, decile 2
        "BIRBUSDT",      # +67%,  decile 1, $122M, D-1 anchor
        "BULLAUSDT",     # +64%,  decile 1, $187M, D-1 anchor
        "APRUSDT",       # +34%,  CLEAN, decile 10 (lowest liquidity)
        "SKRUSDT",       # +34%,  PUMP_DUMP, decile 1, $134M
        "SOPHUSDT",      # +38%,  PUMP_DUMP, decile 6
        "COLLECTUSDT",   # +51%,  mature, big rank_velocity at anchor
        "PTBUSDT",       # +53%,  mature, peaked mid-day
    ],
}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--date", required=True)
    p.add_argument("--symbols", default=None, help="comma-separated symbol list (override defaults)")
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/days"))
    p.add_argument("--print", action="store_true", default=True)
    p.add_argument("--no-print", dest="print", action="store_false")
    args = p.parse_args()

    day_dir = args.output_root / args.date
    feat_path = day_dir / "features.parquet"
    evt_path = day_dir / "events.parquet"
    if not feat_path.exists() or not evt_path.exists():
        print(f"[forensics] missing inputs at {day_dir}; run pipeline first")
        return 1

    print(f"[forensics] loading {evt_path}")
    events = pd.read_parquet(evt_path)
    print(f"[forensics] loading {feat_path}")
    features = pd.read_parquet(feat_path)

    if args.symbols:
        picks = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    else:
        picks = DEFAULT_PICKS_BY_DATE.get(args.date, [])
        if not picks:
            print(f"[forensics] no default picks for {args.date}; supply --symbols")
            return 1

    selected = events[events["symbol"].isin(picks)].copy()
    found = set(selected["symbol"])
    missing = [s for s in picks if s not in found]
    if missing:
        print(f"[forensics] note: not in events frame: {missing}")
    if selected.empty:
        print(f"[forensics] no matching events; abort")
        return 1

    # Order to match picks
    selected["__order"] = selected["symbol"].apply(lambda s: picks.index(s) if s in picks else 999)
    selected = selected.sort_values("__order").drop(columns="__order")

    out_dir = day_dir / "forensics"
    out_dir.mkdir(parents=True, exist_ok=True)

    for _, ev in selected.iterrows():
        report = forensic_report(ev, features)
        stamp = ev["anchor_time"].strftime("%Y%m%dT%H%M")
        path = out_dir / f"{ev['symbol']}_anchor_{stamp}.txt"
        path.write_text(report, encoding="utf-8")
        if args.print:
            print(report)
        print(f"[forensics] wrote {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
