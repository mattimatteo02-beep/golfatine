#!/usr/bin/env python3
"""Controlla i canali YouTube del gruppo e aggiunge al foglio i nuovi video (golf, Sdrogo Corse, UNO).

Uso:  python3 scripts/check_new_videos.py
Esce con codice 0 e scrive "nuovi=N" su stdout (e in $GITHUB_OUTPUT, se c'è).

Legge i feed RSS pubblici dei canali e i tag dei video. Un video nuovo va sul sito ("in arrivo")
SOLO se è sicuro: gioco chiaro dal titolo/tag, nessun altro gioco nominato, almeno 2 membri del
gruppo nel titolo o nei tag. Una parola chiave da sola non basta mai.
Un solo membro del gruppo -> mai sul sito. Nel dubbio il video finisce nel foglio con gioco
"Da verificare" (fuori dal sito) e nell'elenco data/da_verificare.md, da far confermare a Matteo.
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
REVIEW_FILE = ROOT / "data" / "da_verificare.md"
PUBLISHED = ROOT / "data" / "published.json"  # ora esatta di uscita di ogni video (serve ai pronostici)


OTHER_GAMES = r"\bGTA\b|\bgolf|\bcorse\b|minecraft|fortnite|mario|trackmania|\bep\.?\s*\d|episodio|mafios|criminal"  # UNO mafioso/criminale = altro gioco (Matteo 06/12)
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


# Altri giochi nominati nel titolo: allora "golfatina" o "corse" non bastano per essere sicuri
# (es. "SDROGO GOLFATINA MA SU GTAVI" è GTA VI giocato da Gabbo, non una golfatina).
OTHER_GAME_NAMES = (r"\bGTA\b|GTA\s*V?I\b|GTAV?I\b|GTA\s*6|grand\s*theft|minecraft|fortnite|roblox|fall\s*guys|"
                    r"mario|trackmania|need\s*for\s*speed|\bNFS\b|forza\s*(?:horizon|motorsport)|rocket\s*league|"
                    r"among\s*us|\bcod\b|zombies|warzone|\blego\b|bully|iracing|zula|the\s*crew|\bCTR\b|skylanders|"
                    r"counter|\bma\s+su\b|\bma\s+(?:non|siamo)\b|nuovo\s*gioco|vita\s*reale|dal\s*vivo|\birl\b|roleplay|\bRP\b")
GTA_V = r"GTA\s*(?:V|5)\b(?!I)|GTAV\b(?!I)|GTA\s*online"
# Titoli che POTREBBERO interessare il sito: se non è tutto chiaro finiscono "da verificare" (chiedere a Matteo)
MAYBE = r"golf|sdrogo|ghsbr|corse|addobbo|\bUNO\b|cheater"
REVIEW = "Da verificare"  # etichetta nel foglio Partite: il sito non mostra queste righe


def classify(title, tags):
    """Decide cosa fare di un video dal titolo e dai tag. Ritorna (gioco, dubbio):
    - (gioco, None): sicuro, il video va sul sito (se ci sono almeno 2 membri)
    - (gioco_o_None, motivo): potrebbe interessare ma non è sicuro -> da verificare con Matteo
    - (None, None): non interessa
    Una parola chiave da sola non basta mai."""
    tagtext = " | ".join(tags)
    other = re.search(OTHER_GAME_NAMES, title, re.I)
    if re.search(r"golf", title, re.I):
        if re.search(r"super\s*battle\s*golf", title + " | " + tagtext, re.I):
            game = "Super Battle Golf"
        elif re.search(r"golf\s*with\s*your\s*friends", title + " | " + tagtext, re.I):
            game = "Golf With Your Friends"
        else:
            return None, "golf ma non si capisce se Golf With Your Friends o Super Battle Golf"
        if other:
            return game, f"il titolo nomina anche un altro gioco ({other.group(0)})"
        return game, None
    if re.search(r"(?:sdrogo|ghsbr|zugu)\s*corse", title, re.I):
        if other and not re.search(GTA_V, title, re.I):
            return None, f"corse ma forse su un altro gioco ({other.group(0)})"
        if re.search(GTA_V, title + " | " + tagtext, re.I) and not re.search(r"GTA\s*V?I\b|GTAV?I\b|GTA\s*6", title, re.I):
            return "GTA V Online", None
        return "GTA V Online", "corse ma non è scritto che sono su GTA V"
    if re.search(r"UNO\s*(?:MAFIOS|CRIMINAL)|cheater'?s\s*table", title, re.I):  # Matteo 06/12: UNO mafioso = Cheater's Table
        if other:
            return "Cheater's Table", f"Cheater's Table ma il titolo nomina altro ({other.group(0)})"
        return "Cheater's Table", None
    if is_uno(title):
        live = re.search(r"giochi\s*\W*\s*melagoo?d|melagoo?dian|dal\s*vivo|\birl\b|carte\s*vere|si\s*eliminano", title, re.I)
        if live:
            return "UNO", f"forse UNO dal vivo, che non conta ({live.group(0)})"
        if other:
            return "UNO", f"UNO ma il titolo nomina altro ({other.group(0)})"
        return "UNO", None
    if re.search(MAYBE, title, re.I):
        return None, "il titolo contiene una parola del campionato ma non è chiaro che sia una partita"
    return None, None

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
    "rohn": r"rohn|jrhon|\bjr\b", "delux": r"delux|\bdelu\b|deluca|de luca", "gabbo": r"gabbo|gabby",
    "dread": r"dread|dredde", "mollu": r"mollu|mollura|hulk\s*hogan", "masseo": r"masseo|oessam",
    "jtaz": r"jtaz|j\s*taz|titti-?2|zugolo|tiziano31",
}
MIN_MEMBERS = 2  # regola di Matteo: un video con un solo membro del gruppo non va MAI sul sito
# Tag che i canali mettono sempre (nome del gruppo, del canale): non dicono chi gioca
TAG_NOISE = r"melagoo?do|gabbodsq|gabbodsquared|just\s*rohn|around\s*dread|ilmasseo|oessam"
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


def video_tags(video_id):
    """Tag (keywords) del video dalla pagina YouTube: i canali ci scrivono gioco e chi gioca.
    None se la pagina non risponde."""
    url = f"https://www.youtube.com/watch?v={video_id}&hl=it"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 golfatine-site/1.0", "Accept-Language": "it"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
        m = re.search(r'"keywords":(\[[^\]]*\])', html)
        return json.loads(m.group(1)) if m else []
    except Exception:
        return None


def members(title, owner, tags):
    """Membri del gruppo nel video: il proprietario del canale + i nomi nel titolo e nei tag."""
    text = " | ".join([title] + [t for t in tags if not re.search(TAG_NOISE, t, re.I)])
    found = [p for p, rx in NAMES.items() if re.search(rx, text, re.I)]
    if owner not in found:
        found.insert(0, owner)
    return found


def write_review_list(ws, col):
    """data/da_verificare.md: i video in sospeso che Matteo deve confermare (non sono sul sito)."""
    out = ["# Video da verificare", "",
           "Questi video NON sono sul sito. Per pubblicarne uno: nel foglio Partite metti il gioco giusto",
           "nella colonna gioco (e controlla i partecipanti); se non va sul sito metti \"Non conta\".", ""]
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[col["gioco"] - 1] == REVIEW]
    for r in sorted(rows, key=lambda r: str(r[col["data"] - 1]), reverse=True):
        g = lambda k: r[col[k] - 1] or ""
        out.append(f"- {str(g('data'))[:10]} · {g('canale')} · [{g('titolo')}]({g('url')}) · membri: {g('partecipanti')} · {g('note')}")
    if not rows:
        out.append("Nessun video in sospeso.")
    REVIEW_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")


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
    added, review, failed, skipped = [], [], [], []
    for channel, cid in CHANNELS.items():
        try:
            videos = list(feed(cid))
        except Exception as e:  # un canale che non risponde non blocca gli altri
            failed.append(f"{channel}: {e}")
            continue
        for v in videos:
            t = v["title"]
            if v["short"] or not re.search(MAYBE, t, re.I):
                continue
            if v["published"]:
                published[v["id"]] = v["published"]
            if v["id"] in known or v["published"][:10] < since:
                continue
            tags = video_tags(v["id"])
            game, doubt = classify(t, tags or [])
            if not game and not doubt:
                continue
            players = members(t, OWNER[channel], tags or [])
            if len(players) < MIN_MEMBERS:
                if tags is not None and doubt:  # un solo membro e gioco incerto: non è un video di gruppo, mai sul sito
                    skipped.append(f"{v['published'][:10]} {channel}: {t}")
                    continue
                # Gioco certo ma un solo nome in titolo/tag (es. golfatina di Gabbo senza nomi nel titolo):
                # mai sul sito da solo, ma va controllato chi gioca davvero invece di perderlo
                doubt = doubt or ("nel titolo e nei tag c'è un solo membro del gruppo: controllare chi gioca"
                                  if tags is not None else "trovato un solo membro del gruppo (tag del video non leggibili)")
            if tags is None and not doubt:
                doubt = "tag del video non leggibili: gioco e partecipanti presi solo dal titolo"
            last_row += 1
            if doubt:
                note = f"DA VERIFICARE con Matteo ({datetime.date.today().strftime('%d/%m')}): {doubt}" + (f"; gioco probabile {game}" if game else "")
            else:
                note = f"{PENDING_NOTE} il {datetime.date.today().strftime('%d/%m')}: risultato da inserire"
            values = {
                "video_id": v["id"], "data": v["published"][:10], "gioco": REVIEW if doubt else game, "canale": channel,
                "titolo": t, "partecipanti": ", ".join(players), "url": f"https://www.youtube.com/watch?v={v['id']}",
                "note": note,
            }
            for k, val in values.items():
                if k in col:
                    ws.cell(last_row, col[k], val)
            known.add(v["id"])
            (review if doubt else added).append(f"{values['data']} {channel}: {t} — {doubt or game}")

    if added or review:
        wb.save(XLSX)
    write_review_list(ws, col)
    if published != published_before:
        PUBLISHED.write_text(json.dumps(dict(sorted(published.items())), indent=1) + "\n", encoding="utf-8")
    for a in added:
        print("nuovo:", a)
    for r in review:
        print("da verificare:", r)
    for sk in skipped:
        print("saltato, un solo membro del gruppo:", sk)
    for f in failed:
        print("canale non raggiunto:", f, file=sys.stderr)
    print(f"nuovi={len(added)}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"nuovi={len(added)}\n")


if __name__ == "__main__":
    main()
