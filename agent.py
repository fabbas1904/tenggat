#!/usr/bin/env python3
"""Tenggat — a personal deadline agent that lives on a Fly.io Sprite.

It reads briefs/contracts/invoices through the Sprites Box connector
(the credential never enters the Sprite), extracts deadlines, amounts and
deliverables in Indonesian + English, keeps persistent memory on the
Sprite filesystem, scores urgency, and uploads a morning brief back to Box.

Stdlib only. Runs anywhere; connector calls only succeed inside a Sprite.
"""
import json, os, re, sys, urllib.request, urllib.error
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("TENGGAT_DATA", ROOT / "data"))
DATA.mkdir(parents=True, exist_ok=True)
MEMORY = DATA / "memory.json"

MONTHS = {m: i + 1 for i, m in enumerate(
    ["januari", "februari", "maret", "april", "mei", "juni", "juli",
     "agustus", "september", "oktober", "november", "desember"])}
MONTHS.update({m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])})
MONTHS.update({m[:3]: v for m, v in list(MONTHS.items())})

DATE_RES = [
    re.compile(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b"),          # 28 Desember 2026
    re.compile(r"\b([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})\b"),        # December 28, 2026
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),                    # 2026-12-28
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),                # 28/12/2026 (ID order)
]
DEADLINE_WORDS = ("deadline", "tenggat", "due", "submit", "kirim", "terakhir",
                  "paling lambat", "jatuh tempo", "closes", "berakhir", "selesai")
MONEY_RE = re.compile(
    r"(?:USD|US\$|\$|Rp\.?|IDR)\s?[\d.,]+(?:\s?(?:juta|ribu|million|k))?", re.I)
ACTION_RE = re.compile(
    r"^\s*(?:[-*•]|\d+[.)])\s+(.{8,120})$", re.M)


def parse_dates(text):
    found = []
    for rx in DATE_RES:
        for m in rx.finditer(text):
            g = m.groups()
            try:
                if rx is DATE_RES[0]:
                    d = date(int(g[2]), MONTHS[g[1].lower()], int(g[0]))
                elif rx is DATE_RES[1]:
                    d = date(int(g[2]), MONTHS[g[0].lower()], int(g[1]))
                elif rx is DATE_RES[2]:
                    d = date(int(g[0]), int(g[1]), int(g[2]))
                else:
                    d = date(int(g[2]), int(g[1]), int(g[0]))
            except (KeyError, ValueError):
                continue
            ctx = text[max(0, m.start() - 90):m.end() + 40].replace("\n", " ")
            is_deadline = any(w in ctx.lower() for w in DEADLINE_WORDS)
            found.append({"date": d.isoformat(), "context": ctx.strip(),
                          "deadline": is_deadline})
    # dedupe, deadlines first
    seen, out = set(), []
    for f in sorted(found, key=lambda x: (not x["deadline"], x["date"])):
        if f["date"] not in seen:
            seen.add(f["date"]); out.append(f)
    return out


def extract(title, text):
    dates = parse_dates(text)
    deadline = next((d for d in dates if d["deadline"]), dates[0] if dates else None)
    return {
        "title": title,
        "deadline": deadline["date"] if deadline else None,
        "deadline_context": deadline["context"] if deadline else None,
        "amounts": sorted(set(MONEY_RE.findall(text)))[:6],
        "actions": [a.strip() for a in ACTION_RE.findall(text)][:8],
        "ingested_at": datetime.now().isoformat(timespec="seconds"),
    }


def load_memory():
    if MEMORY.exists():
        return json.loads(MEMORY.read_text())
    return {"items": [], "briefs_sent": 0}


def save_memory(mem):
    MEMORY.write_text(json.dumps(mem, indent=2, ensure_ascii=False))


def ingest(title, text):
    mem = load_memory()
    item = extract(title, text)
    mem["items"] = [i for i in mem["items"] if i["title"] != title] + [item]
    save_memory(mem)
    return item


def urgency(item, today=None):
    today = today or date.today()
    if not item.get("deadline"):
        return ("unknown", None)
    days = (date.fromisoformat(item["deadline"]) - today).days
    label = ("overdue" if days < 0 else "today" if days == 0 else
             "critical" if days <= 2 else "soon" if days <= 7 else "calm")
    return (label, days)


def brief(today=None):
    today = today or date.today()
    mem = load_memory()
    rows = []
    for item in mem["items"]:
        label, days = urgency(item, today)
        rows.append({**item, "urgency": label, "days_left": days})
    order = {"overdue": 0, "today": 1, "critical": 2, "soon": 3, "calm": 4, "unknown": 5}
    rows.sort(key=lambda r: (order[r["urgency"]], r["deadline"] or "9999"))
    lines = [f"# Tenggat — morning brief {today.isoformat()}", ""]
    icons = {"overdue": "🔴", "today": "🟠", "critical": "🟠",
             "soon": "🟡", "calm": "🟢", "unknown": "⚪"}
    for r in rows:
        when = ("no date found" if r["days_left"] is None else
                f"{r['days_left']}d left ({r['deadline']})")
        lines.append(f"{icons[r['urgency']]} **{r['title']}** — {when}")
        if r["amounts"]:
            lines.append(f"   money: {', '.join(r['amounts'])}")
        for a in r["actions"][:3]:
            lines.append(f"   - {a}")
    if not rows:
        lines.append("Nothing tracked yet. Drop a brief in Box and I will read it.")
    return {"date": today.isoformat(), "items": rows, "markdown": "\n".join(lines)}


# --- Sprites connector gateway (Box) ---------------------------------------
GATEWAYS = ["http://sprite.internal/v1/gateway",
            "https://api.sprites.dev/v1/gateway"]


def _get(url, timeout=8):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def discover_connector(provider="box"):
    """Find this Sprite's connector gateway route. No credential involved:
    the gateway identifies the calling Sprite and attaches the token."""
    for base in GATEWAYS:
        try:
            listing = _get(f"{base}/list")
        except Exception:
            continue
        conns = listing.get("connections") or listing.get("connectors") or []
        for c in conns:
            if str(c.get("provider", "")).lower() == provider:
                cid = c.get("id") or c.get("connection_id")
                if cid:
                    return f"{base}/{provider}/{cid}"
    env = os.environ.get("BOX_GATEWAY_URL")
    return env.rstrip("/") if env else None


def box_list_text_files(gateway):
    data = _get(f"{gateway}/2.0/folders/0/items?limit=100")
    return [e for e in data.get("entries", [])
            if e.get("type") == "file" and
            e.get("name", "").lower().endswith((".txt", ".md")) and
            not e.get("name", "").lower().startswith("tenggat-brief-")]


def box_download(gateway, file_id):
    req = urllib.request.Request(f"{gateway}/2.0/files/{file_id}/content")
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def box_upload(gateway, name, content):
    boundary = "tenggat-boundary-7d1a"
    attrs = json.dumps({"name": name, "parent": {"id": "0"}})
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"attributes\"\r\n\r\n"
            f"{attrs}\r\n--{boundary}\r\n"
            f"Content-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
            f"Content-Type: text/markdown\r\n\r\n{content}\r\n--{boundary}--\r\n").encode()
    # Sprites gateway upload route (Box's upload host is not api.box.com).
    def post(url):
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    try:
        return post(f"{gateway}/upload/files/content")
    except urllib.error.HTTPError as e:
        if e.code != 409:  # same-name brief already in Box: upload a new version
            raise
        data = _get(f"{gateway}/2.0/folders/0/items?limit=100")
        existing = next((x for x in data.get("entries", [])
                         if x.get("name") == name), None)
        if not existing:
            raise
        return post(f"{gateway}/upload/files/{existing['id']}/content")


def sync_box():
    gateway = discover_connector("box")
    if not gateway:
        return {"connected": False,
                "reason": "No Box connector visible to this Sprite yet "
                          "(expected outside a Sprite, or before access is granted)."}
    ingested = []
    for f in box_list_text_files(gateway):
        ingest(f["name"], box_download(gateway, f["id"]))
        ingested.append(f["name"])
    b = brief()
    uploaded = box_upload(gateway, f"tenggat-brief-{b['date']}.md", b["markdown"])
    mem = load_memory(); mem["briefs_sent"] += 1; save_memory(mem)
    return {"connected": True, "ingested": ingested,
            "brief_uploaded": bool(uploaded), "brief": b}


def demo():
    for p in sorted((ROOT / "samples").glob("*.md")):
        ingest(p.stem.replace("-", " ").title(), p.read_text())
    print(brief()["markdown"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "brief"
    if cmd == "demo":
        demo()
    elif cmd == "sync":
        print(json.dumps(sync_box(), indent=2, ensure_ascii=False))
    elif cmd == "ingest" and len(sys.argv) > 2:
        p = Path(sys.argv[2])
        print(json.dumps(ingest(p.stem, p.read_text()), indent=2, ensure_ascii=False))
    else:
        print(brief()["markdown"])
