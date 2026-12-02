#!/usr/bin/env python3
"""The tab's reading fill still follows the page, with the page telling the
app where it is at most ten times a second (Tab.swift's script): mid-way
while it scrolls, and exactly where it stops. Hidden probe.

Build first (`./build.sh`), then `python3 Tests/reading_fill_reports.py`.
"""
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("reading-fill-reports")
PAGE = """<!doctype html><title>long</title><style>body{margin:0}div{height:20000px}</style><div></div>"""


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        data = PAGE.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


sv.srv.RequestHandlerClass = H


def reading(page):
    return next(x["reading"] for x in sv.cmd({"do": "tabs"})["tabs"] if x["id"] == page)


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True)
        sv.launch()
        page = sv.page("long"); time.sleep(1.2)
        t.ok("at the top: none read", reading(page) == 0, reading(page))
        # Two fingers down the page, and where the fill is half way through.
        seen = []
        go = threading.Thread(target=lambda: sv.cmd({"do": "wheel", "id": page, "dy": -1500, "steps": 60, "ms": 1500}))
        go.start()
        time.sleep(0.5)
        seen.append(reading(page))
        go.join()
        time.sleep(0.6)
        end = reading(page)
        exact = float(sv.ev(page, "Math.round(scrollY / (document.documentElement.scrollHeight - innerHeight) * 100) / 100"))
        t.ok("while it scrolls, the fill moves", 0 < seen[0] < end, (seen, end))
        t.ok("where it stops, the fill says exactly where", abs(end - exact) < 0.011, (end, exact))
    finally:
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
