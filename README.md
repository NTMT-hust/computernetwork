# DASH Lab control UI

This local dashboard follows the encoding and ABR experiment workflow in `plan.md` and `dash_project_guide.md`.

## Start

Run from this folder:

```bash
python3 dash_control.py
```

Open `http://127.0.0.1:8000`. Put source videos in `video/`, or use **Add video**. The dashboard stores each DASH package in `video/<source-name>/manifest.mpd` and its generated segments alongside it. FFmpeg must be installed and available on PATH to encode.

The player uses dash.js from its public CDN for MPD playback. Source files can also be previewed directly in the browser.

## Experiment schedule

On Linux, place the guide's `bw_schedule.sh` in this folder and configure the loopback `tc` rules from the guide before starting an experiment. The dashboard runs that script and streams its output into the left log panel. The selected strategy is applied to the in-page dash.js player. The schedule requires the same Linux networking setup and privileges described in the guide; the dashboard does not configure system traffic shaping for you.

Each run uses the guide's 4-second segments and 300/800/1500/3000 kbps ladder. Experiment records and analysis scripts can continue to use the `results/` folder described in the guide.
