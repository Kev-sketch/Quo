#!/usr/bin/env python3
"""A download's speed and time left (FetchEntry.bytesPerSecond), in a hidden probe.

Build first (`./build.sh`), then `python3 Tests/download_speed.py`. A local
server sends a 40 MB file at about 2 MB a second; the probe reads what the
download's rows say while it comes in (the bench's "fetches"), then pauses
the server's sending to see the speed go and Stalled take its place. The
file lands in the probe's own Downloads folder, never yours. Nothing here
makes, shows or brings forward a window.
"""
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("download-speed")
SIZE = 40 * 1024 * 1024
CHUNK = 64 * 1024
RATE = 2 * 1024 * 1024  # bytes a second
hold = threading.Event()  # set: the server stops sending for a while


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/film.bin"):
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", 'attachment; filename="film.bin"')
            self.send_header("Content-Length", str(SIZE))
            self.end_headers()
            sent = 0
            try:
                while sent < SIZE:
                    while hold.is_set():
                        time.sleep(0.2)
                    n = min(CHUNK, SIZE - sent)
                    self.wfile.write(b"\0" * n)
                    sent += n
                    time.sleep(n / RATE)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        data = b"<!doctype html><title>start</title><a id=go href='/film.bin'>film</a>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


sv.srv.RequestHandlerClass = H


def fetch():
    rows = sv.cmd({"do": "fetches"})["fetches"]
    return rows[0] if rows else None


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True)
        sv.launch()
        tab = sv.page("start")
        sv.cmd({"do": "tap", "id": tab, "selector": "#go"})
        time.sleep(1)
        first = fetch()
        t.ok("the download is under way", first is not None and first["state"] == "downloading", first)
        t.ok("no speed in its first second", first is not None and first["speed"] is None, first)
        time.sleep(5)
        row = fetch()
        rate = (row or {}).get("bytesPerSecond") or 0
        t.ok("a speed once it has run a few seconds, near the server's 2 MB/s",
             1.2 * 1024 * 1024 < rate < 3.0 * 1024 * 1024, row)
        t.ok("written as the Mac writes sizes, per second", str((row or {}).get("speed") or "").endswith("MB/s"), row)
        t.ok("and a time left", "left" in str((row or {}).get("left") or ""), row)

        hold.set()
        time.sleep(12)
        row = fetch()
        t.ok("nothing coming in: stalled, no speed, no time left",
             row is not None and row["stalled"] and row["speed"] is None and row["left"] is None, row)
        hold.clear()
        time.sleep(4)
        row = fetch()
        t.ok("coming in again: the speed is back", row is not None and not row["stalled"] and row["speed"], row)
    finally:
        hold.clear()
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
