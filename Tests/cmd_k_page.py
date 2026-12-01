#!/usr/bin/env python3
"""⌘K is the page's (Shortcuts.swift: Search Tabs… has no key), in a hidden
probe: a page that searches with ⌘K, as Slack, GitHub, Linear and Notion
do, gets the key, and Quo's tab search doesn't open over it.

Build first (`./build.sh`), then `python3 Tests/cmd_k_page.py`.
"""
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("cmd-k-page")
PAGE = """<!doctype html><title>app</title><input id=box><script>
addEventListener('keydown', e => { if (e.metaKey && e.key === 'k') { e.preventDefault(); document.title = 'searched'; } });
</script>"""


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        data = PAGE.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


sv.srv.RequestHandlerClass = H


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True)
        sv.launch()
        page = sv.page("app"); time.sleep(1)
        sv.cmd({"do": "tap", "id": page, "selector": "#box"}); time.sleep(0.4)
        sv.cmd({"do": "press", "code": 40, "chars": "k", "mods": ["cmd"], "letgo": True}); time.sleep(0.8)
        title = sv.ev(page, "document.title")
        t.ok("⌘K reaches the page", title == "searched", title)
        state = sv.sp("state")
        t.ok("…and Quo's tab search doesn't open", state.get("fieldShowing") is False and state.get("summoning") is False,
             {k: state.get(k) for k in ("fieldShowing", "summoning", "editing")})
    finally:
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
