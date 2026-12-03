#!/usr/bin/env python3
"""A link's right-click menu: Open Link in Private Tab, in a hidden probe.

Build first (`./build.sh`), then `python3 Tests/link_private.py`. The right
button is pressed on a link through the page's own view, and the item is
chosen as the menu comes up (the bench's linkmenu, as in link_menu.py); no
window is made or shown.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

# Its own world, apart from the split suite's and link_menu.py's.
sv.use("link-private")

LINK = ("document.body.innerHTML = '<a href=\"{}\" style=\"display:block;"
        "font-size:60px;line-height:120px;padding:0 20px\">a link</a>'; true")


def menu(tab, pick, path):
    sv.ev(tab, LINK.format(f"{sv.BASE}/{path}")); time.sleep(0.3)
    r = sv.cmd({"do": "linkmenu", "id": tab, "x": 60, "y": 60, "pick": pick})
    time.sleep(0.5)
    return r


def tabs():
    return sv.cmd({"do": "tabs"})["tabs"]


def made(path):
    return [x for x in tabs() if x["url"].endswith("/" + path)]


def main():
    t = sv.T()
    try:
        # Split View off: right after Open Link in New Tab.
        sv.setup(); sv.launch()
        sv.sp("enabled", on=False); time.sleep(0.3)
        a = sv.page("a"); b = sv.page("b")
        sv.sp("select", id=a); time.sleep(0.4)
        r = menu(a, "Open Link in Private Tab", "shy")
        items = [i for i in r["menu"] if not i.startswith("Open Link in New Tab and")]
        t.ok("Split View off: the item is in the link menu, after Open Link in New Tab",
             "Open Link in Private Tab" in r["menu"]
             and items.index("Open Link in Private Tab") == items.index("Open Link in New Tab") + 1, r["menu"])
        new = made("shy")
        t.ok("Open Link in Private Tab: one new tab for the link", len(new) == 1, tabs())
        t.ok("…a private one", bool(new) and new[0]["shy"] is True, new)
        order = [x["id"] for x in tabs()]
        t.ok("…just after the tab it came from", bool(new) and order.index(new[0]["id"]) == order.index(a) + 1, order)
        st = sv.sp("state")
        t.ok("…behind: the tab you were on is still in front", st["activeID"] == a, st["activeID"])
        t.ok("the page it came from is still not private",
             next(x for x in tabs() if x["id"] == a)["shy"] is False)
        t.ok("…and loads the link", bool(new) and sv.ev(new[0]["id"], "location.pathname") == "/shy")
        # Its own store: a cookie set in the private tab isn't in the page's.
        if new:
            sv.ev(new[0]["id"], "document.cookie = 'kept=private; path=/'; document.cookie")
            time.sleep(0.3)
            t.ok("its cookies are its own, not the page's",
                 "kept=private" not in (sv.ev(a, "document.cookie") or ""), sv.ev(a, "document.cookie"))
        # With ⌥: the same, gone to.
        sv.sp("select", id=b); time.sleep(0.4)
        r = menu(b, "Open Link in Private Tab and Go to It", "shyfront")
        new = made("shyfront")
        st = sv.sp("state")
        t.ok("with ⌥, Open Link in Private Tab and Go to It: a private tab, in front",
             len(new) == 1 and new[0]["shy"] is True and st["activeID"] == new[0]["id"], (new, st["activeID"]))
        # From a private page: not there, since Open Link in New Tab already
        # opens a private tab from one.
        p = sv.cmd({"do": "open", "url": f"{sv.BASE}/private", "private": True})["id"]
        sv.sp("select", id=p); time.sleep(0.7)
        r = menu(p, "Open Link in Private Tab", "nowhere")
        t.ok("from a private page: no Open Link in Private Tab",
             "Open Link in Private Tab" not in r["menu"] and not made("nowhere"), r["menu"])
        r = menu(p, "Open Link in New Tab", "stillshy")
        new = made("stillshy")
        t.ok("…where Open Link in New Tab opens a private tab", len(new) == 1 and new[0]["shy"] is True, new)
    finally:
        t.done(); sv.finish()
    try:
        # With Split View on, it follows Open Link in Split View.
        sv.setup(splitView=True); sv.launch()
        a = sv.page("a")
        sv.sp("select", id=a); time.sleep(0.4)
        r = menu(a, "Open Link in Private Tab", "shysplit")
        items = [i for i in r["menu"] if not i.startswith("Open Link in New Tab and")]
        t.ok("Split View on: after Open Link in Split View",
             "Open Link in Private Tab" in items
             and items.index("Open Link in Private Tab") == items.index("Open Link in Split View") + 1, r["menu"])
        new = made("shysplit")
        t.ok("Split View on: still a private tab, in no pair",
             len(new) == 1 and new[0]["shy"] is True
             and not any(new[0]["id"] in s["tabs"] for s in sv.sp("state")["splits"]), new)
    finally:
        t.done(); sv.finish()
    sys.exit(1 if t.failed else 0)


if __name__ == "__main__":
    main()
