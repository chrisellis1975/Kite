import os, importlib
from fastapi.testclient import TestClient

def make_client(tmp_path):
    os.environ["KITE_DATA_DIR"] = str(tmp_path)
    os.environ["KITE_ADMIN_TOKEN"] = "secret-token"
    import app.main as m
    importlib.reload(m)
    return TestClient(m.app), m

GOOD = {"name": "Sarah", "email": "Sarah@Example.com", "kid_age": "13",
        "worry": "AI chatbots", "language": "Both", "devices": ["iPad", "iPhone"], "website": ""}

def test_page_serves(tmp_path):
    c, _ = make_client(tmp_path)
    r = c.get("/")
    assert r.status_code == 200 and "waitlist-form" in r.text
    assert c.get("/static/site.js").status_code == 200
    assert c.get("/healthz").json()["ok"] is True

def test_signup_saved_and_deduped(tmp_path):
    c, m = make_client(tmp_path)
    assert c.post("/api/waitlist", json=GOOD).json()["ok"] is True
    assert c.post("/api/waitlist", json={**GOOD, "kid_age": "14"}).status_code == 200
    csv = c.get("/admin/signups.csv?token=secret-token").text
    lines = csv.strip().splitlines()
    assert len(lines) == 2 and "sarah@example.com" in lines[1] and ",14," in lines[1]

def test_validation(tmp_path):
    c, _ = make_client(tmp_path)
    for bad in [{"email": "nope"}, {"name": ""}, {"kid_age": "99"}, {"worry": "x"}, {"devices": ["Nokia"]}, {"language": "French"}]:
        r = c.post("/api/waitlist", json={**GOOD, **bad})
        assert r.status_code == 400 and isinstance(r.json()["detail"], str)

def test_honeypot_not_saved(tmp_path):
    c, _ = make_client(tmp_path)
    assert c.post("/api/waitlist", json={**GOOD, "website": "spam.com"}).status_code == 200
    assert len(c.get("/admin/signups.csv?token=secret-token").text.strip().splitlines()) == 1

def test_admin_protected(tmp_path):
    c, _ = make_client(tmp_path)
    r = c.get("/admin")
    assert r.status_code == 200 and "Sign in" in r.text and "Total" not in r.text
    assert "Sign in" in c.get("/admin?token=wrong").text
    assert c.get("/admin/signups.csv").status_code == 404
    assert "Sign in" not in c.get("/admin?token=secret-token").text
    assert c.post("/admin/login", content="token=wrong", headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 401
    r = c.post("/admin/login", content="token=secret-token", headers={"content-type": "application/x-www-form-urlencoded"}, follow_redirects=False)
    assert r.status_code == 303 and "kite_admin=" in r.headers["set-cookie"]

def test_rate_limit(tmp_path):
    c, _ = make_client(tmp_path)
    codes = [c.post("/api/waitlist", json={**GOOD, "email": f"p{i}@x.com"}).status_code for i in range(12)]
    assert codes[:10] == [200] * 10 and codes[10] == 429

def test_legal_pages(tmp_path):
    os.environ.pop("KITE_CONTACT_EMAIL", None)
    c, _ = make_client(tmp_path)
    for path in ("/privacy", "/terms"):
        r = c.get(path)
        assert r.status_code == 200 and "{{" not in r.text and "mailto:hello@askkite.app" in r.text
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
    assert "<td>iPhone<div class=bar>" in page and "<td>iPad<div class=bar><span style='width:50%'></span></div></td><td>1</td>" in page

def test_spanish_pages(tmp_path):
    c, _ = make_client(tmp_path)
    r = c.get("/es")
    assert r.status_code == 200 and '<html lang="es">' in r.text and "Únete a las familias fundadoras" in r.text
    assert 'href="/es/privacy"' in r.text and 'data-k="ñ"' in r.text
    for path in ("/es/privacy", "/es/terms"):
        r = c.get(path)
        assert r.status_code == 200 and "{{" not in r.text and "mailto:hello@askkite.app" in r.text
    assert 'href="/es"' in c.get("/").text

def test_spanish_errors_and_language_saved(tmp_path):
    c, _ = make_client(tmp_path)
    r = c.post("/api/waitlist", json={**GOOD, "name": "", "lang": "es"})
    assert r.status_code == 400 and r.json()["detail"] == "Escribe tu nombre."
    assert c.post("/api/waitlist", json={**GOOD, "lang": "es", "language": "Spanish"}).status_code == 200
    csv = c.get("/admin/signups.csv?token=secret-token").text
    assert csv.splitlines()[0].endswith("language,source,referred_by,came_from") and ",Spanish," in csv
    assert "<td>Spanish<div class=bar>" in c.get("/admin?token=secret-token").text

def test_spanish_page_is_up_to_date():
    import subprocess, sys, pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'tools'); import build_es; print(build_es.build() == open('app/static/index_es.html', encoding='utf-8').read())"], cwd=root, capture_output=True, text=True)
    assert out.stdout.strip() == "True", out.stderr or "index_es.html is stale: run python tools/build_es.py"


def test_signup_alert(tmp_path, monkeypatch):
    c, m = make_client(tmp_path)
    sent = []
    monkeypatch.setattr(m, "SMTP_USER", "me@icloud.com")
    monkeypatch.setattr(m, "SMTP_PASS", "app-pass")
    monkeypatch.setattr(m, "send_alert", lambda msg: sent.append(msg))
    monkeypatch.setattr(m.threading, "Thread", lambda target, args, daemon: type("T", (), {"start": lambda self: target(*args)})())
    assert c.post("/api/waitlist", json={**GOOD, "name": "Sam\nBcc: x@y.com"}).status_code == 200
    assert c.post("/api/waitlist", json=GOOD).status_code == 200
    assert len(sent) == 2
    assert sent[0]["Subject"].startswith("New Kite sign-up: Sam Bcc") and "#1" in sent[0]["Subject"]
    assert sent[0]["Reply-To"] == GOOD["email"].lower() and sent[0]["Bcc"] is None
    assert sent[1]["Subject"].startswith("Kite sign-up updated")
    assert "Biggest worry" in sent[0].get_content()


def test_multiple_children(tmp_path):
    c, m = make_client(tmp_path)
    assert c.post("/api/waitlist", json={**GOOD, "kid_ages": ["13", "Under 10"]}).status_code == 200
    assert c.post("/api/waitlist", json={**GOOD, "email": "b@x.com", "kid_ages": []}).status_code == 200  # ages are optional now
    assert c.post("/api/waitlist", json={**GOOD, "email": "c@x.com", "kid_ages": ["13", "99"]}).status_code == 400
    assert c.post("/api/waitlist", json={**GOOD, "email": "d@x.com", "kid_ages": ["12"] * 7}).status_code == 400
    csv_text = c.get("/admin/signups.csv?token=secret-token").text
    assert "13, Under 10" in csv_text
    page = c.get("/admin?token=secret-token").text
    assert "<b>2</b><span>children</span>" in page


def test_admin_test_email(tmp_path, monkeypatch):
    c, m = make_client(tmp_path)
    assert c.get("/admin/test-email").status_code == 404
    r = c.get("/admin/test-email?token=secret-token")
    assert r.status_code == 200 and "Not sent" in r.text
    monkeypatch.setattr(m, "SMTP_USER", "me@icloud.com"); monkeypatch.setattr(m, "SMTP_PASS", "pw-123")
    def boom(msg): raise RuntimeError("auth failed for pw-123")
    monkeypatch.setattr(m, "deliver", boom)
    r = c.get("/admin/test-email?token=secret-token")
    assert "Failed: RuntimeError" in r.text and "pw-123" not in r.text


def test_admin_token_with_plus(tmp_path):
    os.environ["KITE_ADMIN_TOKEN"] = "ab+cd/ef=="
    import app.main as m
    importlib.reload(m)
    c = TestClient(m.app)
    assert c.get("/admin?token=ab+cd/ef==").status_code == 200
    assert c.get("/admin?token=%20ab%2Bcd/ef==%20").status_code == 200
    assert "Sign in" in c.get("/admin?token=wrong").text
    os.environ["KITE_ADMIN_TOKEN"] = "secret-token"


def test_alert_log_on_admin(tmp_path, monkeypatch):
    c, m = make_client(tmp_path)
    monkeypatch.setattr(m, "SMTP_PASS", "pw-9")
    def boom(msg): raise RuntimeError("refused pw-9")
    monkeypatch.setattr(m, "deliver", boom)
    msg = m.EmailMessage(); msg["Subject"] = "New Kite sign-up: Ana (#3)"
    m.send_alert(msg)
    monkeypatch.setattr(m, "deliver", lambda msg: None)
    m.send_alert(msg)
    page = c.get("/admin?token=secret-token").text
    assert "Recent alert emails" in page and "refused ***" in page and "pw-9" not in page and "Sent to" in page


def test_admin_lists_people_safely(tmp_path):
    c, m = make_client(tmp_path)
    c.post("/api/waitlist", json={**GOOD, "name": "<script>x</script>"})
    page = c.get("/admin?token=secret-token").text
    assert "Everyone who’s joined" in page and "sarah@example.com" in page
    assert "<script>x" not in page and "&lt;script&gt;" in page


def test_referrals(tmp_path):
    c, m = make_client(tmp_path)
    ref = c.post("/api/waitlist", json=GOOD).json()["ref"]
    assert len(ref) == 8 and GOOD["email"].split("@")[0] not in ref
    # friend joins through Sarah's link
    c.post("/api/waitlist", json={**GOOD, "name": "Jo", "email": "jo@x.com", "ref": ref})
    # junk and self-referrals are ignored
    c.post("/api/waitlist", json={**GOOD, "name": "Al", "email": "al@x.com", "ref": "<bad>"})
    c.post("/api/waitlist", json={**GOOD, "ref": ref})
    page = c.get("/admin?token=secret-token").text
    assert "Referred by Sarah" in page and "Brought 1 family" in page
    assert "<b>1</b><span>referred by a friend</span>" in page
    csv_text = c.get("/admin/signups.csv?token=secret-token").text
    assert csv_text.strip().splitlines()[2].endswith(",Sarah,Direct or typed in")


def test_visit_tracking_and_admin_funnel(tmp_path):
    client, _ = make_client(tmp_path)
    admin_headers = {"x-admin-token": "secret-token"}
    ig = {"user-agent": "Mozilla/5.0 (iPhone) Instagram 300.0"}
    for ev in ("view", "view", "form_seen", "form_start"):
        r = client.post("/api/visit", json={"e": ev, "ref": "", "q": ""}, headers=ig)
        assert r.status_code == 204
    client.post("/api/visit", json={"e": "bogus"})
    client.post("/api/visit", json={"e": "view"}, headers={"user-agent": "Googlebot"})
    r = client.post("/api/waitlist", json={**GOOD, "land_ref": "", "land_q": "?utm_source=ig_boost"})
    assert r.status_code == 200
    page = client.get("/admin?token=secret-token").text
    assert "Website, last 7 days" in page
    assert "Instagram" in page and "Campaign: ig_boost" in page
    csv_text = client.get("/admin/signups.csv?token=secret-token").text
    assert "came_from" in csv_text.splitlines()[0] and "Campaign: ig_boost" in csv_text


def test_channel_labels(tmp_path):
    _, m = make_client(tmp_path)
    channel_of = m.channel_of
    assert channel_of("", "?r=abcdefgh", "") == "Friend's share link"
    assert channel_of("https://l.instagram.com/", "", "Safari") == "Instagram"
    assert channel_of("", "", "FBAN/FBIOS") == "Facebook"
    assert channel_of("https://www.google.com/", "", "") == "Google search"
    assert channel_of("https://askkite.app/es", "", "") == "Direct or typed in"


def test_encoded_anchor_redirects_to_waitlist(tmp_path):
    client, _ = make_client(tmp_path)
    r = client.get("/%23waitlist", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/?utm_source=ig_ad&go=waitlist#waitlist"
    r = client.get("/%23waitlist?utm_source=ig_boost", follow_redirects=False)
    assert r.headers["location"] == "/?utm_source=ig_boost&go=waitlist#waitlist"
    r = client.get("/no-such-page", headers={"accept": "text/html"})
    assert r.status_code == 404 and "join the founding families" in r.text


def test_join_short_link(tmp_path):
    client, _ = make_client(tmp_path)
    r = client.get("/join", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/?utm_source=join&go=waitlist#waitlist"
    r = client.get("/join?utm_source=ig_boost", follow_redirects=False)
    assert r.headers["location"] == "/?utm_source=ig_boost&go=waitlist#waitlist"


def test_short_form_then_optional_answers(tmp_path):
    c, _ = make_client(tmp_path)
    r = c.post("/api/waitlist", json={"name": "Ana", "email": "ana@example.com", "kid_ages": ["12"]})
    assert r.status_code == 200
    token = r.json()["more"]
    assert c.post("/api/waitlist/more", json={"token": "0" * 24, "worry": "AI chatbots"}).status_code == 200
    r = c.post("/api/waitlist/more", json={"token": token, "worry": "AI chatbots", "language": "Spanish", "devices": ["iPhone", "iPad"]})
    assert r.status_code == 200
    row = c.get("/admin/signups.csv?token=secret-token").text.splitlines()[1]
    assert "AI chatbots" in row and "iPhone, iPad" in row and "Spanish" in row
    # signing up again without the optional answers keeps them
    c.post("/api/waitlist", json={"name": "Ana", "email": "ana@example.com", "kid_ages": ["12", "14"]})
    row = c.get("/admin/signups.csv?token=secret-token").text.splitlines()[1]
    assert "AI chatbots" in row and "12, 14" in row


def test_name_and_email_only_then_ages_later(tmp_path):
    c, m = make_client(tmp_path)
    r = c.post("/api/waitlist", json={"name": "Jo", "email": "jo@x.com"})
    assert r.status_code == 200
    page = c.get("/admin?token=secret-token").text
    assert "Ages: " not in page.split("jo@x.com")[1][:300]
    assert c.post("/api/waitlist/more", json={"token": r.json()["more"], "kid_ages": ["11", "14", "99"]}).status_code == 200
    csv_text = c.get("/admin/signups.csv?token=secret-token").text
    assert "11, 14" in csv_text and "99" not in csv_text
    # joining again without ages keeps the ages already given
    assert c.post("/api/waitlist", json={"name": "Jo", "email": "jo@x.com"}).status_code == 200
    assert "11, 14" in c.get("/admin/signups.csv?token=secret-token").text
