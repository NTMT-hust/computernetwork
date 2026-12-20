"""Serve the standalone DASH demo from this directory."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parent

class Handler(SimpleHTTPRequestHandler):
    def guess_type(self, path):
        lower = path.lower()
        if lower.endswith(".mpd"):
            return "application/dash+xml"
        if lower.endswith(".m4s") or lower.endswith(".mp4"):
            return "video/mp4"
        return super().guess_type(path)


def main():
    parser = argparse.ArgumentParser(description="Serve the standalone MPEG-DASH demo")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(ROOT)))
    print(f"DASH demo: http://127.0.0.1:{args.port}/index.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping DASH demo server.")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
