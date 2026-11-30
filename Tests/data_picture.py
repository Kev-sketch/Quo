#!/usr/bin/env python3
"""A picture given as a data: address, opened by its page, draws (Browser's
decide, Browser.dataPicture), in a hidden probe.

Build first (`./build.sh`), then `python3 Tests/data_picture.py`. WebKit
refuses a page sending a whole tab to data:, so Open Image in New Window on
one, or a link to one, left a blank tab. Checked, with real clicks:
- a data: picture opened in a new tab draws, and the tab is named for it;
- a link to one in the same tab draws;
- a data: web page and a data: SVG stay refused.
Nothing here shows or brings forward a window.
"""
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("data-picture")
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAYAAACNMs+9AAAAFUlEQVR42mP8z8BQz0AEYBxVSF+FABJADveWkH6oAAAAAElFTkSuQmCC"
HTML = "data:text/html,<title>phish</title><h1>sign in</h1>"
SVG = "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>"


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = (f"<!doctype html><title>app</title><style>a{{display:block;font-size:26px;margin:12px}}</style>"
                f"<a id=blank target=_blank href=\"{PNG}\">picture, new tab</a>"
                f"<a id=same href=\"{PNG}\">picture, this tab</a>"
                f"<a id=html target=_blank href=\"{HTML}\">data page</a>"
                f"<a id=svg target=_blank href=\"{SVG}\">svg</a>")
        data = body.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


sv.srv.RequestHandlerClass = H


def tabs():
    return sv.cmd({"do": "tabs"})["tabs"]


def opened(page, selector):
    before = {x["id"] for x in tabs()}
    sv.cmd({"do": "select", "id": page}); time.sleep(0.4)
    sv.cmd({"do": "tap", "id": page, "selector": selector})
    time.sleep(1.8)
    return [x for x in tabs() if x["id"] not in before]


def pictures(id):
    return sv.ev(id, "location.protocol + document.images.length")


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True)
        sv.launch()
        page = sv.page("app"); time.sleep(0.8)

        new = opened(page, "#blank")
        t.ok("a data: picture in a new tab draws", len(new) == 1 and pictures(new[0]["id"]) == "data:1", new)
        label = next((x["label"] for x in tabs() if new and x["id"] == new[0]["id"]), "")
        t.ok("…and its row is named for it, not the whole address", label == "PNG image · 10×10", label)

        new = opened(page, "#html")
        t.ok("a data: web page stays refused", all(x["view"] in ("", "about:blank") for x in new), new)
        new = opened(page, "#svg")
        t.ok("a data: SVG stays refused", all(x["view"] in ("", "about:blank") for x in new), new)

        page = sv.page("app"); time.sleep(0.8)
        opened(page, "#same")
        t.ok("a link to a data: picture in the same tab draws", pictures(page) == "data:1", pictures(page))
    finally:
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
