"""Build the Spanish landing page (app/static/index_es.html) from the English one.

Run after any change to app/static/index.html:
    python tools/build_es.py
It fails loudly if any visible English text has no Spanish translation in i18n/es.py.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from i18n.es import ATTR, JS, TEXT  # noqa: E402

KEEP = {  # text that stays the same in Spanish
    "kite", "N", "new_friend_22", "ok", "EN", "ES", "1.4M", "Snapchat", "Instagram", "Discord", "WhatsApp",
    "iMessage", "ChatGPT", "iPhone", "iPad", "Android", "Common Sense Media, 2025", "NCMEC CyberTipline, 2025",
    "Pew Research Center, 2022", "@kite_app.ai", "hello@askkite.app", "Block Sky", "Sunset", "Glow Cave", "Pixel Grove", "Family Online Safety Institute, 2026", "© 2026 Kite ·",
}


def build() -> str:
    src = (ROOT / "app/static/index.html").read_text(encoding="utf-8")
    head, body = src.split("<body>", 1)
    out, missing = [], []

    def text(seg: str) -> str:
        core = seg.strip()
        if not core or not re.search(r"[A-Za-z]{2}", core) or core in KEEP:
            return seg
        if core not in TEXT:
            missing.append(core)
            return seg
        return seg.replace(core, TEXT[core])

    # translate text nodes outside <style>/<script>
    for part in re.split(r"(<style>.*?</style>|<script>.*?</script>|<[^>]+>)", body, flags=re.S):
        if part.startswith("<"):
            out.append(part)
        else:
            out.append(text(part))
    body = "".join(out)
    html = head + "<body>" + body

    for en, es in ATTR.items():
        html = html.replace(f'"{en}"', f'"{es}"')
    for en, es in JS.items():
        if en not in html:
            missing.append("JS: " + en)
        html = html.replace(en, es)

    # structural changes
    swaps = [
        ('<html lang="en">', '<html lang="es">'),
        ('<title>Kite — an AI guide in your child’s keyboard</title>', '<title>Kite: una guía con IA en el teclado de tu hijo</title>'),
        ('<a href="/" lang="en" class="on" aria-current="page">EN</a><a href="/es" lang="es" hreflang="es">ES</a>',
         '<a href="/" lang="en" hreflang="en">EN</a><a href="/es" lang="es" class="on" aria-current="page">ES</a>'),
        ('href="/privacy"', 'href="/es/privacy"'),
        ('<meta property="og:url" content="https://askkite.app/">', '<meta property="og:url" content="https://askkite.app/es">'),
        ('<link rel="canonical" href="https://askkite.app/">', '<link rel="canonical" href="https://askkite.app/es">'),
        ('href="/terms"', 'href="/es/terms"'),
        ('<div class="krow k2"><b data-k="a">a</b>', '<div class="krow"><b data-k="a">a</b>'),
        ('<b data-k="l">l</b></div>', '<b data-k="l">l</b><b data-k="ñ">ñ</b></div>'),
    ]
    for a, b in swaps:
        if a not in html:
            missing.append("SWAP: " + a[:60])
        html = html.replace(a, b)

    if missing:
        sys.exit("Missing Spanish for:\n  " + "\n  ".join(missing))
    return html


if __name__ == "__main__":
    (ROOT / "app/static/index_es.html").write_text(build(), encoding="utf-8")
    print("Wrote app/static/index_es.html")
