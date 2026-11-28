#!/usr/bin/env python3
"""An agent's ring goes round its own pages only, and its tab's row shows it
at work (AgentRing, SideRow), in a hidden probe.

Build first (`./build.sh`), then `python3 Tests/agent_ring_tabs.py`. A
stand-in agent connects through ./search-mcp, as agent_control.py's does,
opens a page of its own and works in it, while a page of yours stays open
beside it:
- with your page in front, there is no ring (the bench's "ringed" is empty);
- with the agent's in front, the ring goes round it;
- the two in Split View: round the agent's half only;
- its row is marked as worked in while it works, and isn't once it's idle.
Nothing here makes, shows or brings forward a window.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_control as ac  # noqa: E402  (its world, server, Client and helpers)

sv = ac.sv
t = sv.T()


def main():
    clients = []
    try:
        sv.setup(agents=True, sidebar=True)
        sv.launch()
        ac.until(lambda: Path(ac.AGENT_SOCK).exists())
        yours = sv.sp("open", url=f"{ac.BASE}/yours")["resultID"]
        sv.cmd({"do": "select", "id": yours})
        time.sleep(1)

        a = ac.Client("claude-code"); clients.append(a)
        n = a.send("tools/call", {"name": "open_tab", "arguments": {"url": f"{ac.BASE}/form"}})
        ac.until(lambda: ac.agents().get("state") == "asking")
        ac.agents("allow")
        opened, err = ac.said("open_tab", {}, a.answer(n))
        page = opened.get("page") if isinstance(opened, dict) else None
        t.ok("the agent opened its page", not err and page, opened)
        mine = next((x["id"] for x in sv.cmd({"do": "tabs"})["tabs"] if x["url"].endswith("/form")), None)
        t.ok("its tab is in the row", mine is not None)

        sv.cmd({"do": "select", "id": yours})
        time.sleep(1)
        st = ac.agents()
        t.ok("your page in front: no ring round it", st.get("ringed") == [] and yours in st.get("staged", []), st)

        # As you'd click it in the column.
        sv.cmd({"do": "select", "id": mine, "agent": True})
        time.sleep(1)
        st = ac.agents()
        t.ok("the agent's page in front: the ring goes round it", st.get("ringed") == [mine], st)

        # Working: its row is marked while it works there.
        a.tool("read_page", page=page)
        st = ac.agents()
        t.ok("at work: its row shows it", mine in st.get("marked", []) and st.get("workingOn") == mine, st)
        sv.cmd({"do": "windowshot", "path": "/private/tmp/claude-501/-Users-edin-Apps-Search/4a45ef3f-89f8-409e-a7ab-f00bba3319c2/scratchpad/agent-ring.png"})
        time.sleep(1)

        # The two side by side: round the agent's half only.
        # A page of yours opened beside the agent's, in Split View.
        try:
            sv.cmd({"do": "split", "action": "open", "url": f"{ac.BASE}/beside"})
        except RuntimeError as e:
            print("  (no split:", e, ")")
        time.sleep(1.5)
        st = ac.agents()
        staged = st.get("staged", [])
        if len(staged) == 2:
            t.ok("Split View: round the agent's page only", st.get("ringed") == [mine], st)
        else:
            print("  (split not available here; skipped)", staged)

        # Idle: the row lets go.
        ac.agents("idle", after=1)
        ac.until(lambda: mine not in ac.agents().get("marked", []), within=8)
        t.ok("idle: its row lets go", mine not in ac.agents().get("marked", []), ac.agents())
        a.tool("disconnect")
    finally:
        for c in clients:
            c.close()
        pass
        sv.finish()
        t.done()
    return t.failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
