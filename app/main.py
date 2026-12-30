"""Kite landing page and waitlist API.

Serves the static landing page and stores waitlist sign-ups in SQLite on
Render's persistent disk. Admin export is protected by KITE_ADMIN_TOKEN.
"""
import csv
import io
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
import smtplib
import sqlite3
import threading
import time
from collections import defaultdict, deque
from contextlib import closing
from email.message import EmailMessage
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).parent
STATIC = BASE / "static"
DATA_DIR = Path(os.environ.get("KITE_DATA_DIR", BASE.parent / "data"))
DB_PATH = DATA_DIR / "kite.db"
ADMIN_TOKEN = os.environ.get("KITE_ADMIN_TOKEN", "")
CONTACT_EMAIL = os.environ.get("KITE_CONTACT_EMAIL", "").strip() or "hello@askkite.app"

# New sign-up alerts. Off until KITE_SMTP_USER and KITE_SMTP_PASS are set (iCloud: your Apple ID
# email and an app-specific password). Render paid instances allow outbound port 587.
SMTP_HOST = os.environ.get("KITE_SMTP_HOST", "smtp.mail.me.com")
SMTP_PORT = int(os.environ.get("KITE_SMTP_PORT", "587"))
SMTP_USER = os.environ.get("KITE_SMTP_USER", "").strip()
SMTP_PASS = os.environ.get("KITE_SMTP_PASS", "").strip()
NOTIFY_TO = os.environ.get("KITE_NOTIFY_TO", "").strip() or CONTACT_EMAIL
# Send from the account we log in with (iCloud refuses other From addresses); alerts still go to NOTIFY_TO.
NOTIFY_FROM = os.environ.get("KITE_NOTIFY_FROM", "").strip() or SMTP_USER or CONTACT_EMAIL
ADMIN_TZ = os.environ.get("KITE_ADMIN_TZ", "America/New_York")
SITE_URL = os.environ.get("KITE_SITE_URL", "https://askkite.app").rstrip("/")

MAX_CHILDREN = 6
AGES = {"Under 10", "10", "11", "12", "13", "14", "15", "Over 15"}
WORRIES = {
    "Strangers contacting them",
    "AI chatbots",
    "Bullying or mean messages",
    "Oversharing personal info",
    "Something else",
}
DEVICES = ["iPhone", "iPad", "Android", "None yet"]  # stored comma-separated in the "phone" column
LANGUAGES = ["English", "Spanish", "Both"]

# Validation messages shown on the sign-up form, by page language.
MSG = {
    "en": {
        "generic": "Something went wrong. Please try again.",
        "name": "Please add your first name.",
        "email": "Please check your email address.",
        "age": "Please choose each child’s age.",
        "worry": "Please choose your biggest worry.",
        "language": "Please choose your preferred language.",
        "devices": "Please choose at least one device.",
        "rate": "Too many tries. Please wait a bit and try again.",
    },
    "es": {
        "generic": "Algo salió mal. Inténtalo de nuevo.",
        "name": "Escribe tu nombre.",
        "email": "Revisa tu correo electrónico.",
        "age": "Elige la edad de cada hijo.",
        "worry": "Elige tu mayor preocupación.",
        "language": "Elige tu idioma preferido.",
        "devices": "Elige al menos un dispositivo.",
        "rate": "Demasiados intentos. Espera un poco y vuelve a intentarlo.",
    },
}
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

RATE_LIMIT = 10          # sign-ups per IP
RATE_WINDOW = 60 * 60    # per hour
_hits: dict[str, deque] = defaultdict(deque)


def db() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(db()) as conn, conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS signups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                kid_age TEXT NOT NULL,
                worry TEXT NOT NULL,
                phone TEXT NOT NULL,
                source TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(signups)")}
        if "language" not in cols:
            conn.execute("ALTER TABLE signups ADD COLUMN language TEXT")
        if "referred_by" not in cols:
            conn.execute("ALTER TABLE signups ADD COLUMN referred_by TEXT")
        if "channel" not in cols:
            conn.execute("ALTER TABLE signups ADD COLUMN channel TEXT")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS visits (
                day TEXT NOT NULL,
                visitor TEXT NOT NULL,
                event TEXT NOT NULL,
                channel TEXT NOT NULL,
                at TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (day, visitor, event)
            )"""
        )


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
init_db()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.middleware("http")
async def rescue_encoded_anchor(request: Request, call_next):
    """Social apps sometimes turn 'askkite.app/#waitlist' into 'askkite.app/%23waitlist'.
    Send those visitors to the real section instead of a 'Not Found' page."""
    path = request.scope.get("path", "")  # already decoded: "/%23waitlist" arrives as "/#waitlist"
    if path.startswith("/#") or path.startswith("/es#") or path.lower().startswith(("/%23", "/es%23")):
        section = re.sub(r"[^a-z0-9_-]", "", path.split("#", 1)[-1].lower().replace("%23", "")) or "waitlist"
        base = "/es" if path.startswith("/es") else "/"
        query = request.scope.get("query_string", b"").decode("latin-1", "replace") or "utm_source=ig_ad"
        # Some in-app browsers drop the #section on a redirect, so the page also scrolls on ?go=
        return Response(status_code=302, headers={"Location": f"{base}?{query}&go={section}#{section}"})
    response = await call_next(request)
    if response.status_code == 404 and request.method == "GET" and "text/html" in request.headers.get("accept", ""):
        return HTMLResponse(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Kite</title><body style="font-family:system-ui,sans-serif;text-align:center;padding:80px 24px;color:#14213D">'
            '<h1 style="font-size:28px">This page doesn’t exist</h1>'
            '<p style="font-size:18px"><a href="/#waitlist" style="color:#1F6FE5">Go to Kite and join the founding families</a></p></body>',
            status_code=404,
        )
    return response


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/join", include_in_schema=False)
def join(request: Request):
    """Short link for bios and ads: lands at the top of the page, so cold visitors see what Kite is
    before the form. Keeps any utm_source given, else labels it 'join'."""
    from urllib.parse import urlencode
    params = dict(request.query_params)
    params.setdefault("utm_source", "join")
    params.pop("go", None)
    return Response(status_code=302, headers={"Location": f"/?{urlencode(params)}"})


@app.get("/es", include_in_schema=False)
def index_es():
    return FileResponse(STATIC / "index_es.html")


def legal_page(name: str) -> HTMLResponse:
    html = (STATIC / f"{name}.html").read_text(encoding="utf-8")
    link = '<a href="mailto:{{CONTACT_EMAIL}}">{{CONTACT_EMAIL}}</a>'
    if CONTACT_EMAIL:
        html = html.replace("{{CONTACT_EMAIL}}", CONTACT_EMAIL)
    else:
        for before, after in [
            ("email " + link, "reply to any email from Kite"),
            ("Email " + link, "Reply to any email from Kite"),
            ("escríbenos a " + link, "responde a cualquier correo de Kite"),
            ("Escríbenos a " + link, "Responde a cualquier correo de Kite"),
        ]:
            html = html.replace(before, after)
    return HTMLResponse(html)


@app.get("/privacy", include_in_schema=False)
def privacy():
    return legal_page("privacy")


@app.get("/terms", include_in_schema=False)
def terms():
    return legal_page("terms")


@app.get("/es/privacy", include_in_schema=False)
def privacy_es():
    return legal_page("privacy_es")


@app.get("/es/terms", include_in_schema=False)
def terms_es():
    return legal_page("terms_es")


@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"ok": True, "version": os.environ.get("RENDER_GIT_COMMIT", "")[:7]}


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def rate_limited(ip: str) -> bool:
    now = time.time()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


def bad(msg: str):
    raise HTTPException(status_code=400, detail=msg)


VISIT_EVENTS = {"view", "form_seen", "form_start"}
_visit_hits: dict[str, deque] = defaultdict(deque)


def channel_of(referrer: str, query: str, ua: str) -> str:
    """Turn where a visit came from into a short label. Nothing else about the visit is kept."""
    from urllib.parse import parse_qs, urlparse
    q = parse_qs((query or "").lstrip("?"))
    if (q.get("r") or [""])[0]:
        return "Friend's share link"
    utm = re.sub(r"[^a-z0-9_-]", "", ((q.get("utm_source") or [""])[0]).lower())[:30]
    if utm:
        return f"Campaign: {utm}"
    host = (urlparse(referrer or "").hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    if "Instagram" in ua or host.endswith("instagram.com"):
        return "Instagram"
    if "FBAN" in ua or "FBAV" in ua or host.endswith("facebook.com") or host == "fb.me":
        return "Facebook"
    if host.startswith("google.") or ".google." in host:
        return "Google search"
    if host and not host.endswith("askkite.app"):
        return re.sub(r"[^a-z0-9.-]", "", host)[:60]
    return "Direct or typed in"


def visitor_id(request: Request, day: str) -> str:
    """A code that changes every day, so one visit isn't counted twice. The IP address itself isn't stored."""
    import hashlib, hmac
    raw = f"{day}|{client_ip(request)}|{request.headers.get('user-agent', '')}".encode()
    return hmac.new(REF_SECRET, raw, hashlib.sha256).hexdigest()[:16]


@app.post("/api/visit", include_in_schema=False)
async def record_visit(request: Request):
    try:
        body = await request.json()
    except Exception:
        return Response(status_code=204)
    if not isinstance(body, dict) or body.get("e") not in VISIT_EVENTS:
        return Response(status_code=204)
    ip = client_ip(request)
    now = time.time()
    q = _visit_hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= 120:
        return Response(status_code=204)
    q.append(now)
    ua = request.headers.get("user-agent", "")
    if re.search(r"bot|crawl|spider|preview|headless", ua, re.I):
        return Response(status_code=204)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    chan = channel_of(str(body.get("ref") or "")[:500], str(body.get("q") or "")[:500], ua)
    with closing(db()) as conn, conn:
        conn.execute("INSERT OR IGNORE INTO visits (day, visitor, event, channel) VALUES (?, ?, ?, ?)",
                     (day, visitor_id(request, day), body["e"], chan))
    return Response(status_code=204)


@app.post("/api/waitlist")
async def join_waitlist(request: Request):
    try:
        body = await request.json()
    except Exception:
        bad(MSG["en"]["generic"])
    if not isinstance(body, dict):
        bad(MSG["en"]["generic"])
    m = MSG["es"] if body.get("lang") == "es" else MSG["en"]

    # Honeypot: real people never fill this in. Pretend it worked.
    if str(body.get("website", "")).strip():
        return {"ok": True}

    name = str(body.get("name", "")).strip()[:60]
    email = str(body.get("email", "")).strip().lower()[:200]
    raw_ages = body.get("kid_ages")
    if raw_ages is None:                              # older single-child form
        raw_ages = [body.get("kid_age", "")]
    ages = [str(a) for a in raw_ages if str(a)] if isinstance(raw_ages, list) else []
    worry = str(body.get("worry", ""))
    language = str(body.get("language", ""))
    raw = body.get("devices")
    if raw is None and body.get("phone"):          # older form field
        raw = [body.get("phone")]
    picked = raw if isinstance(raw, list) else []
    devices = [d for d in DEVICES if d in {str(x) for x in picked}]

    if not name:
        bad(m["name"])
    if not EMAIL_RE.match(email):
        bad(m["email"])
    # Children's ages are optional now (asked after joining); check them only if given.
    if len(ages) > MAX_CHILDREN or any(a not in AGES for a in ages):
        bad(m["age"])
    kid_age = ", ".join(ages)
    # Worry, language and devices are optional (asked after joining); check them only if given.
    if worry and worry not in WORRIES:
        bad(m["worry"])
    if language and language not in LANGUAGES:
        bad(m["language"])
    if len(devices) != len({str(x) for x in picked}):
        bad(m["devices"])
    phone = ", ".join(devices)

    if rate_limited(client_ip(request)):
        raise HTTPException(status_code=429, detail=m["rate"])

    source = (request.headers.get("referer") or "")[:300]
    channel = channel_of(str(body.get("land_ref") or "")[:500], str(body.get("land_q") or "")[:500],
                         request.headers.get("user-agent", ""))
    ref = str(body.get("ref") or "").strip().lower()
    ref = ref if re.fullmatch(r"[a-z2-7]{8}", ref) and ref != ref_code(email) else None
    with closing(db()) as conn, conn:
        is_new = conn.execute("SELECT 1 FROM signups WHERE email = ?", (email,)).fetchone() is None
        conn.execute(
            """INSERT INTO signups (email, name, kid_age, worry, phone, language, source, referred_by, channel)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(email) DO UPDATE SET
                 name=excluded.name, kid_age=COALESCE(NULLIF(excluded.kid_age, ''), signups.kid_age),
                 worry=COALESCE(NULLIF(excluded.worry, ''), signups.worry),
                 phone=COALESCE(NULLIF(excluded.phone, ''), signups.phone),
                 language=COALESCE(NULLIF(excluded.language, ''), signups.language),
                 referred_by=COALESCE(signups.referred_by, excluded.referred_by),
                 updated_at=datetime('now')""",
            (email, name, kid_age, worry, phone, language, source, ref, channel),
        )
        total = conn.execute("SELECT COUNT(*) FROM signups").fetchone()[0]
        referrer = referrer_names(conn).get(ref) if ref else None
    notify_signup({"name": name, "email": email, "kid_age": kid_age, "worry": worry,
                   "devices": phone, "language": language, "referrer": referrer or "",
                   "lang": "Spanish" if body.get("lang") == "es" else "English"}, is_new, total)
    return {"ok": True, "ref": ref_code(email), "more": more_token(email)}


@app.post("/api/waitlist/more")
async def waitlist_more(request: Request):
    """Optional answers given on the thank-you screen. The token proves it's the same parent."""
    try:
        body = await request.json()
    except Exception:
        bad(MSG["en"]["generic"])
    if not isinstance(body, dict):
        bad(MSG["en"]["generic"])
    token = str(body.get("token") or "")
    if not re.fullmatch(r"[0-9a-f]{24}", token) or rate_limited(client_ip(request)):
        return {"ok": True}
    worry = str(body.get("worry", ""))
    language = str(body.get("language", ""))
    picked = body.get("devices") if isinstance(body.get("devices"), list) else []
    worry = worry if worry in WORRIES else ""
    language = language if language in LANGUAGES else ""
    phone = ", ".join(d for d in DEVICES if d in {str(x) for x in picked})
    raw_ages = body.get("kid_ages") if isinstance(body.get("kid_ages"), list) else []
    ages = [str(a) for a in raw_ages if str(a) in AGES][:MAX_CHILDREN]
    kid_age = ", ".join(ages)
    import hmac as _hmac
    with closing(db()) as conn, conn:
        for r in conn.execute("SELECT email FROM signups").fetchall():
            if _hmac.compare_digest(more_token(r["email"]), token):
                conn.execute(
                    """UPDATE signups SET kid_age = COALESCE(NULLIF(?, ''), kid_age),
                         worry = COALESCE(NULLIF(?, ''), worry),
                         phone = COALESCE(NULLIF(?, ''), phone),
                         language = COALESCE(NULLIF(?, ''), language), updated_at = datetime('now')
                       WHERE email = ?""", (kid_age, worry, phone, language, r["email"]))
                break
    return {"ok": True}


def more_token(email: str) -> str:
    import hashlib, hmac
    return hmac.new(REF_SECRET, b"more:" + email.lower().encode(), hashlib.sha256).hexdigest()[:24]


REF_SECRET = (os.environ.get("KITE_REF_SECRET") or os.environ.get("KITE_ADMIN_TOKEN") or "kite").encode()


def ref_code(email: str) -> str:
    """Short, stable, unguessable share code for a parent (no personal data in the link)."""
    import base64, hashlib, hmac
    digest = hmac.new(REF_SECRET, email.lower().encode(), hashlib.sha256).digest()
    return base64.b32encode(digest)[:8].decode().lower()


def referrer_names(conn) -> dict:
    return {ref_code(r["email"]): r["name"] for r in conn.execute("SELECT email, name FROM signups")}


def _one_line(v: str) -> str:
    return re.sub(r"[\r\n]+", " ", v)


def signup_alert(row: dict, is_new: bool, total: int) -> EmailMessage:
    msg = EmailMessage()
    who = _one_line(row["name"])
    msg["Subject"] = (f"New Kite sign-up: {who} (#{total})" if is_new
                      else f"Kite sign-up updated: {who}")
    msg["From"] = f"Kite <{NOTIFY_FROM}>"
    msg["To"] = NOTIFY_TO
    msg["Reply-To"] = _one_line(row["email"])
    msg.set_content(
        ("A new parent joined the founding families.\n\n" if is_new
         else "A parent updated their sign-up.\n\n")
        + f"Name: {who}\n"
        f"Email: {_one_line(row['email'])}\n"
        f"Children's ages: {row['kid_age'] or 'not answered yet'}\n"
        f"Biggest worry: {row['worry'] or 'not answered yet'}\n"
        f"Devices: {row['devices'] or 'not answered yet'}\n"
        f"Language: {row['language'] or 'not answered yet'}\n"
        f"Page: {row['lang']}\n"
        + (f"Referred by: {_one_line(row['referrer'])}\n" if row.get("referrer") else "")
        + "\n"
        f"Total sign-ups: {total}\n"
        f"See everyone: {SITE_URL}/admin\n\n"
        "Tip: hit Reply to write to this parent directly.\n"
    )
    return msg


def deliver(msg: EmailMessage) -> None:
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
        s.starttls()
        s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)


def log_alert(ok: bool, detail: str) -> None:
    try:
        with closing(db()) as conn, conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS alert_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now')), ok INTEGER NOT NULL, detail TEXT NOT NULL)""")
            conn.execute("INSERT INTO alert_log (ok, detail) VALUES (?, ?)", (1 if ok else 0, detail[:300]))
    except Exception as e:
        print(f"alert log failed: {e}", flush=True)


def send_alert(msg: EmailMessage) -> None:
    subject = str(msg["Subject"])
    try:
        deliver(msg)
        print(f"signup alert sent to {NOTIFY_TO}", flush=True)
        log_alert(True, f"Sent to {NOTIFY_TO}: {subject}")
    except Exception as e:  # never let email trouble break a sign-up
        err = str(e).replace(SMTP_PASS, "***") if SMTP_PASS else str(e)
        print(f"signup alert failed: {type(e).__name__}: {err}", flush=True)
        log_alert(False, f"Failed ({type(e).__name__}: {err}): {subject}")


def notify_signup(row: dict, is_new: bool, total: int) -> None:
    if not (SMTP_USER and SMTP_PASS):
        print("signup alert skipped: KITE_SMTP_USER / KITE_SMTP_PASS not set", flush=True)
        log_alert(False, "Not sent: KITE_SMTP_USER / KITE_SMTP_PASS not set")
        return
    threading.Thread(target=send_alert, args=(signup_alert(row, is_new, total),), daemon=True).start()


ADMIN_COOKIE = "kite_admin"


def token_ok(token: str) -> bool:
    # A "+" in a pasted link arrives as a space, and copies often pick up stray spaces.
    token = (token or "").strip().replace(" ", "+")
    return bool(ADMIN_TOKEN) and secrets.compare_digest(token.encode(), ADMIN_TOKEN.encode())


def is_admin(request: Request) -> bool:
    return any(token_ok(t) for t in (request.query_params.get("token", ""),
                                      request.headers.get("x-admin-token", ""),
                                      request.cookies.get(ADMIN_COOKIE, "")) if t)


def require_admin(request: Request) -> None:
    if not is_admin(request):
        raise HTTPException(status_code=404, detail="Not found")


LOGIN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Kite admin</title><style>body{{font-family:system-ui,sans-serif;background:#F4F8FF;color:#14213D;margin:0;padding:40px 20px}}
form{{max-width:420px;margin:0 auto;background:#fff;padding:28px;border-radius:20px;display:flex;flex-direction:column;gap:14px}}
input{{font-size:17px;padding:14px;border:1px solid #C9D6EA;border-radius:12px}}button{{font-size:17px;font-weight:700;padding:14px;border:0;border-radius:999px;background:#1F6FE5;color:#fff}}
p{{margin:0}}.err{{color:#C2410C;font-weight:700}}</style></head><body>
<form method="post" action="/admin/login"><h1 style="margin:0;font-size:24px">Kite admin</h1>
<p>Paste your admin token from Render (kite → Environment → KITE_ADMIN_TOKEN).</p>{error}
<input type="password" name="token" autocomplete="current-password" placeholder="Admin token" required autofocus>
<button type="submit">Sign in</button></form></body></html>"""


@app.post("/admin/login", include_in_schema=False)
async def admin_login(request: Request):
    from urllib.parse import parse_qs
    body = (await request.body()).decode("utf-8", "replace")[:2000]
    token = (parse_qs(body).get("token") or [""])[0]
    if not token_ok(token):
        return HTMLResponse(LOGIN_PAGE.format(error='<p class="err">That token didn’t match. Copy it again from Render.</p>'), status_code=401)
    resp = Response(status_code=303, headers={"Location": "/admin"})
    resp.set_cookie(ADMIN_COOKIE, token.strip().replace(" ", "+"), max_age=30 * 24 * 3600,
                    httponly=True, secure=True, samesite="strict")
    return resp


@app.get("/admin/signups.csv", include_in_schema=False)
def export_csv(request: Request):
    require_admin(request)
    with closing(db()) as conn:
        rows = conn.execute(
            "SELECT created_at, name, email, kid_age, worry, phone, language, source, referred_by, channel FROM signups ORDER BY id"
        ).fetchall()
        names_by_ref = referrer_names(conn)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["joined_utc", "name", "email", "children_ages", "worry", "devices", "language", "source", "referred_by", "came_from"])
    for r in rows:
        vals = [r[k] for k in r.keys()]
        vals[-2] = names_by_ref.get(r["referred_by"], r["referred_by"] or "")
        vals[-1] = vals[-1] or ""
        w.writerow(vals)
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=kite-waitlist.csv"},
    )


@app.get("/admin/test-email", include_in_schema=False)
def admin_test_email(request: Request):
    """Send a test alert right now and show exactly what happened."""
    require_admin(request)
    lines = [f"SMTP server: {SMTP_HOST}:{SMTP_PORT}",
             f"KITE_SMTP_USER set: {'yes (' + SMTP_USER + ')' if SMTP_USER else 'NO'}",
             f"KITE_SMTP_PASS set: {'yes' if SMTP_PASS else 'NO'}",
             f"Sending from: {NOTIFY_FROM}", f"Sending to: {NOTIFY_TO}", ""]
    if not (SMTP_USER and SMTP_PASS):
        lines.append("Not sent: add KITE_SMTP_USER and KITE_SMTP_PASS in Render > kite > Environment.")
    else:
        msg = EmailMessage()
        msg["Subject"] = "Kite test alert"
        msg["From"] = f"Kite <{NOTIFY_FROM}>"
        msg["To"] = NOTIFY_TO
        msg.set_content("If you can read this, sign-up alerts are working.")
        try:
            deliver(msg)
            lines.append("Sent. Check the inbox for " + NOTIFY_TO + " (and Junk) in the next minute.")
        except Exception as e:
            err = str(e).replace(SMTP_PASS, "***")
            lines.append(f"Failed: {type(e).__name__}: {err}")
    return Response("\n".join(lines), media_type="text/plain")


@app.get("/admin", include_in_schema=False)
def admin_summary(request: Request):
    if not is_admin(request):
        return HTMLResponse(LOGIN_PAGE.format(error=""))
    alerts = []
    try:
        with closing(db()) as conn:
            alerts = conn.execute("SELECT at, ok, detail FROM alert_log ORDER BY id DESC LIMIT 10").fetchall()
    except sqlite3.OperationalError:
        pass
    import html as _h
    alerts_html = "<h2>Recent alert emails (UTC)</h2><table>" + ("".join(
        f"<tr><td>{a['at']}</td><td>{'✅' if a['ok'] else '❌'} {_h.escape(a['detail'])}</td></tr>" for a in alerts)
        or "<tr><td>No alert emails attempted since this was added.</td></tr>") + "</table>"
    with closing(db()) as conn:
        total = conn.execute("SELECT COUNT(*) FROM signups").fetchone()[0]
        groups = {
            col: conn.execute(
                f"SELECT {col} AS k, COUNT(*) AS n FROM signups WHERE COALESCE({col}, '') != '' GROUP BY {col} ORDER BY n DESC"
            ).fetchall()
            for col in ("worry", "language")
        }
        device_rows = conn.execute("SELECT phone FROM signups").fetchall()
        age_rows = conn.execute("SELECT kid_age FROM signups").fetchall()
    counts = {d: 0 for d in DEVICES}
    for (val,) in device_rows:
        for d in (val or "").split(", "):
            if d in counts:
                counts[d] += 1
    age_order = ["Under 10", "10", "11", "12", "13", "14", "15", "Over 15"]
    age_counts = {a: 0 for a in age_order}
    kids_total = 0
    for (val,) in age_rows:
        for a in (val or "").split(", "):
            if a in age_counts:
                age_counts[a] += 1
                kids_total += 1
    groups["kid_age"] = [{"k": a, "n": n} for a, n in age_counts.items() if n]
    groups["devices"] = [{"k": k, "n": n} for k, n in sorted(counts.items(), key=lambda kv: -kv[1]) if n]
    with closing(db()) as conn:
        people = conn.execute(
            "SELECT created_at, name, email, kid_age, worry, phone, language, source, referred_by, channel FROM signups ORDER BY id DESC"
        ).fetchall()
        names_by_ref = referrer_names(conn)
        week = conn.execute("SELECT COUNT(*) FROM signups WHERE created_at >= datetime('now', '-7 days')").fetchone()[0]
        visit_rows = conn.execute(
            "SELECT day, event, channel, COUNT(*) AS n FROM visits WHERE day >= date('now', '-13 days') GROUP BY day, event, channel"
        ).fetchall()
        joined_rows = conn.execute(
            "SELECT date(created_at) AS day, COALESCE(channel, 'Before tracking') AS channel, COUNT(*) AS n FROM signups "
            "WHERE created_at >= date('now', '-13 days') GROUP BY day, channel"
        ).fetchall()
    try:
        from zoneinfo import ZoneInfo
        tz, tz_name = ZoneInfo(ADMIN_TZ), "Eastern"
    except Exception:
        tz, tz_name = timezone.utc, "UTC"

    def when(ts: str) -> str:
        try:
            d = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(tz)
            return d.strftime("%a %-d %b, %-I:%M %p")
        except Exception:
            return ts

    e = _h.escape
    spanish = sum(1 for p in people if p["language"] in ("Spanish", "Both"))
    brought = {}
    for p in people:
        if p["referred_by"]:
            brought[p["referred_by"]] = brought.get(p["referred_by"], 0) + 1
    referred_total = sum(brought.values())

    def table(title, rows):
        top = max([r["n"] for r in rows] or [1])
        items = "".join(
            f"<tr><td>{e(r['k'] or 'Not asked')}<div class=bar><span style='width:{round(100 * r['n'] / top)}%'></span></div></td><td>{r['n']}</td></tr>"
            for r in rows) or "<tr><td colspan=2>None yet</td></tr>"
        return f"<h2>{title}</h2><table class=agg>{items}</table>"

    cards = "".join(f"""<div class=person>
  <div class=top><b>{e(p['name'])}</b><span>{e(when(p['created_at']))}</span></div>
  <a href="mailto:{e(p['email'])}">{e(p['email'])}</a>
  <div class=chips>{f"<span class=c-age>Ages: {e(p['kid_age'])}</span>" if p['kid_age'] else ""}{f"<span class=c-worry>{e(p['worry'])}</span>" if p['worry'] else ""}
  <span>{e(p['phone'] or '')}</span>{f"<span>{e(p['language'])}</span>" if p['language'] else ""}
  {f"<span class=c-via>via {e(p['channel'])}</span>" if p['channel'] else ""}
  {f"<span class=c-ref>Referred by {e(names_by_ref.get(p['referred_by'], 'a parent'))}</span>" if p['referred_by'] else ""}
  {f"<span class=c-star>⭐ Brought {brought[ref_code(p['email'])]} {'family' if brought[ref_code(p['email'])] == 1 else 'families'}</span>" if ref_code(p['email']) in brought else ""}</div></div>"""
        for p in people) or "<p>No sign-ups yet.</p>"

    week_start = (datetime.now(timezone.utc) - timedelta(days=6)).strftime("%Y-%m-%d")
    funnel = {"view": 0, "form_seen": 0, "form_start": 0, "joined": 0}
    by_chan: dict[str, dict] = {}
    by_day: dict[str, dict] = {}
    for r in visit_rows:
        by_day.setdefault(r["day"], {"view": 0, "form_start": 0, "joined": 0})
        if r["event"] in ("view", "form_start"):
            by_day[r["day"]][r["event"]] += r["n"]
        if r["day"] >= week_start:
            funnel[r["event"]] += r["n"]
            c = by_chan.setdefault(r["channel"], {"view": 0, "form_start": 0, "joined": 0})
            if r["event"] in c:
                c[r["event"]] += r["n"]
    for r in joined_rows:
        by_day.setdefault(r["day"], {"view": 0, "form_start": 0, "joined": 0})["joined"] += r["n"]
        if r["day"] >= week_start:
            funnel["joined"] += r["n"]
            by_chan.setdefault(r["channel"], {"view": 0, "form_start": 0, "joined": 0})["joined"] += r["n"]

    def pct(a, b):
        return f"{round(100 * a / b)}%" if b else "–"
    steps = [("Visited the site", funnel["view"]), ("Scrolled to the form", funnel["form_seen"]),
             ("Started filling it in", funnel["form_start"]), ("Joined", funnel["joined"])]
    top_v = max(funnel["view"], 1)
    funnel_html = "".join(
        f"<tr><td>{label}<div class=bar><span style='width:{round(100 * n / top_v)}%'></span></div></td>"
        f"<td>{n}</td><td class=muted>{pct(n, steps[i - 1][1]) if i else ''}</td></tr>"
        for i, (label, n) in enumerate(steps))
    chan_html = "".join(
        f"<tr><td>{e(k)}</td><td>{v['view']}</td><td>{v['form_start']}</td><td>{v['joined']}</td></tr>"
        for k, v in sorted(by_chan.items(), key=lambda kv: (-kv[1]["view"], -kv[1]["joined"]))
    ) or "<tr><td colspan=4>No visits yet</td></tr>"
    day_html = "".join(
        f"<tr><td>{datetime.strptime(d, '%Y-%m-%d').strftime('%a %-d %b')}</td><td>{v['view']}</td><td>{v['form_start']}</td><td>{v['joined']}</td></tr>"
        for d, v in sorted(by_day.items(), reverse=True)
    ) or "<tr><td colspan=4>No visits yet</td></tr>"
    website_html = f"""<h2>Website, last 7 days</h2>
<table class=agg>{funnel_html}</table>
<p class=note>Visits are counted once per person per day, from the moment the page loads. Percentages compare each step with the one before.</p>
<h2>Where visitors came from (last 7 days)</h2>
<table class=grid><tr><th>Source</th><th>Visits</th><th>Started form</th><th>Joined</th></tr>{chan_html}</table>
<h2>Day by day (last 14 days, UTC)</h2>
<table class=grid><tr><th>Day</th><th>Visits</th><th>Started form</th><th>Joined</th></tr>{day_html}</table>"""

    html = f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><meta name=robots content=noindex>
<title>Kite waitlist</title>
<style>body{{font-family:system-ui;max-width:680px;margin:32px auto;padding:0 18px;color:#14213D;background:#F4F8FF}}
h1{{color:#1F6FE5;margin:0 0 6px}}h2{{margin:28px 0 10px;font-size:20px}}a{{color:#1F6FE5}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:18px 0}}
.stat{{background:#fff;border-radius:16px;padding:14px;text-align:center;box-shadow:0 4px 14px rgba(31,111,229,.07)}}
.stat b{{display:block;font-size:28px;color:#1F6FE5}}.stat span{{font-size:12px;color:#5B6B82;font-weight:700}}
.person{{background:#fff;border-radius:16px;padding:14px 16px;margin-bottom:10px;box-shadow:0 4px 14px rgba(31,111,229,.07)}}
.person .top{{display:flex;justify-content:space-between;gap:10px;align-items:baseline}}.person .top span{{font-size:13px;color:#5B6B82}}
.person a{{font-size:14px;word-break:break-all}}
.chips{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}.chips span{{font-size:12px;font-weight:700;padding:4px 9px;border-radius:999px;background:#EEF3FB}}
.chips .c-via{{background:#F1EAFE;color:#5B2DB5}}.chips .c-age{{background:#EAF2FF;color:#1F6FE5}}.chips .c-ref{{background:#E3F7EE;color:#0E7A55}}.chips .c-star{{background:#FFF6D6;color:#8A5A00}}.chips .c-worry{{background:#FFF1EC;color:#C2410C}}
table{{border-collapse:collapse;width:100%;background:#fff;border-radius:16px;overflow:hidden}}td{{padding:10px 12px;border-bottom:1px solid #E3E8F0;vertical-align:top}}
.agg td:nth-child(2){{text-align:right;font-weight:700;width:48px}}.agg td.muted{{text-align:right;width:48px;color:#5B6B82;font-size:13px}}
.grid th{{text-align:left;font-size:12px;color:#5B6B82;padding:10px 12px;border-bottom:1px solid #E3E8F0}}.grid td:not(:first-child),.grid th:not(:first-child){{text-align:right;width:70px}}
.note{{font-size:13px;color:#5B6B82;margin:8px 2px 0}}
.bar{{height:6px;border-radius:3px;background:#EEF3FB;margin-top:6px}}.bar span{{display:block;height:100%;border-radius:3px;background:#1F6FE5}}
@media(max-width:520px){{.stats{{grid-template-columns:repeat(2,1fr)}}}}</style>
<h1>Kite waitlist</h1>
<p><a href="/admin/signups.csv">Download CSV</a> · <a href="/admin/test-email">Send a test alert email</a></p>
<div class=stats><div class=stat><b>{total}</b><span>families</span></div><div class=stat><b>{kids_total}</b><span>children</span></div>
<div class=stat><b>{week}</b><span>this week</span></div><div class=stat><b>{referred_total}</b><span>referred by a friend</span></div></div>
{website_html}
<h2>Everyone who’s joined <span style="font-weight:400;font-size:14px;color:#5B6B82">(newest first, {tz_name} time)</span></h2>
{cards}
{table("Biggest worry", groups["worry"])}{table("Children’s ages", groups["kid_age"])}{table("Devices (families can pick more than one)", groups["devices"])}{table("Preferred language", groups["language"])}
{alerts_html}"""
    return HTMLResponse(html)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
