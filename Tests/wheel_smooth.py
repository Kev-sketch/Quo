#!/usr/bin/env python3
"""A mouse wheel's notch glides without a lurch, even with the app's main
thread busy (SmoothWheel.swift), in a hidden probe.

Build first (`./build.sh`), then `python3 Tests/wheel_smooth.py`. The bench
turns the wheel over a long page, as a mouse without a trackpad's pixels
does, and reads back the steps SmoothWheel sent WebKit. Played once as it
is, and once with the app's main thread kept busy 30 ms in every 50, as a
slower Mac or a heavy page keeps it: a user's recording (1 Dec 2026) showed
the page standing still for frames, then jumping to catch up. A notch is
an ease-out, so its steps only ever get smaller; a step bigger than the one
before is that catch-up lurch. The page still goes the whole way.
"""
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("wheel-smooth")
PAGE = """<!doctype html><title>long</title><style>body{margin:0}div{height:60000px;
background:repeating-linear-gradient(#eee 0 40px,#ccc 40px 80px)}</style><div></div>"""


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        data = PAGE.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


sv.srv.RequestHandlerClass = H


def notch(page, busy, again=True):
    sv.cmd({"do": "select", "id": page})
    sv.ev(page, "scrollTo(0, 0); 1")
    time.sleep(0.4)
    sv.cmd({"do": "wheelsteps"})
    if busy:
        sv.cmd({"do": "jank", "ms": 30, "every": 50, "for": 900})
    sv.cmd({"do": "wheel", "id": page, "notch": -3})
    time.sleep(1.2)
    steps = [-s[1] for s in sv.cmd({"do": "wheelsteps"})["steps"]]
    went = float(sv.ev(page, "scrollY"))
    # A hidden copy's page isn't always in a window, and a page out of one
    # gets the notch whole (SmoothWheel.take): once more, then.
    if not steps and again:
        return notch(page, busy, again=False)
    return steps, went


def lurches(steps):
    """Steps bigger than the one before, by more than a point of rounding."""
    return [(i, steps[i - 1], steps[i]) for i in range(1, len(steps)) if steps[i] > steps[i - 1] + 1]


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True)
        sv.launch()
        page = sv.page("long"); time.sleep(1.2)
        for busy in (False, True):
            steps, went = notch(page, busy)
            name = "main thread busy" if busy else "as it is"
            print(f"{name}: {len(steps)} steps, went {went:.0f}:", steps)
            t.ok(f"{name}: the notch goes the whole way (120 points)", abs(went - 120) <= 1, went)
            t.ok(f"{name}: played out in steps, not all at once", len(steps) >= 8, len(steps))
            t.ok(f"{name}: an even glide, no step bigger than the one before", not lurches(steps), lurches(steps))
    finally:
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
