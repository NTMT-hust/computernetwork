# Adaptive Video Streaming with MPEG-DASH

Course project for **Computer Networks** (Group 7 — Hanoi University of Science and Technology).

## Repository Structure

- [`dash/`](dash/) — Standalone MPEG-DASH testbed:
  - `video/` — Multi-bitrate H.264/AAC segments (`300 / 800 / 1500 / 3000 kbps`, 4 s segments) and `manifest.mpd`
  - `index.html` — `dash.js` (v4.7.4) player with ABR selector (`abrDynamic`, `abrThroughput`, `abrBola`) and 1 Hz CSV telemetry logger
  - `server.py` — Lightweight local HTTP server with MPEG-DASH MIME types
  - `bw_schedule.sh` — 200-second `tc` HTB bandwidth schedule (`4000 → 1000 → 400 → 2000 → 4000 kbit/s`)
  - `plot.py` & `summary.py` — Time-series plotting and QoE summary scripts
  - `results/` — Experimental CSV logs, plots, and `summary.csv`
- [`report.tex`](report.tex) / [`report.pdf`](report.pdf) — Full project report (including ABR evaluation, CDN caching proxy experiment, and reproduction appendix)
- [`dash_project_guide.md`](dash_project_guide.md) — Step-by-step MPEG-DASH & CDN implementation guide

## Quick Start (Standalone ABR Demo)

1. Start the local DASH server in **Terminal 1**:
   ```bash
   cd dash
   python3 server.py
   ```
2. Configure Linux `tc` loopback shaping on port `8000` in **Terminal 2**:
   ```bash
   cd dash
   sudo tc qdisc del dev lo root 2>/dev/null || true
   sudo tc qdisc add dev lo root handle 1: htb default 10
   sudo tc class add dev lo parent 1: classid 1:10 htb rate 1gbit
   sudo tc class add dev lo parent 1: classid 1:20 htb rate 4000kbit ceil 4000kbit
   sudo tc filter add dev lo protocol ip parent 1: prio 1 u32 match ip sport 8000 0xffff flowid 1:20
   ```
3. Open `http://127.0.0.1:8000/index.html` in an incognito browser tab (with DevTools → *Network → Disable cache* checked), choose an ABR strategy, wait ~10 s, and run `./bw_schedule.sh` in **Terminal 2**.
4. Download `player_log.csv` from the browser, copy both logs into `dash/results/<run_name>/`, and run `python3 plot.py results/<run_name>` and `python3 summary.py`.
5. Clean up loopback shaping when finished:
   ```bash
   sudo tc qdisc del dev lo root
   ```

See [`dash/README.md`](dash/README.md) and Appendix A of [`report.pdf`](report.pdf) for full ABR and `nginx` CDN edge-caching demonstration steps.
