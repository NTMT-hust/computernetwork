"""Local dashboard for the MPEG-DASH coursework demo. Run with python dash_control.py."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import csv, json, math, mimetypes, os, re, shlex, shutil, signal, subprocess, sys, threading, urllib.parse

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "video"
RESULTS = ROOT / "results"
RUNS = ROOT / "dash" / "results"
VIDEO.mkdir(exist_ok=True)
RESULTS.mkdir(exist_ok=True)
lock = threading.Lock()
events = []
process = None
active_command = None
active_kind = None
stop_requested = False
last_command_kind = None
last_command_code = None

def log(line, kind="output"):
    with lock:
        events.append({"id": len(events), "text": line.rstrip(), "kind": kind})
        if len(events) > 1200: del events[:200]

def video_items():
    items = []
    for p in sorted(VIDEO.iterdir()):
        if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".avi"}:
            slug = p.stem
            out = VIDEO / slug
            manifest = out / "manifest.mpd"
            items.append({"name": p.name, "key": slug, "url": "/video/"+urllib.parse.quote(slug)+"/manifest.mpd" if manifest.exists() else "/video/"+urllib.parse.quote(p.name), "encoded": manifest.exists(), "source": "/video/"+urllib.parse.quote(p.name)})
        elif p.is_dir() and (p / "manifest.mpd").exists() and not any(x["key"] == p.name for x in items):
            items.append({"name": p.name, "key": p.name, "url": "/video/"+urllib.parse.quote(p.name)+"/manifest.mpd", "encoded": True, "source": None})
    return items

def result_items():
    items=[]
    RUNS.mkdir(parents=True,exist_ok=True)
    for folder in sorted((p for p in RUNS.iterdir() if p.is_dir()),key=lambda p:p.name):
        player_file=folder/"player_log.csv"
        bw_file=folder/"bw_log.csv"
        plot_file=folder/"plot.png"
        samples=[]
        player_rows=[]
        if player_file.is_file():
            try:
                with player_file.open(newline="",encoding="utf-8-sig") as handle:
                    for row in csv.DictReader(handle):
                        player_rows.append(row)
                        try:
                            bitrate=float(row.get("bitrate_kbps", ""))
                            if math.isfinite(bitrate): samples.append((row,bitrate))
                        except (TypeError,ValueError): pass
            except OSError: pass
        buffers=[]
        for row in player_rows:
            try:
                value=float(row.get("buffer_s", ""))
                if math.isfinite(value): buffers.append(value)
            except (TypeError,ValueError): pass
        items.append({
            "name":folder.name,
            "samples":len(samples),
            "average_bitrate_kbps":round(sum(x[1] for x in samples)/len(samples),1) if samples else None,
            "switches":sum(1 for row in player_rows if row.get("event","").strip().lower()=="switch"),
            "stalls":sum(1 for row in player_rows if row.get("event","").strip().lower()=="stall"),
            "minimum_buffer_s":round(min(buffers),2) if buffers else None,
            "player_log":f"/dash/results/{urllib.parse.quote(folder.name)}/player_log.csv" if player_file.is_file() else None,
            "bandwidth_log":f"/dash/results/{urllib.parse.quote(folder.name)}/bw_log.csv" if bw_file.is_file() else None,
            "plot":f"/dash/results/{urllib.parse.quote(folder.name)}/plot.png" if plot_file.is_file() else None,
            "can_plot":player_file.is_file() and bw_file.is_file(),
        })
    return items

def run_command(command, cwd=ROOT, display_command=None, show_command=True, kind="command", reserved=False):
    global process, active_command, active_kind, stop_requested, last_command_kind, last_command_code
    command_text = display_command or (command if isinstance(command,str) else shlex.join(str(part) for part in command))
    with lock:
        if not reserved:
            active_command = command_text
            active_kind = kind
            stop_requested = False
        last_command_kind = kind
        last_command_code = None
        if show_command:
            events.append({"id": len(events), "text": "$ " + command_text, "kind": "command"})
    child = None
    try:
        child = subprocess.Popen(command, cwd=cwd, shell=isinstance(command, str), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=(os.name != "nt"))
        with lock:
            process = child
            should_stop = stop_requested
        if should_stop: stop_process(child)
        for line in child.stdout: log(line)
        code = child.wait()
        with lock:
            last_command_kind=kind
            last_command_code=code
        log(f"Process finished with exit code {code}", "success" if code == 0 else "error")
    except Exception as e:
        with lock:
            last_command_kind=kind
            last_command_code=1
        log(str(e), "error")
    finally:
        with lock:
            if process is child or child is None:
                process = None
                active_command = None
                active_kind = None
                stop_requested = False

def stop_process(target):
    try:
        if os.name == "nt": target.terminate()
        else: os.killpg(target.pid,signal.SIGTERM)
    except (ProcessLookupError,OSError): pass

class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        path=urllib.parse.urlparse(self.path).path
        if path in {"/","/index.html","/app.js","/style.css"} or path.startswith("/dash/results/"):
            self.send_header("Cache-Control","no-store, no-cache, must-revalidate")
            self.send_header("Pragma","no-cache")
            self.send_header("Expires","0")
        super().end_headers()

    def translate_path(self, path):
        parsed = urllib.parse.urlparse(path).path
        if parsed.startswith("/dash/results/"):
            rel=urllib.parse.unquote(parsed[len("/dash/results/"):])
            target=(RUNS/rel).resolve()
            if RUNS.resolve() not in target.parents: return str(RUNS/"__missing__")
            return str(target)
        if parsed.startswith("/video/"):
            rel = urllib.parse.unquote(parsed[len("/video/"):])
            target = (VIDEO / rel).resolve()
            if target == VIDEO.resolve() or VIDEO.resolve() not in target.parents: return str(VIDEO / "__missing__")
            return str(target)
        return str(ROOT / (parsed.lstrip("/") or "index.html"))
    def guess_type(self, path):
        if path.endswith(".mpd"): return "application/dash+xml"
        return super().guess_type(path)
    def send_json(self, data, status=200):
        raw=json.dumps(data).encode(); self.send_response(status); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        path=urllib.parse.urlparse(self.path).path
        if path == "/api/videos": return self.send_json({"videos":video_items(),"ffmpeg":shutil.which("ffmpeg") is not None})
        if path == "/api/results": return self.send_json({"runs":result_items()})
        if path == "/api/logs":
            with lock:
                data=list(events)
                running=process is not None or active_command is not None
                command=active_command
                command_kind=active_kind
                exit_kind=last_command_kind
                exit_code=last_command_code
            return self.send_json({"logs":data,"running":running,"command":command,"command_kind":command_kind,"last_command_kind":exit_kind,"last_exit_code":exit_code})
        return super().do_GET()
    def do_POST(self):
        global active_command, active_kind, stop_requested, last_command_kind, last_command_code
        path=urllib.parse.urlparse(self.path).path
        try: body=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
        except Exception: return self.send_json({"error":"Invalid request"},400)
        if path == "/api/encode":
            key=Path(str(body.get("key",""))).stem
            src=VIDEO / (key + Path(str(body.get("filename",key+".mp4"))).suffix)
            # The source is selected by filename, sanitized to the input folder.
            src=VIDEO / Path(str(body.get("filename",""))).name
            if not src.is_file(): return self.send_json({"error":"Source video not found in video/"},404)
            if not shutil.which("ffmpeg"): return self.send_json({"error":"FFmpeg is not installed or not on PATH"},400)
            dest=VIDEO / Path(src.stem).name; dest.mkdir(exist_ok=True)
            cmd=["ffmpeg","-y","-i",str(src),"-map","0:v","-map","0:v","-map","0:v","-map","0:v","-map","0:a?","-c:v","libx264","-preset","veryfast","-force_key_frames","expr:gte(t,n_forced*4)","-sc_threshold","0","-b:v:0","300k","-s:v:0","426x240","-b:v:1","800k","-s:v:1","640x360","-b:v:2","1500k","-s:v:2","1280x720","-b:v:3","3000k","-s:v:3","1920x1080","-c:a","aac","-b:a","128k","-use_timeline","1","-use_template","1","-seg_duration","4","-adaptation_sets","id=0,streams=v id=1,streams=a","-f","dash",str(dest/"manifest.mpd")]
            threading.Thread(target=run_command,args=(cmd,),daemon=True).start(); return self.send_json({"started":True})
        if path == "/api/experiment":
            strategy=body.get("strategy","abrDynamic")
            if strategy not in {"abrThroughput","abrBola","abrDynamic"}: return self.send_json({"error":"Unknown strategy"},400)
            schedule=next((p for p in (ROOT/"bw_schedule.sh",ROOT/"dash"/"bw_schedule.sh") if p.is_file()),None)
            display_command=f"cd {schedule.parent if schedule else ROOT / 'dash'} && ./bw_schedule.sh"
            started=False
            if os.name == "nt":
                log("$ " + display_command + "  [not run]","command")
                log(f"Experiment selected: {strategy}","output")
                log("Experiment command not started: bandwidth shaping requires Linux and tc. Run the schedule in the configured Linux/VM environment.","error")
            elif schedule is None:
                log("$ " + display_command + "  [not run]","command")
                log(f"Experiment selected: {strategy}","output")
                log("Experiment command not started: bw_schedule.sh was not found in the project root or dash/.","error")
            elif not shutil.which("tc"):
                log("$ " + display_command + "  [not run]","command")
                log(f"Experiment selected: {strategy}","output")
                log("Experiment command not started: tc is not installed. Install iproute2 in the Linux/VM environment.","error")
            else:
                with lock:
                    if process is not None or active_command is not None:
                        return self.send_json({"error":"A command is already running. Wait for it to finish before starting an experiment."},409)
                    active_command=display_command
                    active_kind="experiment"
                    stop_requested=False
                    last_command_kind="experiment"
                    last_command_code=None
                    events.append({"id":len(events),"text":"$ "+display_command,"kind":"command"})
                log(f"Experiment selected: {strategy}","output")
                started=True
                threading.Thread(target=run_command,args=(["bash","./bw_schedule.sh"],schedule.parent,display_command,False,"experiment",True),daemon=True).start()
            return self.send_json({"started":started,"strategy":strategy})
        if path == "/api/experiment/stop":
            with lock:
                if active_kind!="experiment": return self.send_json({"stopped":False,"reason":"No dashboard experiment schedule is running."})
                stop_requested=True
                target=process
            if target is not None: stop_process(target)
            return self.send_json({"stopped":True})
        if path == "/api/command":
            command=body.get("command","")
            if not isinstance(command,str) or not command.strip(): return self.send_json({"error":"Type a command first."},400)
            command=command.strip()
            with lock:
                if process is not None or active_command is not None:
                    return self.send_json({"error":"A command is already running. Wait for it to finish."},409)
                active_command=command
                active_kind="terminal"
                stop_requested=False
                events.append({"id":len(events),"text":"$ "+command,"kind":"command"})
            threading.Thread(target=run_command,args=(command,ROOT,command,False,"terminal",True),daemon=True).start()
            return self.send_json({"started":True})
        if path == "/api/plot":
            name=body.get("run","")
            if not isinstance(name,str) or not name or Path(name).name!=name: return self.send_json({"error":"Select a valid result run."},400)
            run_dir=(RUNS/name).resolve()
            if run_dir.parent!=RUNS.resolve() or not (run_dir/"player_log.csv").is_file() or not (run_dir/"bw_log.csv").is_file():
                return self.send_json({"error":"This run needs both player_log.csv and bw_log.csv before it can be plotted."},400)
            with lock:
                if process is not None or active_command is not None: return self.send_json({"error":"Wait for the running command to finish before plotting."},409)
            script=ROOT/"dash"/"plot.py"
            if not script.is_file(): return self.send_json({"error":"dash/plot.py was not found."},500)
            cmd=[sys.executable,str(script),str(run_dir)]
            display=f"python3 dash/plot.py dash/results/{name}"
            threading.Thread(target=run_command,args=(cmd,ROOT,display),daemon=True).start()
            return self.send_json({"started":True})
        if path == "/api/save-run":
            name=body.get("name","")
            player_log=body.get("player_log","")
            started_at=body.get("started_at")
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",name):
                return self.send_json({"error":"Use a run name containing only letters, numbers, dots, underscores, or hyphens."},400)
            if not isinstance(player_log,str) or len(player_log)>5_000_000:
                return self.send_json({"error":"Player log is missing or too large."},400)
            try:
                parsed=list(csv.reader(player_log.splitlines()))
                if len(parsed)<2 or parsed[0][:5]!=["t","bitrate_kbps","throughput_kbps","buffer_s","event"]:
                    return self.send_json({"error":"Player log has no samples or an unexpected CSV header."},400)
                bandwidth_file=ROOT/"dash"/"bw_log.csv"
                if not bandwidth_file.is_file(): return self.send_json({"error":"dash/bw_log.csv is missing. Run the bandwidth schedule first."},400)
                with bandwidth_file.open(newline="",encoding="utf-8-sig") as handle:
                    bandwidth_rows=list(csv.reader(handle))
                if len(bandwidth_rows)<2 or len(bandwidth_rows[-1])<2 or bandwidth_rows[-1][1].strip()!="0":
                    return self.send_json({"error":"The bandwidth schedule has not finished. Wait for its final 0 kbps log row."},409)
                if started_at is not None:
                    try:
                        if int(float(bandwidth_rows[0][0])) < float(started_at)-5:
                            return self.send_json({"error":"The bandwidth log is from an earlier run. Start a new experiment before saving."},409)
                    except (ValueError,IndexError,TypeError):
                        return self.send_json({"error":"Could not verify that the bandwidth log belongs to this run."},400)
            except (OSError,csv.Error) as error:
                return self.send_json({"error":f"Could not read experiment logs: {error}"},400)
            with lock:
                if process is not None or active_command is not None:
                    return self.send_json({"error":"Wait for the running command to finish before saving this run."},409)
            RUNS.mkdir(parents=True,exist_ok=True)
            destination=RUNS/name
            if destination.exists(): return self.send_json({"error":"That run folder already exists. Choose a new run name."},409)
            destination.mkdir()
            try:
                with (destination/"player_log.csv").open("w",encoding="utf-8",newline="") as handle:
                    handle.write(player_log)
                shutil.copyfile(bandwidth_file,destination/"bw_log.csv")
            except OSError as error:
                shutil.rmtree(destination,ignore_errors=True)
                return self.send_json({"error":f"Could not save run files: {error}"},500)
            return self.send_json({"saved":name})
        if path == "/api/upload":
            name=Path(str(body.get("name","video.mp4"))).name
            if Path(name).suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm", ".avi"}: return self.send_json({"error":"Unsupported video type"},400)
            import base64
            (VIDEO/name).write_bytes(base64.b64decode(body.get("data","")))
            return self.send_json({"saved":name})
        return self.send_json({"error":"Not found"},404)
    def log_message(self, fmt, *args): pass

if __name__ == "__main__":
    print("DASH control UI: http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1",8000),Handler).serve_forever()
