#!/usr/bin/env python3
"""Controlla i canali YouTube del gruppo e aggiunge al foglio i nuovi video (golf, Sdrogo Corse, UNO).

Uso:  python3 scripts/check_new_videos.py
Esce con codice 0 e scrive "nuovi=N" su stdout (e in $GITHUB_OUTPUT, se c'è).

Legge i feed RSS pubblici dei canali (nessuna chiave serve). Ogni video nuovo con "golf"
nel titolo finisce nel foglio Partite come "in arrivo": il sito lo mostra subito come
ultima golfatina uscita, e il risultato si aggiunge poi a mano (foglio Golf).
"""
import datetime
import os
import pathlib
import re
import sys
import urllib.request
import json
import xml.etree.ElementTree as ET

import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "golfatine.xlsx"
PENDING_NOTE = "aggiunta in automatico"
PUBLISHED = ROOT / "data" / "published.json"  # ora esatta di uscita di ogni video (serve ai pronostici)


OTHER_GAMES = r"\bGTA\b|\bgolf|\bcorse\b|minecraft|fortnite|mario|trackmania|\bep\.?\s*\d|episodio"
UNO_CONTEXT = (
    r"^\W*UNO\b"                                  # titolo che inizia con UNO ("UNO CONIGLI RABBIOSI")
    r"|\b(?i:a|ad|di|su|senza)\s+[\"'“]?UNO\b"    # "giocare ad UNO", "partita di UNO", "su UNO"
    r"|[\"'“]UNO[\"'”]"                           # "UNO" tra virgolette
    r"|\|\|\s*UNO\b"                               # "... || UNO @JTaz"
    r"|\bUNO\s+(?i:no\s+mercy|flip|party|all\s+wild)"  # varianti del gioco
)


def is_uno(title):
    """UNO solo con un contesto chiaro del gioco: la parola maiuscola da sola non basta
    ("IN UNO STRIP CLUB" non è il gioco) e niente titoli che nominano altri giochi."""
    if re.search(OTHER_GAMES, title, re.I):
        return False
    return bool(re.search(UNO_CONTEXT, title))  # "UNO" sempre maiuscolo: "uno" minuscolo è il numero


def game_of(title):
    """Che gioco è, dal titolo. None se non è un video del campionato."""
    if re.search(r"battle\s*golf", title, re.I):
        return "Super Battle Golf"
    if re.search(r"golf", title, re.I):
        return "Golf With Your Friends"
    if re.search(r"sdrogo\s*corse|ghsbr\s*corse", title, re.I):
        return "GTA V Online"
    if is_uno(title):
        return "UNO"
    return None

# Canali dove escono le golfatine (nome come nel foglio -> id del canale)
CHANNELS = {
    "Just Rohn JR": "UCFC5MMXpoLq4MTJpli_mXDg",
    "Delux": "UCOwBvtQrGrXzlzq2JaAIqmw",
    "GaBBoDSQ": "UCck1Wrv-6h44db16OL4geOQ",
    "Around Dread": "UCW3E__9XjSlKvmX5PHH7hzg",
    "JTaz Extra": "UCCtG3gCdGtDVPPmJpmXkIuQ",
    "oessaM": "UCpSyY997DngPOy5OtFzx9oQ",
    "ilMasseo": "UCH5dV7XjIpPGtqYlHXtG20Q",
    "Mollu": "UCRpBCZHwzEdkuCyvbP5AvHg",
}
OWNER = {"Just Rohn JR": "rohn", "Delux": "delux", "GaBBoDSQ": "gabbo", "Around Dread": "dread",
         "JTaz Extra": "jtaz", "oessaM": "masseo", "ilMasseo": "masseo", "Mollu": "mollu"}
# Come vengono scritti i nomi nei titoli
NAMES = {
    "rohn": r"rohn|\bjr\b", "delux": r"delux|\bdelu\b|deluca|de luca", "gabbo": r"gabbo|gabby",
    "dread": r"dread", "mollu": r"mollu|mollura", "masseo": r"masseo", "jtaz": r"jtaz",
}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}


def feed(channel_id):
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "golfatine-site/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    for e in root.findall("a:entry", NS):
        link = e.find("a:link", NS).get("href", "")
        yield {
            "id": e.find("yt:videoId", NS).text,
            "title": e.find("a:title", NS).text or "",
            "published": e.find("a:published", NS).text or "",
            "short": "/shorts/" in link,
        }


def main():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["Partite"]
    header = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(header) if h}
    known = {r[0] for r in ws.iter_rows(min_row=2, values_only=True) if r[0]}
    last_row = max((i for i, r in enumerate(ws.iter_rows(values_only=True), 1) if r[0]), default=1)
    # Solo video recenti: quelli vecchi rimasti fuori dal foglio sono stati esclusi apposta
    since = (datetime.date.today() - datetime.timedelta(days=10)).isoformat()

    published = json.loads(PUBLISHED.read_text(encoding="utf-8")) if PUBLISHED.exists() else {}
    published_before = dict(published)
    added, failed = [], []
    for channel, cid in CHANNELS.items():
        try:
            videos = list(feed(cid))
        except Exception as e:  # un canale che non risponde non blocca gli altri
            failed.append(f"{channel}: {e}")
            continue
        for v in videos:
            t = v["title"]
            game = game_of(t)
            if v["short"] or not game:
                continue
            if v["published"]:
                published[v["id"]] = v["published"]
            if v["id"] in known or v["published"][:10] < since:
                continue
            players = [p for p, rx in NAMES.items() if re.search(rx, t, re.I)]
            if OWNER[channel] not in players:
                players.insert(0, OWNER[channel])
            last_row += 1
            values = {
                "video_id": v["id"], "data": v["published"][:10], "gioco": game, "canale": channel, "titolo": t,
                "partecipanti": ", ".join(players), "url": f"https://www.youtube.com/watch?v={v['id']}",
                "note": f"{PENDING_NOTE} il {datetime.date.today().strftime('%d/%m')}: risultato da inserire",
            }
            for k, val in values.items():
                if k in col:
                    ws.cell(last_row, col[k], val)
            known.add(v["id"])
            added.append(f"{values['data']} {channel}: {t}")

    if added:
        wb.save(XLSX)
    if published != published_before:
        PUBLISHED.write_text(json.dumps(dict(sorted(published.items())), indent=1) + "\n", encoding="utf-8")
    for a in added:
        print("nuovo:", a)
    for f in failed:
        print("canale non raggiunto:", f, file=sys.stderr)
    print(f"nuovi={len(added)}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"nuovi={len(added)}\n")


if __name__ == "__main__":
    main()
