# Adaptive Video Streaming with MPEG-DASH: Step-by-Step Guide

This guide walks you through the whole project, from installing tools to producing the final plots and report.

**What you will build:**

1. A video encoded at 4 bitrates, with an MPD manifest (ffmpeg)
2. An nginx server that serves it, and a dash.js player in the browser
3. A bandwidth schedule applied with `tc`, while the player logs the bitrate it chooses
4. Plots and a comparison of ABR algorithms
5. (Extension) A caching proxy that acts as a mini CDN

**Assumptions:** Ubuntu/Debian Linux (a VM is fine). nginx, the browser and `tc` all run on the same machine, using the loopback interface.

**Suggested timeline:** 4 weeks at 5 to 6 hours per week (see the end of this file).

---

## Step 0: Prepare the environment

```bash
sudo apt update
sudo apt install -y ffmpeg nginx iproute2 curl python3-pandas python3-matplotlib
mkdir -p ~/dash/video ~/dash/results
cd ~/dash
```

You will need a desktop browser on the same machine (Chrome or Firefox).

Check the tools:

```bash
ffmpeg -version | head -1
nginx -v
tc -V
```

---

## Step 1: Get a source video

Use a video that is at least 5 minutes long, so the player has time to adapt. Big Buck Bunny (from Blender's open movies) works well. Save it as `~/dash/input.mp4`.

If you have no video, generate a synthetic 5-minute one:

```bash
ffmpeg -f lavfi -i testsrc2=size=1920x1080:rate=24 \
       -f lavfi -i sine=frequency=440 \
       -t 300 -c:v libx264 -c:a aac input.mp4
```

---

## Step 2: Encode at 4 bitrates and generate the MPD

```bash
cd ~/dash
ffmpeg -y -i input.mp4 \
  -map 0:v -map 0:v -map 0:v -map 0:v -map 0:a \
  -c:v libx264 -preset veryfast \
  -force_key_frames "expr:gte(t,n_forced*4)" -sc_threshold 0 \
  -b:v:0 300k  -s:v:0 426x240 \
  -b:v:1 800k  -s:v:1 640x360 \
  -b:v:2 1500k -s:v:2 1280x720 \
  -b:v:3 3000k -s:v:3 1920x1080 \
  -c:a aac -b:a 128k \
  -use_timeline 1 -use_template 1 -seg_duration 4 \
  -adaptation_sets "id=0,streams=v id=1,streams=a" \
  -f dash video/manifest.mpd
```

**Why these options:**

- `-force_key_frames` puts a keyframe every 4 seconds, matching `-seg_duration 4`. Every segment then starts with a keyframe, so the player can switch quality at any segment boundary.
- `-sc_threshold 0` stops the encoder from inserting extra keyframes at scene cuts.
- Four video bitrates (300k, 800k, 1500k, 3000k) form the "bitrate ladder".

Check the output:

```bash
ls video | head
cat video/manifest.mpd
```

Find these elements in the MPD and note what each does (you will explain them in the report):

- `<Period>`: a time span of the presentation
- `<AdaptationSet>`: a group of interchangeable versions of one media type (video or audio)
- `<Representation bandwidth="..." width="..." height="...">`: one encoded version
- `<SegmentTemplate>` and `<SegmentTimeline>`: how to build segment URLs and their durations

---

## Step 3: Serve with nginx

Create `/etc/nginx/conf.d/dash.conf` (replace `YOURUSER`):

```nginx
server {
    listen 8080;
    root /home/YOURUSER/dash;

    # Log the time, request, status and bytes of every request.
    access_log /var/log/nginx/dash_access.log;

    location / {
        add_header Access-Control-Allow-Origin *;
        types {
            text/html html;
            text/javascript js;
            application/dash+xml mpd;
            video/mp4 mp4 m4s;
        }
    }
}
```

Apply it:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Test it:

```bash
curl -I http://localhost:8080/video/manifest.mpd
```

You should see `200 OK` and `Content-Type: application/dash+xml`.

**If you get 403 or 404:** nginx's user (`www-data`) cannot read your home directory. Either run `chmod o+x /home/YOURUSER`, or copy the project to `/var/www/dash` and change `root` to that path.

---

## Step 4: Create the player page with logging

Create `~/dash/index.html`:

```html
<!doctype html>
<html>
<body>
<video id="v" controls muted autoplay width="800"></video><br>
<button id="dl">Download log</button>

<script src="https://cdn.dashjs.org/v4.7.4/dash.all.min.js"></script>
<script>
const video = document.getElementById('v');
const player = dashjs.MediaPlayer().create();

// Change this between runs: 'abrThroughput', 'abrBola', 'abrDynamic'
const STRATEGY = 'abrDynamic';
player.updateSettings({ streaming: { abr: { ABRStrategy: STRATEGY } } });
player.initialize(video, 'video/manifest.mpd', true);

const rows = ['t,bitrate_kbps,throughput_kbps,buffer_s,event'];
function log(ev = '') {
  try {
    const list = player.getBitrateInfoListFor('video');
    const q = player.getQualityFor('video');
    rows.push([
      (Date.now() / 1000).toFixed(2),
      list[q] ? list[q].bitrate / 1000 : '',
      player.getAverageThroughput('video').toFixed(0),
      player.getBufferLength('video').toFixed(2),
      ev
    ].join(','));
  } catch (e) { /* stream not ready yet */ }
}

setInterval(log, 1000);
player.on(dashjs.MediaPlayer.events.BUFFER_EMPTY, () => log('stall'));
player.on(dashjs.MediaPlayer.events.QUALITY_CHANGE_RENDERED,
          e => { if (e.mediaType === 'video') log('switch'); });

document.getElementById('dl').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([rows.join('\n')], { type: 'text/csv' }));
  a.download = 'player_log.csv';
  a.click();
};
</script>
</body>
</html>
```

**Smoke test:** open `http://localhost:8080/`. The video should play. Open the browser developer console and check for CORS or MIME errors. In the Network tab you should see the MPD request, then a series of `.m4s` segment requests.

Check the units on the first run: the bitrate column should show values like 300, 800, 1500, 3000 (kbps).

---

## Step 5: Set up bandwidth shaping with `tc`

All traffic is on the loopback interface (`lo`). Shape only packets whose **source port** is 8080, meaning the server-to-player direction.

```bash
sudo tc qdisc add dev lo root handle 1: htb default 10
sudo tc class add dev lo parent 1: classid 1:10 htb rate 1gbit
sudo tc class add dev lo parent 1: classid 1:20 htb rate 4000kbit ceil 4000kbit
sudo tc filter add dev lo protocol ip parent 1: prio 1 \
     u32 match ip sport 8080 0xffff flowid 1:20
```

**Test that the cap works** before involving the player:

```bash
dd if=/dev/zero of=~/dash/test.bin bs=1M count=20
curl -o /dev/null -w "speed: %{speed_download} bytes/s\n" http://localhost:8080/test.bin
```

With a 4000 kbit/s cap, you should see about 500,000 bytes/s. Delete `test.bin` afterwards.

Change the cap manually to see it respond:

```bash
sudo tc class change dev lo parent 1: classid 1:20 htb rate 1000kbit ceil 1000kbit
```

---

## Step 6: Write the bandwidth schedule script

Create `~/dash/bw_schedule.sh`:

```bash
#!/bin/bash
# Format of the table: <kbps> <seconds to hold>
rm -f bw_log.csv
while read kbps secs; do
  sudo tc class change dev lo parent 1: classid 1:20 \
       htb rate ${kbps}kbit ceil ${kbps}kbit
  echo "$(date +%s),$kbps" >> bw_log.csv
  sleep $secs
done <<EOF
4000 40
1000 40
400 40
2000 40
4000 40
EOF
echo "$(date +%s),0" >> bw_log.csv
```

```bash
chmod +x bw_schedule.sh
```

The schedule starts high (plenty of bandwidth), drops to a medium level, then drops below the 800k rung (forcing the lowest quality), recovers partially, and recovers fully. The whole run lasts 200 seconds.

---

## Step 7: Run one experiment

1. Make sure the `tc` rules from Step 5 are in place, with the cap at 4000 kbit/s.
2. In `index.html`, set `STRATEGY` to the algorithm you are testing.
3. Open a **fresh** browser tab at `http://localhost:8080/`.
4. Wait about 10 seconds for the video to start, then immediately run:
   ```bash
   cd ~/dash && ./bw_schedule.sh
   ```
5. When the script finishes (about 200 s), click **Download log**.
6. Move the files into a results folder, named after the run:
   ```bash
   mkdir -p results/abrDynamic_run1
   mv ~/Downloads/player_log.csv bw_log.csv results/abrDynamic_run1/
   ```

Note: the log timestamps come from the browser clock and the schedule timestamps from the system clock. Both are on the same machine, so they line up.

---

## Step 8: Plot the results

Create `~/dash/plot.py`:

```python
import sys
import pandas as pd
import matplotlib.pyplot as plt

run = sys.argv[1]                      # e.g. results/abrDynamic_run1
p = pd.read_csv(f'{run}/player_log.csv')
b = pd.read_csv(f'{run}/bw_log.csv', names=['t', 'cap_kbps'])

t0 = b.t.iloc[0]
p['t'] -= t0
b['t'] -= t0

fig, ax = plt.subplots(2, 1, sharex=True, figsize=(10, 6))

ax[0].step(b.t, b.cap_kbps, where='post', label='tc bandwidth cap')
ax[0].step(p.t, p.bitrate_kbps, where='post', label='bitrate chosen by player')
ax[0].set_ylabel('kbps')
ax[0].legend()
ax[0].set_title(run)

ax[1].plot(p.t, p.buffer_s)
for t in p[p.event == 'stall'].t:
    ax[1].axvline(t, color='r', alpha=.5)
ax[1].set_ylabel('buffer (s)')
ax[1].set_xlabel('time (s)')

plt.tight_layout()
plt.savefig(f'{run}/plot.png', dpi=150)
print('saved', f'{run}/plot.png')
```

Run it:

```bash
python3 plot.py results/abrDynamic_run1
```

**What to expect:** the chosen bitrate follows the cap with a delay. When the cap drops, the buffer drains, and a stall (red line) can occur if the buffer empties before the player switches down.

---

## Step 9: Compare ABR algorithms

Repeat Step 7 for each strategy, **three runs each**:

| Strategy          | Idea                                                               |
| ----------------- | ------------------------------------------------------------------ |
| `abrThroughput` | Picks the highest bitrate below the measured throughput            |
| `abrBola`       | Uses the buffer level to decide (BOLA algorithm)                   |
| `abrDynamic`    | Switches between throughput-based and BOLA depending on the buffer |

Use a consistent naming scheme: `results/abrBola_run1`, `results/abrBola_run2`, and so on.

Compute summary metrics with `summary.py`:

```python
import glob, os
import pandas as pd

rows = []
for d in sorted(glob.glob('results/*_run*')):
    p = pd.read_csv(f'{d}/player_log.csv')
    p = p[p.bitrate_kbps.notna()]
    switches = (p.event == 'switch').sum()
    stalls = (p.event == 'stall').sum()
    rows.append({
        'run': os.path.basename(d),
        'avg_bitrate_kbps': round(p.bitrate_kbps.mean()),
        'switches': switches,
        'stall_events': stalls,
        'min_buffer_s': p.buffer_s.min(),
    })

df = pd.DataFrame(rows)
df['strategy'] = df.run.str.split('_').str[0]
print(df.to_string(index=False))
print()
print(df.groupby('strategy').mean(numeric_only=True).round(1))
df.to_csv('results/summary.csv', index=False)
```

```bash
python3 summary.py
```

Put the grouped table in your report and discuss the trade-offs: higher average bitrate versus more switches versus more stalls.

**Optional experiments:**

- Segment duration 2 s versus 4 s (re-encode with `-seg_duration 2` and `n_forced*2`)
- A different bandwidth schedule (sudden drop versus gradual decline)
- A different bitrate ladder (add a 6000k rung, or remove the 300k rung)

---

## Step 10: Clean up the network shaping

```bash
sudo tc qdisc del dev lo root
```

Always do this when you finish, otherwise all later loopback traffic on port 8080 stays shaped.

---

## Step 11 (Extension): A CDN-style caching proxy

This demonstrates the role of a CDN: an edge cache that serves repeated requests without touching the origin.

Create `/etc/nginx/conf.d/cdn.conf`:

```nginx
proxy_cache_path /var/cache/nginx/dash levels=1:2 keys_zone=dashcache:10m
                 max_size=1g inactive=10m use_temp_path=off;

server {
    listen 8081;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_cache dashcache;
        proxy_cache_valid 200 10m;
        add_header X-Cache-Status $upstream_cache_status;
        add_header Access-Control-Allow-Origin *;
    }
}
```

```bash
sudo mkdir -p /var/cache/nginx/dash
sudo nginx -t && sudo systemctl reload nginx
```

Test it:

```bash
# first request: MISS (fetched from the origin)
curl -sI http://localhost:8081/video/manifest.mpd | grep -i x-cache
# second request: HIT (served from the cache)
curl -sI http://localhost:8081/video/manifest.mpd | grep -i x-cache
```

Then:

1. Change the player URL to `http://localhost:8081/video/manifest.mpd`.
2. Watch the video twice. Compare the origin log (`/var/log/nginx/dash_access.log`) after the first and second viewing: the second viewing should produce almost no new origin requests.
3. Count requests with `grep -c m4s /var/log/nginx/dash_access.log`.

For the report, explain how this maps to real CDNs: content is replicated near users, which reduces latency and origin load, and DASH's plain-HTTP segments are cache-friendly.

**Note:** the `tc` rule from Step 5 shapes port 8080, which also affects the proxy-to-origin traffic. For the CDN test, run without `tc`, or change the filter to port 8081.

---

## Step 12: Write the report

Suggested outline:

1. **Introduction:** why adaptive streaming exists (varying bandwidth, device diversity)
2. **Background:** HTTP streaming, DASH, MPD structure, ABR algorithms, buffering and stalls, CDNs
3. **Experimental setup:** encoding ladder, nginx, dash.js, `tc` schedule, logging method
4. **Results:** plots for each strategy, the summary table
5. **Discussion:** how each algorithm reacts to bandwidth drops, quality versus stall trade-off, effect of the CDN cache
6. **Limitations:** loopback only (no real RTT or packet loss), one video, a small number of runs
7. **Conclusion**
8. **References**

**References:**

1. Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., Section 2.6
2. ISO/IEC 23009-1 (MPEG-DASH)
3. ffmpeg and dash.js documentation

---

## Troubleshooting

| Problem                                       | Likely cause and fix                                                                                                                    |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Video does not play, console shows CORS error | Missing `Access-Control-Allow-Origin` header. Check the nginx config and reload                                                       |
| MPD downloads instead of loading              | Wrong MIME type. Make sure `application/dash+xml mpd;` is in `types`                                                                |
| 403 Forbidden from nginx                      | `www-data` cannot read your home directory. Use `chmod o+x /home/YOURUSER` or move files to `/var/www/dash`                       |
| Quality never changes                         | The top bitrate is below your cap, or segments do not start with keyframes. Re-check Step 2 and use caps that fall below the 3000k rung |
| `tc` seems to have no effect                | Wrong port or direction in the filter. Test with the `curl` speed test in Step 5                                                      |
| Player log is empty                           | The page was not open long enough, or the console shows an error. Check the browser console                                             |
| Results differ wildly between runs            | Use a fresh tab each time, close other tabs, avoid other network activity, and average three runs                                       |

---

## Deliverables checklist

- [ ] Encoded video, segments and `manifest.mpd`
- [ ] nginx configs (`dash.conf`, and `cdn.conf` if you did the extension)
- [ ] `index.html`, `bw_schedule.sh`, `plot.py`, `summary.py`
- [ ] Raw logs for every run in `results/`
- [ ] Plots and the summary table
- [ ] Final report and a short README for reproducing the experiment

---

## Suggested 4-week plan

| Week | Tasks                                                             | Milestone                                           |
| ---- | ----------------------------------------------------------------- | --------------------------------------------------- |
| 1    | Read Kurose & Ross 2.6 and the MPD part of the spec. Steps 0 to 4 | Video plays in the browser, you can explain the MPD |
| 2    | Steps 5 to 8                                                      | One complete run with logs and a plot               |
| 3    | Step 9: all strategies, three runs each, summary table            | Results folder with plots and table                 |
| 4    | Step 11 (CDN extension), Step 12 (report)                         | Report and reproducible project folder              |

If time is short, drop the optional experiments first, then the CDN extension. Keep the ABR comparison.
