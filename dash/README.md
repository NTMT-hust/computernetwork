# Standalone DASH demo

This folder contains the DASH player, encoded video, bandwidth schedule, and analysis scripts. It can be demoed without the root dashboard.

## 1. Serve the player

From this folder, start the included static server:

```bash
cd /home/nguyen-tri/Documents/Comnet/project/dash
python3 server.py
```

Open `http://127.0.0.1:8000/index.html`. If port 8000 is already occupied, stop the other local server first, or use another port and update the traffic-control filter to match it.

The player has a strategy selector for Dynamic, Throughput, and BOLA. Start playback before the bandwidth schedule. The page records player samples and can download `player_log.csv`.

## 2. Configure Linux bandwidth shaping once

The schedule changes HTB class `1:20` on loopback. The existing configuration must contain qdisc `1:`, classes `1:10` and `1:20`, and a filter matching the server's source port, **8000**.

Inspect it with:

```bash
sudo tc qdisc show dev lo
sudo tc class show dev lo
sudo tc filter show dev lo parent 1:
```

If the qdisc and classes are not present, create them:

```bash
sudo tc qdisc add dev lo root handle 1: htb default 10
sudo tc class add dev lo parent 1: classid 1:10 htb rate 1gbit
sudo tc class add dev lo parent 1: classid 1:20 htb rate 4000kbit ceil 4000kbit
sudo tc filter add dev lo protocol ip parent 1: prio 1 u32 match ip sport 8000 0xffff flowid 1:20
```

Do not run the `add` commands again if those objects already exist. If the filter shows a different source port, change it to 8000 or serve the page on the port already configured.

## 3. Run a trial

In a second regular terminal, also in this folder, run:

```bash
./bw_schedule.sh
```

Enter your sudo password if prompted. Keep the player running while the script applies five 40-second bandwidth phases. The schedule prints each phase and exits after about 200 seconds. A successful run ends with a final `0` row in `bw_log.csv`.

The bandwidth schedule must run in a normal Linux terminal because it needs `sudo` to change `tc` settings. Its CSV is written in this folder as a regular user-owned file.

## 4. Save logs and plot the run

Click **Download player log** in the browser. Then, from this folder, save both logs and generate the plot:

```bash
mkdir -p results/abrDynamic_run2
cp ~/Downloads/player_log.csv results/abrDynamic_run2/player_log.csv
cp bw_log.csv results/abrDynamic_run2/bw_log.csv
python3 plot.py results/abrDynamic_run2
python3 summary.py
```

Change `abrDynamic_run2` to a unique name for each trial. `plot.py` writes `plot.png` in that run folder. `summary.py` prints a summary of all run folders and writes `results/summary.csv`.

The analysis scripts need pandas and matplotlib. If they are missing, install them in the Python environment you use for the demo.
