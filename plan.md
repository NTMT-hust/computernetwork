# Comprehensive project plan: Adaptive video streaming with MPEG-DASH

## 1. Define the project scope

**Suggested title:** *Adaptive Bitrate Strategies in MPEG-DASH: A Demonstration Under Changing Network Bandwidth*

**Main question:** How does a DASH player respond to changing network bandwidth, and what happens to selected video quality, buffer level, and playback interruptions?

**Core objective:** Build a working on-demand DASH demo with several video quality levels. Change the available bandwidth during playback, collect player data, and use the results to explain adaptive streaming trade-offs.

Keep the practical implementation focused on **ABR selection and changing bandwidth**. Cover throughput estimation, buffer management, scheduling, low latency, and CDNs in the theory section. This gives the project broad coverage without requiring you to implement a full streaming player.

---

## 2. Theory part

### 2.1 Explain the streaming problem

Describe what happens when video is delivered as one fixed-quality file:

- If the chosen quality is too high for the connection, playback may pause while data downloads.
- If it is much lower than the connection can support, the viewer may receive unnecessarily low quality.
- Network capacity can vary during playback, so a player needs to adapt.

Introduce the goal as balancing **video quality, playback continuity, and startup time**.

### 2.2 Explain the MPEG-DASH workflow

Describe the parts and how they connect:

1. **Encoding:** The same source video is encoded at multiple bitrates and resolutions.
2. **Segmentation:** Each encoded version is split into short media segments.
3. **MPD manifest:** The MPD lists the available representations and information the player needs to request segments.
4. **HTTP server or CDN:** The MPD and segments are delivered as ordinary HTTP files.
5. **DASH player:** The player reads the MPD, requests segments, and can change representation as playback continues.

A useful diagram for your report is:

`Source video → multiple encodings → segments + MPD → HTTP server/CDN → DASH player → viewer`

DASH-IF describes the MPD as providing information about the presentation timeline and available representations, while MDN explains that DASH playback in a browser is typically handled by a player using Media Source Extensions. [DASH-IF timing guidance](https://dashif.org/Guidelines-TimingModel/), [MDN: DASH adaptive streaming](https://developer.mozilla.org/en-US/docs/Web/API/Media_Source_Extensions_API/DASH_Adaptive_Streaming)

### 2.3 Cover the five strategy groups

For each one, write: **what problem it addresses, what information it uses, and one benefit or trade-off.**

| Strategy group | Theory points to cover |
|---|---|
| **ABR selection** | How a player chooses a representation for upcoming segments. Explain that the player aims for high quality while avoiding stalls. |
| **Throughput estimation** | How segment download sizes and times can estimate network capacity. Explain that recent measurements may not predict the next few seconds perfectly. |
| **Buffer management** | What the playback buffer is and how having more video downloaded can protect against temporary slowdowns. Discuss the trade-off between a larger buffer and startup delay or memory use. |
| **Scheduling** | When the player requests the next segment and how request timing relates to playback and buffer level. In your demo, the DASH player can handle scheduling. |
| **Low latency** | Why live viewers may want less delay, and why smaller buffers or shorter segments can leave less time to recover from slow downloads. Treat it as an extension if your demo is on-demand video. |

For the demo’s ABR explanation, you can present a simple conceptual rule:

> Estimate recent throughput, apply a safety margin, then select the highest available representation whose bitrate fits below that adjusted estimate.

That is a useful model for explaining the decision. Real players can include additional logic; for example, Shaka Player documents an ABR manager that samples segment downloads and uses those samples to choose streams. [Shaka Player ABR manager](https://shaka-player.github.io/shaka-player/docs/api/shaka.abr.SimpleAbrManager.html)

### 2.4 Explain CDN use

Describe a CDN as a distributed cache for the MPD and video segments. It can serve files closer to viewers and reduce load on the origin server. Your local demo can use one HTTP server; explain that a production setup could put a CDN in front of it.

### 2.5 State your hypotheses

Write a few predictions before running the experiment, such as:

- When bandwidth drops, the player will eventually select a lower bitrate.
- When bandwidth rises, the player may take some time before selecting a higher bitrate.
- If bandwidth stays below the selected representation’s needs for long enough, the buffer may shrink and playback may stall.
- Conservative quality selection may reduce stalls but also reduce average video quality.

These make the results section easier to organize.

---

## 3. Demo design

### 3.1 Choose the simplest useful setup

Use:

- One short source video.
- Three or four encodings of the same video.
- FFmpeg to encode and package the video as MPEG-DASH.
- An HTTP server such as Nginx to serve the MPD and segments.
- dash.js in a browser to play the stream.
- A way to vary network bandwidth during playback.

Use the same codec and compatible encoding settings for all representations. Keep segment timing aligned across representations so the player can switch between them.

### 3.2 Prepare the video representations

Choose bitrates that are clearly separated so quality changes are visible. For example, you could use approximately:

- 300–500 kb/s
- 800–1,000 kb/s
- 1.5–2 Mb/s
- 2.5–3 Mb/s

Treat these as starting points, not fixed requirements; the right values depend on your video, resolution, and available time. Record the bitrate and resolution for each representation in your report.

### 3.3 Generate and inspect the DASH files

Use FFmpeg to produce:

- The MPD manifest.
- The initialization and media segments for each representation.

Before building the player page, confirm that the MPD references files that exist and that the server can deliver them. MDN’s setup guide describes the relationship between multiple quality files, segments, and the MPD. [MDN: setting up adaptive streaming](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Audio_and_video_delivery/Setting_up_adaptive_streaming_media_sources)

### 3.4 Serve the stream

Serve the files over HTTP rather than opening the page directly from disk. Check that the browser can load the MPD and segment files. If playback fails, inspect the browser console and network panel for missing files or server errors.

### 3.5 Build the player page

Create a small page with:

- A video element.
- dash.js player setup pointing to your MPD.
- A visible area for playback status or measurements, if time allows.

The goal is a reliable player demo, not a custom streaming engine.

---

## 4. Experimental plan

Run the same video through a few repeatable network conditions. Use network profiles that are easy to explain, for example:

1. **Stable bandwidth:** Capacity remains comfortably above the top representation.
2. **Stable limited bandwidth:** Capacity supports a middle representation.
3. **Bandwidth drop:** Start fast, then reduce capacity during playback.
4. **Bandwidth recovery:** Start slowly, then increase capacity.
5. **Fluctuating bandwidth:** Alternate between faster and slower periods.

For each condition, note the connection profile and when you changed it. Repeat runs when practical, since network and player behavior can vary between attempts.

**Network simulation options:** `tc` is one option in a Linux environment. If you are working on Windows, use an available browser network-throttling feature or run the demo in a Linux VM. State which method you used.

---

## 5. Data to collect

Collect enough information to connect network changes to playback behavior:

- Time during playback.
- Selected representation or bitrate.
- Estimated throughput, if the player exposes it.
- Buffer level.
- Startup time.
- Rebuffer events and their duration.
- Playback position, if available.

You can gather this from dash.js metrics or events and supplement it with browser developer tools. Record the measurement method so readers know how the data was obtained.

---

## 6. Results and analysis

Create at least two plots:

1. **Selected bitrate over time**, with bandwidth changes marked.
2. **Buffer level over time**, with stalls or rebuffer periods marked.

For each network condition, discuss:

- How quickly the player reacted to a bandwidth decrease or increase.
- Whether it selected a quality that appeared sustainable.
- Whether the buffer rose, fell, or ran out.
- Whether playback stalled.
- Whether quality changed repeatedly or remained stable.

Useful summary measures include:

- **Startup delay:** Time from starting playback to the first displayed video.
- **Average selected bitrate:** The average bitrate of the representations played.
- **Rebuffer count and duration:** How many interruptions occurred and how long they lasted.
- **Bitrate switches:** How often the selected representation changed.

Show the measured values alongside the plots. Explain the behavior you observed rather than assuming the player followed your prediction.

---

## 7. Discussion and limitations

Discuss what your results show about the trade-offs:

- Higher bitrate can improve picture quality but needs more bandwidth.
- A larger buffer can help absorb bandwidth drops, but may increase startup delay.
- A throughput estimate can lag behind a sudden network change.
- A local server demonstrates DASH playback but does not reproduce the geographic distribution or scale of a CDN.
- A VOD demo does not fully demonstrate low-latency live streaming.

These limitations are reasonable; just state them clearly and connect them to what you actually tested.

---

## 8. Suggested report structure

1. **Abstract** — Project goal, method, and key result.
2. **Introduction** — Streaming problem, motivation, and research question.
3. **Background** — MPEG-DASH workflow, MPD, segments, and CDN role.
4. **Strategy overview** — The five groups, with ABR and throughput estimation explained in more detail.
5. **System design** — Encoding setup, server, player, and network simulation method.
6. **Experimental method** — Network conditions, repeated runs, and collected metrics.
7. **Results** — Plots, measurements, and observations.
8. **Discussion** — Explain trade-offs, limitations, and possible improvements.
9. **Conclusion** — Answer the research question and summarize what the demo showed.
10. **References and appendix** — Sources, encoding settings, and any relevant configuration.

---

## 9. Suggested work schedule

| Stage | Work | Completion check |
|---|---|---|
| **1. Plan** | Finalize the research question, tools, and network scenarios. | You can describe the demo in a few sentences. |
| **2. Prepare video** | Encode and package three or four representations. | The MPD and referenced segments are present. |
| **3. Build player** | Serve the files and play them through dash.js. | Playback works over HTTP. |
| **4. Collect data** | Run the network scenarios and record player metrics. | You have usable logs for each scenario. |
| **5. Analyze** | Create plots and compare runs with your hypotheses. | Your graphs show bitrate and buffer behavior over time. |
| **6. Write and present** | Finish the report and prepare a short live or recorded demo. | The demo, theory, results, and limitations tell one coherent story. |

For a presentation, show the architecture diagram, briefly play the stream, change the bandwidth while it is playing, and then show the bitrate and buffer plots. That makes the connection between the theory and the demo clear.