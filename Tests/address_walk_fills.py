#!/usr/bin/env python3
"""↓ through the address bar's list fills the field with the row walked to,
to be changed before Return, as Chrome's and Safari's do; walking off the
top, or Escape, puts back what was typed (Browser.walkTab, unpickTab).

Build first (`./build.sh`), then `python3 Tests/address_walk_fills.py`.
Hidden probe; keys go to the field's editor, as the bench's tab-type does.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_view as sv  # noqa: E402

sv.use("address-walk-fills")
TYPED = "127.0"


def main():
    t = sv.T()
    try:
        sv.setup(sidebar=True, **{"sidebar.addressBar": True})
        sv.launch()
        sv.page("temu"); sv.page("tello"); time.sleep(2)

        # The field takes a moment to come up in a hidden copy: asked again.
        r = None
        for attempt in range(8):
            try:
                r = sv.cmd({"do": "tab-type", "text": TYPED, "clear": True})
                break
            except RuntimeError:
                time.sleep(1.5)
        t.ok("typed: a list to walk", len(r["offers"]) >= 2 and r["picked"] == -1, r["offers"])
        first = r["offers"][0].split(" | ")[0]
        second = r["offers"][1].split(" | ")[0]

        r = sv.cmd({"do": "tab-type", "keys": ["down"]})
        t.ok("↓: the field holds the row walked to", r["picked"] == 0 and r["field"] == first, (r["field"], first))
        t.ok("…with the caret at its end, nothing selected", r["selected"] == [len(first), 0], r["selected"])

        r = sv.cmd({"do": "tab-type", "keys": ["down"]})
        t.ok("↓ again: the next row", r["picked"] == 1 and r["field"] == second, (r["field"], second))

        r = sv.cmd({"do": "tab-type", "keys": ["up", "up"]})
        t.ok("off the top: what was typed is back", r["picked"] == -1 and r["field"].startswith(TYPED), r["field"])

        r = sv.cmd({"do": "tab-type", "keys": ["down", "escape"]})
        t.ok("Escape on a row: what was typed is back, still editing",
             r["picked"] == -1 and r["field"].startswith(TYPED) and r["editing"], (r["field"], r["editing"]))

        r = sv.cmd({"do": "tab-type", "keys": ["down", "x"]})
        t.ok("typing over a row walked to changes it, from there",
             r["picked"] == -1 and r["field"].startswith(first + "x"), r["field"])
    finally:
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
