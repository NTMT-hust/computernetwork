"""Summarize every run directory under results/ that has a player log."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
rows = []

for run_dir in sorted(path for path in RESULTS.glob("*_run*") if path.is_dir()):
    player_file = run_dir / "player_log.csv"
    if not player_file.is_file():
        continue

    player = pd.read_csv(player_file)
    events = player["event"].fillna("") if "event" in player else pd.Series(dtype=str)
    bitrate = player["bitrate_kbps"].dropna() if "bitrate_kbps" in player else pd.Series(dtype=float)
    buffer = player["buffer_s"].dropna() if "buffer_s" in player else pd.Series(dtype=float)
    rows.append({
        "run": run_dir.name,
        "strategy": run_dir.name.rsplit("_run", 1)[0],
        "avg_bitrate_kbps": round(bitrate.mean(), 1) if not bitrate.empty else None,
        "switches": int((events == "switch").sum()),
        "stall_events": int((events == "stall").sum()),
        "min_buffer_s": round(buffer.min(), 2) if not buffer.empty else None,
    })

if not rows:
    raise SystemExit("No results/*_run*/player_log.csv files found.")

summary = pd.DataFrame(rows)
print(summary.to_string(index=False))
print("\nMean by strategy:")
print(summary.groupby("strategy").mean(numeric_only=True).round(1).to_string())
summary.to_csv(RESULTS / "summary.csv", index=False)
print(f"\nSaved {RESULTS / 'summary.csv'}")
