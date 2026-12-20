# Adaptive Video Streaming with MPEG-DASH: Comparing ABR Algorithms

**Course:** Computer Networks  
**Author:** Nguyen Tri  
**Date:** <date>

---

## Abstract
<!-- 4-6 sentences: problem, setup, algorithms compared, main findings (with numbers), conclusion. Write this last. -->

## 1. Introduction
- Why adaptive streaming exists (varying bandwidth, device diversity, HTTP/CDN friendliness).
- Problem statement and objectives.
- Contributions: what was built and what was measured.
- Report outline.

## 2. Background
### 2.1 HTTP Adaptive Streaming and MPEG-DASH
- Video split into segments, multiple representations, client-driven adaptation.
### 2.2 MPD Structure
- `Period`, `AdaptationSet`, `Representation`, `SegmentTemplate`, `SegmentTimeline` (include an annotated excerpt of `manifest.mpd`).
### 2.3 Buffering, Stalls and QoE Metrics
- Startup delay, average bitrate, switches, stalls, buffer level.
### 2.4 ABR Algorithms
| Algorithm | Input | Decision rule | Strength | Weakness |
|---|---|---|---|---|
| Throughput (`abrThroughput`) | Measured throughput | Highest bitrate below estimate x safety factor | Fast reaction | Oscillation, noisy estimates |
| BOLA (`abrBola`) | Buffer level | Maximise utility vs. buffer | Stable | Slow to react to sudden drops |
| Dynamic (`abrDynamic`) | Both | Throughput at low buffer, BOLA at high buffer | Balanced | Switching logic complexity |

### 2.5 Content Delivery Networks
- Edge caching, latency and origin-load reduction.

## 3. System Design and Implementation
### 3.1 Architecture
<!-- Diagram: browser (dash.js) <-> tc on lo <-> nginx (8080) [<-> cache proxy 8081] -->
### 3.2 Video Preparation
- Source video, ffmpeg command, 4-rung ladder (300/800/1500/3000 kbps), 4 s segments, keyframe alignment.
### 3.3 Server
- nginx config (MIME types, CORS, access log).
### 3.4 Player and Logging
- dash.js version, `STRATEGY` setting, what `index.html` logs (time, bitrate, throughput, buffer, events).
### 3.5 Network Emulation
- `tc` HTB setup, filter on source port 8080, schedule script.
| Phase | Cap (kbit/s) | Duration (s) |
|---|---|---|
| 1 | 4000 | 40 |
| 2 | 1000 | 40 |
| 3 | 400 | 40 |
| 4 | 2000 | 40 |
| 5 | 4000 | 40 |
### 3.6 Analysis Scripts
- `plot.py`, `summary.py`.
### 3.7 (Optional) Custom ABR Rule
- Own code: logic, parameters, pseudocode.

## 4. Experimental Methodology
- Hardware/OS/browser versions.
- Procedure: fresh tab, same schedule, 3 runs per strategy, naming scheme.
- Metrics and definitions: average bitrate, switches, stalls, minimum buffer (optional: QoE score = avg bitrate - a*switches - b*stall time).
- Controlled variables and threats to validity.

## 5. Results
### 5.1 Per-Strategy Time Series
- For each strategy: plot of bitrate vs. cap, and buffer level (stalls marked).
### 5.2 Summary Table
| Strategy | Avg bitrate (kbps) | Switches | Stall events | Min buffer (s) |
|---|---|---|---|---|
| abrThroughput | | | | |
| abrBola | | | | |
| abrDynamic | | | | |
### 5.3 Run-to-Run Variability
- Spread across the 3 runs.
### 5.4 (Optional) CDN Cache Experiment
- Cache HIT/MISS evidence, origin request counts for first vs. second viewing.
### 5.5 (Optional) Other Experiments
- Segment duration, different schedule, different ladder.

## 6. Discussion
- How each algorithm reacted to each bandwidth drop and recovery (reaction delay).
- Quality vs. stability vs. stall trade-off.
- Explain observed behaviour with the algorithm's logic.
- Relation to CDN behaviour in real deployments.
- Which algorithm is best under which conditions.

## 7. Limitations
- Loopback only (no real RTT, loss or jitter), single video, few runs, single browser, synthetic bandwidth schedule.

## 8. Conclusion
- Key findings, recommendation, future work (live streaming, more algorithms, real network, multiple clients).

## References
1. Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., Section 2.6.
2. ISO/IEC 23009-1, MPEG-DASH.
3. Spiteri, Urgaonkar, Sitaraman, "BOLA: Near-Optimal Bitrate Adaptation for Online Videos", IEEE INFOCOM 2016.
4. dash.js documentation, https://dashif.org/dash.js/
5. ffmpeg documentation.

## Appendix
- A. `manifest.mpd` (excerpt)
- B. nginx config(s)
- C. `index.html`
- D. `bw_schedule.sh`
- E. `plot.py`, `summary.py`
- F. Raw logs location (`results/`) and reproduction steps
