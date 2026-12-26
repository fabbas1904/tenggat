import os, sys, tempfile
from datetime import date
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["TENGGAT_DATA"] = tempfile.mkdtemp()
import agent

def test_indonesian_deadline_and_money():
    item = agent.extract("Bounty", "Pool USD 1.000. Deadline paling lambat "
                                   "28 Desember 2026.\n- Tulis artikel")
    assert item["deadline"] == "2026-12-28"
    assert any("1.000" in a for a in item["amounts"])
    assert item["actions"]

def test_english_deadline():
    item = agent.extract("Hack", "Submission deadline: January 7, 2027.")
    assert item["deadline"] == "2027-01-07"

def test_urgency_and_brief_order():
    agent.ingest("Soon", "Deadline 28 Desember 2026")
    agent.ingest("Later", "Deadline 7 Januari 2027")
    b = agent.brief(today=date(2026, 12, 26))
    assert b["items"][0]["title"] == "Soon"
    assert b["items"][0]["days_left"] == 2
    assert "morning brief" in b["markdown"]

def test_no_connector_outside_sprite_is_honest():
    agent.GATEWAYS = ["http://127.0.0.1:9/v1/gateway"]
    os.environ.pop("BOX_GATEWAY_URL", None)
    assert agent.discover_connector("box") is None
    assert agent.sync_box()["connected"] is False
