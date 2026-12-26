# Hack-mas submission draft (DO NOT submit without tuan approval)

**Code:** https://github.com/fabbas1904/tenggat
**Demo:** demo.mp4 in repo + live Sprite URL (pending signup)

**Description (1–2 sentences):**
Tenggat is a personal deadline agent that lives on a Fly.io Sprite: it reads
briefs, contracts and invoices from Box through a Sprites connector (the
token never enters the Sprite), extracts deadlines/amounts/deliverables in
Indonesian and English into persistent memory, and uploads a morning brief
back to Box.

**Social post draft (needs tuan approval):**
Built Tenggat for @flydotio Hack-mas 🎄⏰ A personal deadline agent living
on a Sprite: drop briefs in Box, it reads them via a Sprites connector
(zero tokens inside), remembers every deadline, and uploads your morning
brief back. github.com/fabbas1904/tenggat

## Remaining steps
1. Fly.io signup (Free plan, $1 credit, no card per official docs) — tuan OAuth/password step; STOP if card requested.
2. Create Sprite, clone repo, add Box connector (needs Box account), grant Sprite access.
3. Run `python3 agent.py sync`, verify /api/connected live, serve desk on Sprite URL.
4. Tuan approves social post + final submission before 1 Jan 2027 24:00 PST
   (= 2 Jan 2027 15:00 WIB).
