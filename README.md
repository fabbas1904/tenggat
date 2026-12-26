# ⏰ Tenggat — a personal deadline agent on a Fly.io Sprite

**Tenggat** (Indonesian for *deadline*) is a personal agent that lives on a
Fly.io Sprite. You drop briefs, contracts, bounty rules and invoices into
**Box**; Tenggat reads them through a **Sprites connector** — the Box token
never enters the Sprite — extracts every deadline, amount and deliverable
(Indonesian and English), remembers them on the Sprite's persistent disk,
scores urgency, and uploads a morning brief back to Box.

Built during **Fly.io Hack-mas** (26 Dec 2026 – 1 Jan 2027).

## Why a Sprite?
- **Persistent filesystem** — memory survives sleep/wake; checkpoint before
  risky changes, restore in seconds.
- **Connector gateway** — the agent calls Box with zero credentials inside
  the machine. A prompt-injected document cannot leak a token that isn't there.
- **Sleeps when idle** — a morning-brief agent should cost ~nothing at 3am.

## Run it
```sh
python3 agent.py demo      # ingest samples, print the brief
python3 server.py          # web desk on :8080
python3 agent.py sync      # inside a Sprite: Box -> memory -> brief -> Box
python3 -m pytest tests/   # or: python3 -m unittest discover tests
```

## On a Sprite
1. Create a Sprite and clone this repo into it.
2. In the Fly dashboard, add the **Box connector** and grant this Sprite access.
3. `python3 agent.py sync` — discovery goes through the connector gateway
   (`/v1/gateway/list`), no `Authorization` header, no token on disk.
4. Serve the desk: `PORT=8080 python3 server.py` behind the Sprite URL.
5. `GET /api/connected` proves the live connector route.

## Design choices
- **Stdlib only** — nothing to install on a fresh Sprite, nothing to break.
- **Deterministic extraction** — dates/amounts/actions are parsed, not
  hallucinated; every deadline keeps its source context.
- **Honest fallback** — outside a Sprite, sync reports "not connected"
  instead of pretending.

MIT licensed.
