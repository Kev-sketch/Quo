#!/usr/bin/env python3
"""Pop-up ads riding on a click, and tab-unders, stopped (PopupAds.swift), in
a hidden probe.

Build first (`./build.sh`), then `python3 Tests/popup_ads.py`. A local page
plays each trick some sites use, clicked with real mouse
events (the bench's tap), and the windows that must still open:
- a plain link whose click also opens another site: the ad stopped, the link followed;
- a target=_blank link that also opens an ad: the ad stopped, the link's own tab opens;
- a click on plain text that opens an ad: stopped;
- an invisible layer over the page that catches the first click: stopped;
- a site a filter list names as a pop-up server: stopped;
- a tab-under: the link's tab opens, the page stays where it was;
- a button opening another site, a sized share window, the page's own
  site: all open as before;
- with the setting off, the ad opens as it used to.
Sized windows open as tabs here (tabs.popupWindows off), so no window is
made. Nothing here shows or brings forward a window.
"""
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("popup-ads")
PORT = None
AD = "http://ads.example"


def app_page():
    other = f"http://localhost:{PORT}"
    return f"""<!doctype html><meta charset=utf-8><title>app</title>
<style>a,button,p{{display:block;font-size:22px;margin:14px}}</style>
<a id=plain href="{other}/real" onclick="window.open('{AD}/a')">plain link</a>
<a id=blank href="{other}/real" target=_blank onclick="window.open('{AD}/b')">blank link</a>
<p id=text>Some text to click</p>
<button id=other onclick="window.open('{other}/other')">another site's button</button>
<button id=share onclick="window.open('https://share.example/s','_blank','width=500,height=400')">share</button>
<button id=listed onclick="window.open('http://pop.listed.test/')">listed</button>
<a id=under href="{other}/real" target=_blank onclick="setTimeout(() => location.href = '{AD}/under', 30)">tab under</a>
<a id=same href="/two" onclick="window.open('/three')">same site</a>
<script>document.getElementById('text').addEventListener('click', () => window.open('{AD}/c'))</script>"""


COVER = f"""<!doctype html><meta charset=utf-8><title>cover</title>
<style>a{{display:block;font-size:22px;margin:40px}}
#veil{{position:fixed;inset:0;z-index:9;background:transparent}}</style>
<a id=link href="/two">a link under a veil</a>
<div id=veil></div>
<script>document.getElementById('veil').addEventListener('click', e => {{
  window.open('{AD}/cover'); e.currentTarget.remove(); }})</script>"""


def site_wide(first):
    """A site-wide click: a copy of the page in a new tab, and the page
    swapping itself for an ad behind it, in either order."""
    steps = ("window.open(location.href); location.href = '%s/swap';" if first == "copy"
             else "location.href = '%s/swap'; window.open(location.href);") % AD
    return f"""<!doctype html><meta charset=utf-8><title>site-wide</title>
<style>p{{font-size:22px;margin:40px}}</style><p id=text>Results, anywhere on the page</p>
<script>document.addEventListener('click', () => {{ {steps} }}, {{ once: true }})</script>"""


def player():
    """A player whose ad script uses the ad's window without a check, as
    the sites that broke do: with null for a window, it threw before the
    video started."""
    ad = f"http://localhost:{PORT}/adhit"
    return f"""<!doctype html><meta charset=utf-8><title>player</title>
<style>#play{{width:480px;height:270px;background:#222;margin:30px}}</style><div id=play></div>
<script>document.getElementById('play').addEventListener('click', () => {{
  const w = window.open('{ad}'); w.blur(); window.focus(); w.location = '{ad}-again';
  document.title = 'played'; }})</script>"""


ASKED = []


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        ASKED.append(path)
        if path == "/player":
            data = player().encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
            return
        body = (app_page() if path == "/app" else COVER if path == "/cover"
                else site_wide("copy") if path == "/copyfirst" else site_wide("swap") if path == "/swapfirst"
                else f"<!doctype html><title>{path}</title><h1>{path}</h1>")
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


sv.srv.RequestHandlerClass = H
PORT = sv.srv.server_port


def tabs():
    return sv.cmd({"do": "tabs"})["tabs"]


def url_of(id):
    return next((x["url"] for x in tabs() if x["id"] == id), None)


def case(path, selector, wait=1.4):
    """A fresh page, a real click on `selector`; what came of it."""
    page = sv.page(path.strip("/"))
    time.sleep(0.8)
    sv.cmd({"do": "popupads"})  # clears the last
    before = {x["id"] for x in tabs()}
    sv.cmd({"do": "tap", "id": page, "selector": selector})
    time.sleep(wait)
    new = [x for x in tabs() if x["id"] not in before]
    return page, new, sv.cmd({"do": "popupads"})["last"]


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True, **{"tabs.popupWindows": False})
        sv.launch()
        sv.cmd({"do": "popupads", "hosts": ["listed.test"]})

        page, new, last = case("/app", "#plain")
        t.ok("a plain link that also opens an ad: the ad stopped", last == "besideLink" and not new, (last, new))
        t.ok("…and the link is followed", "/real" in (url_of(page) or ""), url_of(page))

        page, new, last = case("/app", "#blank")
        t.ok("a new-tab link that also opens an ad: the ad stopped", last == "besideLink", last)
        t.ok("…and the link's own tab opens", [urlparse(x["url"]).path for x in new] == ["/real"], new)

        page, new, last = case("/app", "#text")
        t.ok("a click on plain text that opens an ad: stopped", last == "inert" and not new, (last, new))

        page, new, last = case("/cover", "#link")
        t.ok("an invisible layer over the page: stopped", last == "cover" and not new, (last, new))

        page, new, last = case("/app", "#listed")
        t.ok("a filter list's pop-up server: stopped", last == "listed" and not new, (last, new))

        page, new, last = case("/app", "#under", wait=2)
        t.ok("a tab-under: the link's tab opens", [urlparse(x["url"]).path for x in new] == ["/real"], new)
        t.ok("…and the page stays where it was", last == "tabUnder" and urlparse(url_of(page) or "").path == "/app",
             (last, url_of(page)))

        for path, said in (("/copyfirst", "a copy of the page, then the swap"), ("/swapfirst", "the swap, then a copy")):
            page, new, last = case(path, "#text", wait=2)
            t.ok(f"a site-wide click ({said}): no new tab", not new, new)
            t.ok(f"…and the page stays where it was", urlparse(url_of(page) or "").path == path, (last, url_of(page)))

        page, new, last = case("/player", "#play", wait=2)
        title = next((x["title"] for x in tabs() if x["id"] == page), "")
        t.ok("a player that uses the ad's window: the ad stopped", last == "inert" and not new, (last, new))
        t.ok("…and its script carries on (the video would start)", title == "played", title)
        t.ok("…and the ad's address is never asked for", not any(p.startswith("/adhit") for p in ASKED), ASKED[-6:])

        page, new, last = case("/app", "#other")
        t.ok("another site's button: opens", last == "" and len(new) == 1, (last, new))

        page, new, last = case("/app", "#share")
        t.ok("a sized share window: opens", last == "" and len(new) == 1, (last, new))

        page, new, last = case("/app", "#same")
        t.ok("the page's own site: opens", last == "" and len(new) == 1, (last, new))

        # Always Allow from the tab's sign: the site's windows open, ads and all.
        page = sv.page("app"); time.sleep(0.8)
        sv.cmd({"do": "popups", "id": page, "action": "allow"})
        sv.cmd({"do": "popupads"})
        before = {x["id"] for x in tabs()}
        sv.cmd({"do": "tap", "id": page, "selector": "#text"}); time.sleep(1.4)
        new = [x for x in tabs() if x["id"] not in before]
        last = sv.cmd({"do": "popupads"})["last"]
        t.ok("a site you allowed pop-ups from: its windows open", last == "" and len(new) == 1, (last, new))
        sv.cmd({"do": "popups", "action": "remove", "site": "127.0.0.1"})

        sv.cmd({"do": "popupads", "on": False})
        page, new, last = case("/app", "#plain")
        t.ok("setting off: the ad opens as it used to", last == "" and len(new) == 1, (last, new))
        sv.cmd({"do": "popupads", "on": True})
    finally:
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
