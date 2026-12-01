import os, importlib
from fastapi.testclient import TestClient

def make_client(tmp_path):
    os.environ["KITE_DATA_DIR"] = str(tmp_path)
    os.environ["KITE_ADMIN_TOKEN"] = "secret-token"
    import app.main as m
    importlib.reload(m)
    return TestClient(m.app), m

GOOD = {"name": "Sarah", "email": "Sarah@Example.com", "kid_age": "13",
        "worry": "AI chatbots", "devices": ["iPad", "iPhone"], "website": ""}

def test_page_serves(tmp_path):
    c, _ = make_client(tmp_path)
    r = c.get("/")
    assert r.status_code == 200 and "waitlist-form" in r.text
    assert c.get("/static/site.js").status_code == 200
    assert c.get("/healthz").json() == {"ok": True}

def test_signup_saved_and_deduped(tmp_path):
    c, m = make_client(tmp_path)
    assert c.post("/api/waitlist", json=GOOD).json() == {"ok": True}
    assert c.post("/api/waitlist", json={**GOOD, "kid_age": "14"}).status_code == 200
    csv = c.get("/admin/signups.csv?token=secret-token").text
    lines = csv.strip().splitlines()
    assert len(lines) == 2 and "sarah@example.com" in lines[1] and ",14," in lines[1]

def test_validation(tmp_path):
    c, _ = make_client(tmp_path)
    for bad in [{"email": "nope"}, {"name": ""}, {"kid_age": "99"}, {"worry": "x"}, {"devices": ["Nokia"]}, {"devices": []}, {"devices": "iPhone"}]:
        r = c.post("/api/waitlist", json={**GOOD, **bad})
        assert r.status_code == 400 and isinstance(r.json()["detail"], str)

def test_honeypot_not_saved(tmp_path):
    c, _ = make_client(tmp_path)
    assert c.post("/api/waitlist", json={**GOOD, "website": "spam.com"}).status_code == 200
    assert len(c.get("/admin/signups.csv?token=secret-token").text.strip().splitlines()) == 1

def test_admin_protected(tmp_path):
    c, _ = make_client(tmp_path)
    assert c.get("/admin").status_code == 404
    assert c.get("/admin?token=wrong").status_code == 404
    assert c.get("/admin?token=secret-token").status_code == 200

def test_rate_limit(tmp_path):
    c, _ = make_client(tmp_path)
    codes = [c.post("/api/waitlist", json={**GOOD, "email": f"p{i}@x.com"}).status_code for i in range(12)]
    assert codes[:10] == [200] * 10 and codes[10] == 429

def test_legal_pages(tmp_path):
    os.environ.pop("KITE_CONTACT_EMAIL", None)
    c, _ = make_client(tmp_path)
    for path in ("/privacy", "/terms"):
        r = c.get(path)
        assert r.status_code == 200 and "{{" not in r.text and "reply to any email from kite" in r.text.lower()
    os.environ["KITE_CONTACT_EMAIL"] = "hello@example.com"
    c, _ = make_client(tmp_path)
    r = c.get("/privacy")
    assert "mailto:hello@example.com" in r.text and "{{" not in r.text
    os.environ.pop("KITE_CONTACT_EMAIL", None)

def test_devices_stored_and_counted(tmp_path):
    c, _ = make_client(tmp_path)
    c.post("/api/waitlist", json=GOOD)
    c.post("/api/waitlist", json={**GOOD, "email": "b@x.com", "devices": ["Android"]})
    c.post("/api/waitlist", json={k: v for k, v in {**GOOD, "email": "old@x.com", "phone": "iPhone"}.items() if k != "devices"})
    csv = c.get("/admin/signups.csv?token=secret-token").text
    assert '"iPhone, iPad"' in csv and ",Android," in csv
    page = c.get("/admin?token=secret-token").text
    assert "<td>iPhone</td><td>2</td>" in page and "<td>iPad</td><td>1</td>" in page
