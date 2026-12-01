# Kite — landing page and waitlist

The public landing page for Kite plus a tiny sign-up API. Same setup as Pondly: FastAPI on Render, data on a small persistent disk.

- `/` — landing page in English (`app/static/index.html`); `/es` — Spanish (`app/static/index_es.html`, generated)
- `POST /api/waitlist` — saves a sign-up (name, email, kid's age, biggest worry, phone). Same email twice updates the answers.
- `/admin?token=…` — sign-up totals by worry, age and phone
- `/admin/signups.csv?token=…` — download every sign-up

## Deploy on Render
1. Render dashboard → **New → Blueprint** → pick this repo → **Apply**. It creates the `kite` web service with a 1 GB disk (Starter plan, about $7/month).
2. When it's live, open the service → **Environment** → copy `KITE_ADMIN_TOKEN`. That's your admin key.
3. **Settings → Custom Domains** → add your domain (and `www.`), then add the DNS records Render shows at your domain registrar. HTTPS is automatic.

## Run locally
```
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
KITE_ADMIN_TOKEN=test uvicorn app.main:app --reload
```
Tests: `pip install pytest httpx && python -m pytest -q`

## Editing the landing page
Edit `app/static/index.html`, add any new text to `i18n/es.py`, then run `python tools/build_es.py` to regenerate the Spanish page. The tests fail if you forget.
