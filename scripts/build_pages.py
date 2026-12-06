"""Genera le pagine di testo statiche del sito (giochi, stagioni, giocatori, archivio) e la sitemap.

Legge docs/data.js (scritto da scripts/build_data.py) e scrive file HTML semplici, leggibili
anche senza JavaScript: servono ai visitatori che arrivano da Google e ai controlli di AdSense.
Anche chi-siamo, regolamento e contatti nascono da qui (testi scritti a mano in fondo al file),
così hanno la stessa testata e lo stesso piè di pagina. cookie.html invece è un file a parte.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]

# Descrizioni dei giochi scritte a mano
GAME_TEXT = {
    "golf": [
        "Golf With Your Friends è un minigolf in multigiocatore: fino a dodici persone tirano sulla stessa buca nello stesso momento, su percorsi pieni di rampe, trampolini, trappole e scorciatoie. Ogni buca ha un par, e alla fine del percorso vince chi ha fatto meno colpi in totale.",
        "Nel gruppo MELAGODO queste partite si chiamano golfatine. Di solito si gioca su mappe create dalla community di Steam, spesso a tema (spazio, Natale, pirati, città italiane), e alcune volte con regole speciali come la modalità a punti o le collisioni attive tra le palline.",
        "Per ogni video UMC legge il tabellone finale: la posizione di ciascun giocatore, i colpi totali, il risultato rispetto al par e quanti hole in one ha fatto. Il primo classificato prende la vittoria, i primi tre il podio.",
    ],
    "sbg": [
        "Super Battle Golf è un golf caotico in cui i giocatori si possono colpire, spingere e ostacolare mentre cercano di mandare la pallina in buca. Non conta solo la precisione: conta anche sopravvivere agli scherzi degli altri.",
        "A differenza di Golf With Your Friends, qui il gioco assegna punti a ogni buca e la classifica finale è ordinata per punti. UMC registra la posizione finale e il punteggio di ciascun giocatore del gruppo.",
    ],
    "uno": [
        "UNO è il classico gioco di carte: si scarta una carta dello stesso colore o dello stesso numero di quella sul tavolo, si usano le carte speciali per far pescare o saltare gli avversari e si grida UNO quando resta una carta sola.",
        "Nei video del gruppo si gioca alla versione per computer, a volte con varianti come la modalità a squadre o le regole della casa. Spesso la partita va avanti per più mani fino a un punteggio obiettivo.",
        "Per UNO il gioco mostra con chiarezza soltanto chi vince, quindi UMC conta solo il vincitore di ogni video. Se vince un ospite esterno al gruppo, quel video non dà la vittoria a nessuno dei sette.",
    ],
    "cheaters": [
        "Cheater's Table è un gioco di carte per computer che somiglia a UNO, ma con una differenza: quando non hai una carta da giocare puoi barare. Chi bara può farlo davvero o fingere, e il giocatore dopo deve indovinare se c'è stato l'imbroglio. Nei video del gruppo è comparso anche con il nome di \"UNO mafioso\".",
        "È una categoria a sé, separata da UNO. Come per UNO, UMC conta solo il vincitore di ogni video.",
    ],
    "gta": [
        "Le Sdrogo Corse sono le gare in GTA V Online organizzate dal gruppo: liste di corse create dai giocatori, con auto improbabili, piste assurde, salti nel vuoto e incidenti a catena. Il nome viene dai titoli dei video, ed è diventato una piccola tradizione che va avanti dal 2016.",
        "Ogni video contiene una lista di gare. Alla fine della lista GTA mostra la classifica a punti: chi è primo vince la lista. UMC registra per ogni giocatore la posizione nella lista, i punti totali e quante singole gare ha vinto (una gara vinta vale 15 punti).",
        "Contano solo le corse in GTA, dal 1° gennaio 2016 in poi, nei video in cui gioca almeno un membro del gruppo oltre a chi carica il video.",
    ],
}

# I nomi "da confermare" restano nei dati ma sul sito si mostra solo il nome
CLEAN = re.compile(r"\s*\((da confermare|forse [^)]*|[^)]*o [^)]*)\)", re.I)


def load():
    s = (DOCS / "data.js").read_text(encoding="utf-8")
    return json.loads(s[s.index("{"):s.rstrip().rstrip(";").rindex("}") + 1])


D = load()
CUR = int(D["updated"][:4])
GAME = {g["id"]: g for g in D["games"]}
CORE = [p for p, v in D["players"].items() if not v["guest"]]


def e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def name(p):
    return CLEAN.sub("", D["players"][p]["name"]) if p in D["players"] else p


def guest(p):
    return p not in D["players"] or D["players"][p]["guest"]


def date_it(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {MESI[int(m) - 1]} {y}"


def num(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def par(v):
    if v is None:
        return "–"
    v = round(v, 1)
    if v == 0:
        return "pari"
    return ("+" if v > 0 else "−") + num(abs(v)).removesuffix(",0")


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def list_it(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " e " + xs[-1]


# ---------- calcoli (stesse regole di docs/app.js) ----------
def standings(game, season=None):
    ms = [m for m in D["matches"] if m["game"] == game and (season is None or m["season"] == season)]
    t = {}
    for m in ms:
        for r in m["results"]:
            if guest(r["p"]):
                continue
            s = t.setdefault(r["p"], {"p": r["p"], "played": 0, "wins": 0, "podi": 0, "posSum": 0, "posN": 0,
                                      "toPar": [], "hio": 0, "races": 0})
            s["played"] += 1
            pos = r.get("pos")
            if pos == 1:
                s["wins"] += 1
            if pos is not None and pos <= 3:
                s["podi"] += 1
            if pos is not None:
                s["posSum"] += pos
                s["posN"] += 1
            if r.get("toPar") is not None:
                s["toPar"].append(r["toPar"])
            s["hio"] += r.get("hio") or 0
            s["races"] += r.get("races") or 0
    rows = []
    for s in t.values():
        s["avgPos"] = s["posSum"] / s["posN"] if s["posN"] else None
        s["avgPar"] = sum(s["toPar"]) / len(s["toPar"]) if s["toPar"] else None
        s["pct"] = 100 * s["wins"] / s["played"] if s["played"] else 0
        rows.append(s)
    by_pos = GAME[game]["mode"] != "vincitore"
    rows.sort(key=lambda s: (-s["wins"], -s["races"],
                             (-s["podi"], s["avgPos"] if s["avgPos"] is not None else 99) if by_pos else (-s["pct"], 0),
                             -s["played"]))
    return {"matches": ms, "rows": rows, "byPos": by_pos}


def same_rank(a, b, by_pos):
    return a["wins"] == b["wins"] and a["races"] == b["races"] and (
        a["podi"] == b["podi"] and abs((a["avgPos"] or 0) - (b["avgPos"] or 0)) < 1e-9 if by_pos else a["pct"] == b["pct"])


def champions(game, season):
    st = standings(game, season)
    if not st["rows"] or (not st["byPos"] and not st["rows"][0]["wins"]):
        return []
    return [r["p"] for r in st["rows"] if same_rank(r, st["rows"][0], st["byPos"])]


def winners(m):
    return [r["p"] for r in m["results"] if r.get("pos") == 1]


def seasons_all():
    return sorted({m["season"] for m in D["matches"]}, reverse=True)


# ---------- pezzi di pagina ----------
NAV = [("index.html", "Classifiche live"), ("archivio.html", "Archivio"), ("regolamento.html", "Regolamento"),
       ("chi-siamo.html", "Chi siamo")]


def page(fname, title, desc, body, crumbs=(), banner=None):
    ban = (f'<figure class="sp-banner"><img src="img/{banner}" alt="" width="1600" height="900" decoding="async"></figure>\n' if banner else "")
    trail = "".join(f'<a href="{h}">{e(t)}</a> › ' for h, t in crumbs)
    nav = "".join(f'<a href="{h}">{t}</a>' for h, t in NAV)
    return f"""<!doctype html>
<html lang="it" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="google-adsense-account" content="ca-pub-6410464030440942">
<title>{e(title)} · UMC</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="https://umc-melagodo.com/{fname}">
<meta property="og:title" content="{e(title)} · UMC">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="https://umc-melagodo.com/og-umc.jpg">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Barlow:wght@400;500;600&display=swap">
<link rel="stylesheet" href="style.css?v=20261130b">
</head>
<body class="sp">
<header class="sp-head"><div class="wrap sp-head-in"><a class="sp-brand" href="index.html">UMC</a><nav>{nav}</nav></div></header>
<main class="wrap sp-main">
<p class="sp-crumbs"><a href="index.html">UMC</a> › {trail}<span>{e(title)}</span></p>
{ban}{body}
</main>
<footer class="sp-foot"><div class="wrap">
<p><a href="index.html">Classifiche</a> · <a href="archivio.html">Archivio</a> · <a href="regolamento.html">Regolamento</a> · <a href="chi-siamo.html">Chi siamo</a> · <a href="contatti.html">Contatti</a> · <a href="cookie.html">Privacy e cookie</a></p>
<p>Dati aggiornati al {date_it(D["updated"])}. UMC è un sito amatoriale curato da Matteo per il gruppo MELAGODO.</p>
<p>© 2026 UMC · Matteo. Tutti i diritti riservati.</p>
</div></footer>
</body>
</html>
"""


def table(head, rows, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="sp-scroll"><table class="sp-table {cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def plink(p):
    return f'<a href="giocatore-{p}.html">{e(name(p))}</a>' if p in CORE else e(name(p))


def standings_table(game, st):
    g = GAME[game]
    head = ["Pos", "Giocatore", "Partite", "Vittorie"]
    if st["byPos"]:
        head += ["Podi", "Pos. media"]
    else:
        head += ["% vittorie"]
    if game == "golf":
        head += ["Media sul par", "Hole in one"]
    if game == "gta":
        head += ["Gare vinte"]
    rows = []
    for i, r in enumerate(st["rows"]):
        row = [i + 1, plink(r["p"]), r["played"], r["wins"]]
        if st["byPos"]:
            row += [r["podi"], num(r["avgPos"]) if r["avgPos"] else "–"]
        else:
            row += [f'{round(r["pct"])}%']
        if game == "golf":
            row += [par(r["avgPar"]), r["hio"]]
        if game == "gta":
            row += [r["races"]]
        rows.append(row)
    return table(head, rows, "num") if rows else f"<p>Nessuna partita di {e(g['short'])} registrata.</p>"


def podium_text(m):
    pos = sorted([r for r in m["results"] if r.get("pos")], key=lambda r: r["pos"])
    if not pos:
        return "–"
    if GAME[m["game"]]["mode"] == "vincitore":
        return plink(pos[0]["p"])
    bits = []
    for r in pos[:3]:
        extra = ""
        if r.get("toPar") is not None:
            extra = f" ({par(r['toPar'])})"
        elif r.get("points") is not None:
            extra = f" ({r['points']} pt)"
        bits.append(f"{r['pos']}° {plink(r['p'])}{extra}")
    return ", ".join(bits)


def match_rows(ms, with_game=False):
    rows = []
    for m in ms:
        what = e(m.get("map") or m.get("list") or "")
        row = [date_it(m["date"]), f'<a href="{e(m["url"])}" rel="noopener" target="_blank">{e(m["title"])}</a>']
        if with_game:
            row.append(e(GAME[m["game"]]["short"]))
        row += [what or "–", podium_text(m)]
        rows.append(row)
    return rows


def match_table(ms, with_game=False):
    head = ["Data", "Video"] + (["Gioco"] if with_game else []) + ["Mappa o lista", "Risultato"]
    return table(head, match_rows(ms, with_game), "matches")


# ---------- pagine dei giochi ----------
def game_page(gid):
    g = GAME[gid]
    allst = standings(gid)
    ms = allst["matches"]
    years = sorted({m["season"] for m in ms}, reverse=True)
    body = [f'<h1 class="sp-h1">{e(g["name"])}</h1>']
    body += [f"<p>{e(t)}</p>" for t in GAME_TEXT.get(gid, [])]

    if not ms:
        body.append(f"<p>Per ora UMC non ha ancora un risultato di {e(g['short'])}: la classifica parte con la prima partita registrata.</p>")
        return page(f"gioco-{gid}.html", g["name"], f"{g['name']} nel gruppo MELAGODO: classifica e partite.", "\n".join(body),
                    [("archivio.html", "Archivio")], banner=f"gioco-{gid}.jpg" if (ROOT / "docs" / "img" / f"gioco-{gid}.jpg").exists() else "gioco-uno.jpg")
    first = min(m["date"] for m in ms)
    lead = allst["rows"][0] if allst["rows"] else None
    summary = (f"UMC ha registrato {plural(len(ms), 'partita', 'partite')} di {e(g['short'])} in "
               f"{plural(len(years), 'stagione', 'stagioni')}, dalla prima del {date_it(first)} all'ultima del "
               f"{date_it(max(m['date'] for m in ms))}.")
    if lead:
        summary += (f" Nella classifica di sempre comanda {plink(lead['p'])} con "
                    f"{plural(lead['wins'], 'vittoria', 'vittorie')} su {lead['played']} partite giocate.")
    body.append(f"<p>{summary}</p>")

    # albo d'oro
    rows = []
    for y in years:
        ch = champions(gid, y)
        st = standings(gid, y)
        top = st["rows"][0] if st["rows"] else None
        who = list_it([plink(p) for p in ch]) if ch else "nessun campione del gruppo"
        rows.append([f'<a href="stagione-{y}.html">{y}</a>' + (" (in corso)" if y == CUR else ""), who,
                     (plural(top["wins"], "vittoria", "vittorie") + ("" if top["wins"] or not ch else " (decide la posizione media)")) if top else "–", len(st["matches"])])
    body.append('<h2>Albo d\'oro</h2><p>Il campione di ogni stagione è chi vince più partite nell\'anno; le regole per gli spareggi sono nel <a href="regolamento.html">regolamento</a>.</p>')
    body.append(table(["Stagione", "Campione", "Vittorie del campione", "Partite"], rows))

    body.append("<h2>Classifica di sempre</h2>")
    body.append(standings_table(gid, allst))

    if gid == "golf":
        body.append(golf_extras(ms))

    for y in years:
        st = standings(gid, y)
        body.append(f'<h2 id="s{y}">Stagione {y}{" (in corso)" if y == CUR else ""}</h2>')
        body.append(f"<p>{season_game_sentence(gid, y, st)}</p>")
        body.append(standings_table(gid, st))
        body.append(f"<h3>Le partite del {y}</h3>")
        body.append(match_table(st["matches"]))
    desc = f"{g['name']} nel gruppo MELAGODO: albo d'oro, classifica di sempre e tutte le partite stagione per stagione."
    return page(f"gioco-{gid}.html", g["name"], desc, "\n".join(body), [("archivio.html", "Archivio")], banner="hero-golf.jpg" if gid == "golf" else (f"gioco-{gid}.jpg" if (ROOT / "docs" / "img" / f"gioco-{gid}.jpg").exists() else "gioco-uno.jpg"))


def golf_extras(ms):
    best, hio, margin = None, None, None
    for m in sorted(ms, key=lambda m: m["date"]):
        for r in m["results"]:
            if guest(r["p"]):
                continue
            if r.get("toPar") is not None and (not best or r["toPar"] < best[0]["toPar"]):
                best = (r, m)
            if r.get("hio") and (not hio or r["hio"] > hio[0]["hio"]):
                hio = (r, m)
        if not m.get("format"):
            w = [r for r in m["results"] if r.get("pos") == 1]
            s = [r for r in m["results"] if r.get("pos") == 2]
            if len(w) == 1 and s and w[0].get("strokes") and s[0].get("strokes") and not guest(w[0]["p"]):
                d = s[0]["strokes"] - w[0]["strokes"]
                if not margin or d > margin[0]:
                    margin = (d, m, w[0], s[0])
    maps = {}
    for m in ms:
        if m.get("map"):
            maps[m["map"]] = maps.get(m["map"], 0) + 1
    out = ["<h2>Record e curiosità</h2><ul>"]
    if best:
        r, m = best
        out.append(f"<li>Il miglior giro di sempre è di {plink(r['p'])}: {r['strokes']} colpi su {e(m['map'])} (par {m['par']}), cioè {par(r['toPar'])}, il {date_it(m['date'])}.</li>")
    if hio:
        r, m = hio
        out.append(f"<li>Il maggior numero di hole in one in una sola partita è {r['hio']}, firmato da {plink(r['p'])} su {e(m.get('map') or 'una mappa della community')} ({date_it(m['date'])}).</li>")
    if margin:
        d, m, w, s = margin
        out.append(f"<li>La vittoria col distacco più ampio: {plink(w['p'])} ha chiuso con {d} colpi di vantaggio su {plink(s['p'])} su {e(m.get('map') or '')} ({date_it(m['date'])}).</li>")
    if maps:
        top = sorted(maps.items(), key=lambda kv: -kv[1])[:5]
        out.append("<li>Le mappe giocate più spesso: " + ", ".join(f"{e(k)} ({v})" for k, v in top) + f". In totale le mappe diverse sono {len(maps)}.</li>")
    out.append("</ul>")
    return "".join(out)


def season_game_sentence(gid, y, st):
    g = GAME[gid]
    n = len(st["matches"])
    ch = champions(gid, y)
    rows = st["rows"]
    if not rows:
        return f"Nessuna partita di {e(g['short'])} nel {y}."
    verb = "è in testa" if y == CUR else ("è campione" if len(ch) == 1 else "sono campioni a pari merito")
    if not ch:
        return f"Nel {y} UMC ha registrato {plural(n, 'partita', 'partite')} di {e(g['short'])}, ma nessun membro del gruppo ha vinto."
    who = list_it([plink(p) for p in ch])
    top = rows[0]
    s = (f"Nel {y} UMC ha registrato {plural(n, 'partita', 'partite')} di {e(g['short'])}. {who} {verb} "
         f"con {plural(top['wins'], 'vittoria', 'vittorie')}")
    if st["byPos"] and top["played"]:
        s += f" e {plural(top['podi'], 'podio', 'podi')} in {top['played']} partite"
    s += "."
    if len(rows) > 1 and len(ch) == 1:
        sec = rows[1]
        s += f" Al secondo posto {plink(sec['p'])} con {plural(sec['wins'], 'vittoria', 'vittorie')}."
    if gid == "golf":
        bp = [r for r in rows if r["avgPar"] is not None and r["played"] >= 3]
        if bp:
            b = min(bp, key=lambda r: r["avgPar"])
            s += f" La media migliore rispetto al par (con almeno tre partite) è di {plink(b['p'])}: {par(b['avgPar'])} colpi a partita."
    return s


# ---------- pagine delle stagioni ----------
def season_page(y):
    ms = sorted([m for m in D["matches"] if m["season"] == y], key=lambda m: m["date"], reverse=True)
    games = [g for g in D["games"] if any(m["game"] == g["id"] for m in ms)]
    title = f"Stagione {y}"
    body = [f'<h1 class="sp-h1">{title}{" (in corso)" if y == CUR else ""}</h1>']
    intro = (f"Nel {y} UMC conta {plural(len(ms), 'partita', 'partite')} "
             f"in {plural(len(games), 'gioco', 'giochi')}: " +
             ", ".join(f'{plural(sum(1 for m in ms if m["game"] == g["id"]), "partita", "partite")} di <a href="gioco-{g["id"]}.html">{e(g["short"])}</a>' for g in games) + ".")
    if y == CUR:
        intro += " La stagione è ancora in corso: le classifiche si aggiornano da sole quando esce un nuovo video."
    body.append(f"<p>{intro}</p>")

    # vincitori della stagione su tutti i giochi
    tally = {}
    for m in ms:
        for p in winners(m):
            if not guest(p):
                tally[p] = tally.get(p, 0) + 1
    if tally:
        best = sorted(tally.items(), key=lambda kv: -kv[1])
        body.append("<p>Contando tutti i giochi insieme, le vittorie dell'anno sono: " +
                    ", ".join(f"{plink(p)} {n}" for p, n in best) + ".</p>")
    months = {}
    for m in ms:
        months[int(m["date"][5:7])] = months.get(int(m["date"][5:7]), 0) + 1
    if len(months) > 1:
        mm = max(months.items(), key=lambda kv: kv[1])
        body.append(f"<p>Il mese con più partite è stato {MESI[mm[0] - 1]}, con {plural(mm[1], 'video', 'video')}.</p>")

    for g in games:
        st = standings(g["id"], y)
        body.append(f'<h2>{e(g["name"])}</h2><p>{season_game_sentence(g["id"], y, st)}</p>')
        body.append(standings_table(g["id"], st))
    body.append(f"<h2>Tutte le partite del {y}</h2>")
    body.append(match_table(ms, with_game=True))
    others = [s for s in seasons_all() if s != y]
    body.append("<p>Altre stagioni: " + " · ".join(f'<a href="stagione-{s}.html">{s}</a>' for s in others) + "</p>")
    desc = f"La stagione {y} del United Melagodo Championship: campioni, classifiche e tutte le partite dell'anno."
    return page(f"stagione-{y}.html", title, desc, "\n".join(body), [("archivio.html", "Archivio")], banner="pagina-stagioni.jpg")


# ---------- pagine dei giocatori ----------
def player_page(p):
    pl = D["players"][p]
    nm = name(p)
    ms = sorted([m for m in D["matches"] if any(r["p"] == p for r in m["results"])], key=lambda m: m["date"], reverse=True)
    alias = [a.strip() for a in CLEAN.sub("", pl["alias"]).split(",") if a.strip()]
    chans = [c.strip() for c in pl["channels"].split(",") if c.strip()]
    body = [f'<h1 class="sp-h1">{e(nm)}</h1>']
    intro = f"{e(nm)} è uno dei sette membri del gruppo MELAGODO."
    if chans:
        intro += f" Su YouTube pubblica sui canali {list_it([e(c) for c in chans])}."
    if alias:
        intro += f" Nei giochi e sui tabelloni compare anche come {list_it([e(a) for a in alias])}."
    body.append(f"<p>{intro}</p>")

    wins = sum(1 for m in ms if p in winners(m))
    podi = sum(1 for m in ms for r in m["results"] if r["p"] == p and r.get("pos") and r["pos"] <= 3)
    first, last = (min(m["date"] for m in ms), max(m["date"] for m in ms)) if ms else (None, None)
    if ms:
        body.append(f"<p>UMC ha contato {plural(len(ms), 'partita', 'partite')} con {e(nm)} in campo, dal {date_it(first)} al {date_it(last)}: "
                    f"{plural(wins, 'vittoria', 'vittorie')} ({round(100 * wins / len(ms))}%) e {plural(podi, 'podio', 'podi')} nei giochi con la classifica completa.</p>")

    titles = []
    for g in D["games"]:
        for y in g["seasons"]:
            if p in champions(g["id"], y):
                titles.append((y, g))
    if titles:
        done = [f'{e(g["short"])} {y}' for y, g in sorted(titles, key=lambda t: t[0]) if y != CUR]
        live = [e(g["short"]) for y, g in titles if y == CUR]
        txt = ""
        if done:
            txt += f"Titoli vinti: {list_it(done)}. "
        if live:
            txt += f"Nella stagione {CUR} in corso è in testa in {list_it(live)}."
        body.append(f"<p>{txt.strip()}</p>")

    # tabella per gioco e stagione
    rows = []
    for g in D["games"]:
        for y in sorted({m["season"] for m in ms if m["game"] == g["id"]}, reverse=True):
            st = standings(g["id"], y)
            idx = next((i for i, r in enumerate(st["rows"]) if r["p"] == p), None)
            if idx is None:
                continue
            r = st["rows"][idx]
            extra = []
            if r["avgPar"] is not None:
                extra.append(f"media {par(r['avgPar'])}")
            if r["hio"]:
                extra.append(plural(r["hio"], "hole in one", "hole in one"))
            if r["races"]:
                extra.append(plural(r["races"], "gara vinta", "gare vinte"))
            rows.append([f'<a href="gioco-{g["id"]}.html">{e(g["short"])}</a>', f'<a href="stagione-{y}.html">{y}</a>',
                         f"{idx + 1}° di {len(st['rows'])}", r["played"], r["wins"],
                         r["podi"] if st["byPos"] else "–", ", ".join(extra) or "–"])
    if rows:
        body.append("<h2>Stagione per stagione</h2>")
        body.append(table(["Gioco", "Stagione", "Posizione", "Partite", "Vittorie", "Podi", "Note"], rows))

    # momenti migliori
    golf = [(m, r) for m in ms if m["game"] == "golf" for r in m["results"] if r["p"] == p]
    hl = []
    bp = [(m, r) for m, r in golf if r.get("toPar") is not None]
    if bp:
        m, r = min(bp, key=lambda t: t[1]["toPar"])
        hl.append(f"Miglior giro a golf: {r['strokes']} colpi su {e(m['map'])} (par {m['par']}), {par(r['toPar'])}, il {date_it(m['date'])}.")
    hh = [(m, r) for m, r in golf if r.get("hio")]
    if hh:
        m, r = max(hh, key=lambda t: t[1]["hio"])
        tot = sum(r["hio"] for _, r in hh)
        hl.append(f"Hole in one in carriera: {tot}; il massimo in una partita è {r['hio']} ({e(m.get('map') or '')}, {date_it(m['date'])}).")
    streak = best_streak(p)
    if streak and streak[0] >= 2:
        hl.append(f"Serie più lunga di vittorie di fila a golf: {streak[0]}, dal {date_it(streak[1])} al {date_it(streak[2])}.")
    gta = [r for m in ms if m["game"] == "gta" for r in m["results"] if r["p"] == p]
    if gta:
        hl.append(f"Sdrogo Corse: {plural(len(gta), 'lista giocata', 'liste giocate')}, {plural(sum(1 for r in gta if r.get('pos') == 1), 'lista vinta', 'liste vinte')} e {plural(sum(r.get('races') or 0 for r in gta), 'singola gara vinta', 'singole gare vinte')}.")
    if hl:
        body.append("<h2>Momenti migliori</h2><ul>" + "".join(f"<li>{h}</li>" for h in hl) + "</ul>")

    # testa a testa
    h2h = []
    for q in CORE:
        if q == p:
            continue
        a = b = 0
        for m in ms:
            rp = next((r for r in m["results"] if r["p"] == p), None)
            rq = next((r for r in m["results"] if r["p"] == q), None)
            if not rp or not rq or GAME[m["game"]]["mode"] == "vincitore" or rp.get("pos") is None or rq.get("pos") is None:
                continue
            if rp["pos"] < rq["pos"]:
                a += 1
            elif rq["pos"] < rp["pos"]:
                b += 1
        if a + b:
            h2h.append([plink(q), a + b, a, b, f"{round(100 * a / (a + b))}%"])
    if h2h:
        body.append(f"<h2>Testa a testa</h2><p>Quante volte {e(nm)} ha chiuso davanti o dietro agli altri membri del gruppo nelle partite con la classifica completa (golf, Super Battle Golf e Sdrogo Corse).</p>")
        body.append(table(["Contro", "Partite insieme", "Davanti", "Dietro", "% davanti"], sorted(h2h, key=lambda r: -r[1])))

    if ms:
        body.append("<h2>Ultime partite</h2>")
        rows = []
        for m in ms[:15]:
            r = next(r for r in m["results"] if r["p"] == p)
            res = f"{r['pos']}°" if r.get("pos") else "non vincitore"
            if r.get("toPar") is not None:
                res += f" ({par(r['toPar'])})"
            rows.append([date_it(m["date"]), e(GAME[m["game"]]["short"]),
                         f'<a href="{e(m["url"])}" rel="noopener" target="_blank">{e(m["title"])}</a>', res])
        body.append(table(["Data", "Gioco", "Video", "Risultato"], rows))
    others = [q for q in CORE if q != p]
    body.append("<p>Gli altri giocatori: " + " · ".join(plink(q) for q in others) + "</p>")
    desc = f"{nm} nel United Melagodo Championship: titoli, statistiche per gioco e stagione, record e testa a testa con il gruppo MELAGODO."
    return page(f"giocatore-{p}.html", nm, desc, "\n".join(body), [("archivio.html", "Archivio")], banner="banner-trofeo.jpg")


def best_streak(p):
    golf = sorted([m for m in D["matches"] if m["game"] == "golf"], key=lambda m: m["date"])
    best, cur, start = None, 0, None
    for m in golf:
        r = next((x for x in m["results"] if x["p"] == p), None)
        if not r:
            continue
        if r.get("pos") == 1:
            if not cur:
                start = m["date"]
            cur += 1
            if not best or cur > best[0]:
                best = (cur, start, m["date"])
        else:
            cur = 0
    return best


# ---------- archivio ----------
def archive_page():
    body = ['<h1 class="sp-h1">Archivio UMC</h1>',
            "<p>Qui trovi tutto lo storico del United Melagodo Championship in pagine da leggere con calma: una pagina per ogni gioco, una per ogni stagione e una per ogni giocatore. Le classifiche aggiornate in tempo reale e i pronostici sono nella <a href=\"index.html\">pagina principale</a>.</p>",
            f"<p>In tutto sono registrate {plural(len(D['matches']), 'partita', 'partite')} lette dai tabelloni finali dei video, in {len(D['games'])} giochi e {len(seasons_all())} anni diversi, dal {date_it(min(m['date'] for m in D['matches']))} a oggi.</p>",
            "<h2>Giochi</h2><ul>"]
    for g in D["games"]:
        n = sum(1 for m in D["matches"] if m["game"] == g["id"])
        body.append(f'<li><a href="gioco-{g["id"]}.html">{e(g["name"])}</a>: {plural(n, "partita", "partite")}, {plural(len(g["seasons"]), "stagione", "stagioni")}.</li>')
    body.append("</ul><h2>Stagioni</h2><ul>")
    for y in seasons_all():
        ms = [m for m in D["matches"] if m["season"] == y]
        champs = []
        for g in D["games"]:
            ch = champions(g["id"], y)
            if ch:
                champs.append(f'{e(g["short"])}: {list_it([e(name(p)) for p in ch])}')
        body.append(f'<li><a href="stagione-{y}.html">Stagione {y}</a>{" (in corso)" if y == CUR else ""}: {plural(len(ms), "partita", "partite")}' + (f" · {'; '.join(champs)}" if champs else "") + ".</li>")
    body.append("</ul><h2>Giocatori</h2><ul>")
    for p in CORE:
        n = sum(1 for m in D["matches"] if any(r["p"] == p for r in m["results"]))
        w = sum(1 for m in D["matches"] if p in winners(m))
        body.append(f"<li>{plink(p)}: {plural(n, 'partita', 'partite')}, {plural(w, 'vittoria', 'vittorie')}.</li>")
    body.append("</ul><h2>Da leggere</h2><ul><li><a href=\"regolamento.html\">Regolamento</a>: come si leggono i risultati e come si decide il campione.</li><li><a href=\"chi-siamo.html\">Chi siamo</a>: il gruppo MELAGODO e la storia del sito.</li></ul>")
    return page("archivio.html", "Archivio", "Tutto lo storico del United Melagodo Championship: giochi, stagioni e giocatori del gruppo MELAGODO.", "\n".join(body), banner="pagina-archivio.jpg")


# ---------- pagine scritte a mano ----------
def about_page():
    members = list_it([plink(p) for p in CORE])
    first = date_it(min(m["date"] for m in D["matches"]))
    body = f"""<h1 class="sp-h1">Chi siamo</h1>
<p>UMC, United Melagodo Championship, è il campionato non ufficiale dei video di gruppo di MELAGODO: sette amici che da anni giocano insieme davanti alla telecamera e pubblicano le partite sui loro canali YouTube. I sette sono {members}.</p>
<p>Chi segue il gruppo lo sa: ogni golfatina, ogni lista di Sdrogo Corse, ogni partita a UNO finisce con qualcuno che rivendica di essere il più forte. Fino a oggi però nessuno teneva il conto. I risultati restavano sparsi in centinaia di video, su canali diversi, a volte nascosti in un tabellone che compare per due secondi alla fine. UMC nasce per mettere in fila quei risultati e trasformarli in un vero campionato, con stagioni, classifiche, albo d'oro e record.</p>
<h2>Come lavoriamo</h2>
<p>Ogni video di gruppo diventa una partita. Guardiamo il tabellone finale, segniamo chi ha giocato e in che posizione è arrivato, e per il golf anche i colpi, il risultato rispetto al par e gli hole in one. Le partite sono divise per gioco e per anno: l'anno di pubblicazione del video è la stagione. Alla fine di ogni stagione chi ha vinto più partite è campione.</p>
<p>Lo storico parte dal {first} e oggi conta {plural(len(D["matches"]), "partita", "partite")}. Quando un tabellone non si legge (inquadratura tagliata, classifica commentata solo a voce, video non più disponibile) la partita non viene contata e il video finisce in un elenco a parte, invece di inventare un risultato. Tutti i dettagli sono nel <a href="regolamento.html">regolamento</a>.</p>
<p>Il sito si aggiorna da solo: più volte al giorno controlla i canali del gruppo, trova i video nuovi e li aggiunge appena il risultato è disponibile.</p>
<h2>Cosa trovi sul sito</h2>
<ul>
<li><a href="index.html#classifiche">Classifiche</a> di ogni gioco e di ogni stagione, aggiornate a ogni video.</li>
<li>Una pagina per ogni giocatore, con titoli, statistiche e confronti diretti: per esempio <a href="giocatore-{CORE[0]}.html">{e(name(CORE[0]))}</a>.</li>
<li>Le pagine dei giochi: <a href="gioco-golf.html">Golf With Your Friends</a>, <a href="gioco-sbg.html">Super Battle Golf</a>, <a href="gioco-uno.html">UNO</a>, <a href="gioco-gta.html">Sdrogo Corse in GTA V</a> e <a href="gioco-cheaters.html">Cheater's Table</a>.</li>
<li>Le <a href="archivio.html">stagioni</a> dal 2016 a oggi, con campioni e partite di ogni anno.</li>
<li>I <a href="index.html#pronostici">pronostici</a>: i fan possono registrarsi e scommettere gettoni virtuali su chi vincerà il prossimo video. I gettoni sono gratuiti e non hanno alcun valore in denaro.</li>
</ul>
<h2>Chi cura il sito</h2>
<p>UMC è un progetto amatoriale curato da Matteo, fan del gruppo, per la community di MELAGODO. Il sito non è collegato agli sviluppatori dei giochi citati. I nomi dei giochi appartengono ai rispettivi proprietari e i video restano dei canali che li hanno pubblicati: UMC rimanda sempre al video originale su YouTube.</p>
<p>Hai trovato un risultato sbagliato o un video che manca? Scrivici: trovi come nella pagina <a href="contatti.html">contatti</a>.</p>"""
    return page("chi-siamo.html", "Chi siamo", "Cos'è il United Melagodo Championship, chi sono i sette del gruppo MELAGODO e come vengono raccolti i risultati.", body, banner="pagina-chi-siamo.jpg")


def rules_page():
    n_unread = len(D["unreadable"])
    body = f"""<h1 class="sp-h1">Regolamento</h1>
<p>Queste sono le regole con cui UMC trasforma i video del gruppo MELAGODO in classifiche. Sono pensate per essere semplici e verificabili: chiunque può aprire il video e controllare il risultato sul tabellone finale.</p>
<h2>1. Cosa conta come partita</h2>
<ul>
<li>Ogni video di gruppo pubblicato su uno dei canali dei sette è una partita. Se lo stesso video esce su due canali (per esempio i punti di vista di due giocatori), viene contato una volta sola.</li>
<li>Serve che giochino almeno due membri del gruppo. I video in cui c'è un solo membro con amici esterni non contano.</li>
<li>La stagione è l'anno di pubblicazione del video: un video uscito il 31 dicembre vale per quell'anno, uno uscito il 1° gennaio per l'anno nuovo.</li>
<li>I giochi contati oggi sono cinque: <a href="gioco-golf.html">Golf With Your Friends</a>, <a href="gioco-sbg.html">Super Battle Golf</a>, <a href="gioco-uno.html">UNO</a>, le <a href="gioco-gta.html">Sdrogo Corse in GTA V</a> e <a href="gioco-cheaters.html">Cheater's Table</a>. Altri giochi (come Trackmania) potranno arrivare più avanti.</li>
</ul>
<h2>2. Come si legge il risultato</h2>
<ul>
<li><strong>Golf With Your Friends</strong>: conta la classifica del tabellone finale. Per ogni giocatore registriamo posizione, colpi totali, risultato rispetto al par del percorso e hole in one. Sotto il par è meglio: −5 vuol dire cinque colpi in meno del previsto.</li>
<li><strong>Super Battle Golf</strong>: conta la classifica finale a punti, con il punteggio di ciascuno.</li>
<li><strong>Sdrogo Corse</strong>: ogni video è una lista di gare. Conta la classifica a punti alla fine della lista; registriamo anche quante singole gare ha vinto ciascuno (una gara vinta vale 15 punti nel gioco). Le corse contano dal 2016 in poi.</li>
<li><strong>UNO</strong>: il gioco mostra con chiarezza solo il vincitore, quindi conta solo chi vince il video.</li>
<li><strong>Cheater's Table</strong> (nei titoli a volte "UNO mafioso"): è un gioco diverso da UNO e ha una classifica sua; come per UNO conta solo il vincitore.</li>
<li>Se il tabellone finale non è leggibile, la partita non viene contata. Oggi i video in questa situazione sono {n_unread}: restano in un elenco separato e vengono recuperati se qualcuno manda uno screenshot del risultato.</li>
</ul>
<h2>3. Vittorie, podi e classifiche</h2>
<ul>
<li>Il primo classificato di una partita ottiene una vittoria; i primi tre ottengono un podio.</li>
<li>Se due giocatori chiudono primi a pari merito, la vittoria vale per entrambi.</li>
<li>La classifica di una stagione è ordinata per numero di vittorie. A parità di vittorie contano, nell'ordine: le singole gare vinte (solo Sdrogo Corse), i podi, la posizione media. Per UNO, dove non ci sono podi, a parità di vittorie conta la percentuale di vittorie sulle partite giocate.</li>
<li>Chi ha più vittorie alla fine dell'anno è campione della stagione. Se due giocatori restano pari anche dopo gli spareggi, sono campioni entrambi.</li>
<li>Per UNO, se nell'intera stagione vince solo un ospite, quella stagione non ha un campione del gruppo.</li>
</ul>
<h2>4. Ospiti</h2>
<p>Capita spesso che nei video giochino amici esterni al gruppo. Gli ospiti compaiono nei risultati di ogni partita, ma non entrano nelle classifiche, nei record e nei pronostici. Se un ospite vince una partita, nessuno dei sette ottiene la vittoria per quel video, ma le posizioni degli altri restano valide.</p>
<h2>5. Pronostici</h2>
<p>I fan registrati possono pronosticare chi vincerà il prossimo video di golf, Sdrogo Corse e UNO, e per golf e Sdrogo Corse anche il podio esatto. Si gioca con gettoni virtuali gratuiti: non si comprano, non si vendono e non valgono soldi.</p>
<ul>
<li>Valgono le puntate fatte prima dell'uscita del video su YouTube; quelle fatte dopo passano al video successivo dello stesso gioco.</li>
<li>Tutte le puntate su una domanda formano un unico piatto, che va diviso tra chi indovina in proporzione a quanto ha puntato. Se nessuno indovina, i gettoni tornano a tutti.</li>
<li>Se il risultato non è leggibile entro sette giorni, le puntate vengono rimborsate.</li>
<li>C'è anche il pronostico sul campione della stagione, che si paga il 1° gennaio con la classifica finale.</li>
</ul>
<h2>6. Correzioni</h2>
<p>Se un risultato è sbagliato, lo correggiamo e le classifiche si ricalcolano da sole. Per segnalare un errore usa la pagina <a href="contatti.html">contatti</a>.</p>"""
    return page("regolamento.html", "Regolamento", "Le regole del United Melagodo Championship: cosa conta come partita, come si leggono i risultati, come si decide il campione.", body, banner="pagina-regolamento.jpg")


def contacts_page():
    body = """<h1 class="sp-h1">Contatti</h1>
<p>UMC è curato da Matteo per il gruppo MELAGODO. Per qualsiasi domanda puoi scriverci nei canali del gruppo: nei commenti dei video, o nei social dei sette.</p>
<h2>Per cosa contattarci</h2>
<ul>
<li><strong>Un risultato sbagliato</strong>: indicaci il video (il link YouTube basta) e cosa non torna. Se hai uno screenshot del tabellone finale, ancora meglio.</li>
<li><strong>Un video che manca</strong>: mandaci il link. Lo aggiungiamo se rispetta il <a href="regolamento.html">regolamento</a>.</li>
<li><strong>Il tuo account fan</strong>: per cambiare nome utente o cancellare l'account con i tuoi dati (nome utente, email, gettoni e pronostici).</li>
<li><strong>Privacy e cookie</strong>: le informazioni sono nella pagina <a href="cookie.html">privacy e cookie</a>.</li>
</ul>
<p>Rispondiamo appena possibile. Ricorda che è un progetto amatoriale fatto nel tempo libero.</p>"""
    return page("contatti.html", "Contatti", "Come contattare il United Melagodo Championship per segnalare un risultato, un video mancante o per il tuo account.", body, banner="pagina-contatti.jpg")


def main():
    out = {"archivio.html": archive_page(), "chi-siamo.html": about_page(), "regolamento.html": rules_page(), "contatti.html": contacts_page()}
    for g in D["games"]:
        out[f"gioco-{g['id']}.html"] = game_page(g["id"])
    for y in seasons_all():
        out[f"stagione-{y}.html"] = season_page(y)
    for p in CORE:
        out[f"giocatore-{p}.html"] = player_page(p)
    # pagine vecchie non più generate (es. stagione sparita)
    for f in DOCS.glob("*.html"):
        if re.match(r"(gioco|stagione|giocatore)-", f.name) and f.name not in out:
            f.unlink()
    for fname, text in out.items():
        f = DOCS / fname
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
    first = ["archivio.html", "chi-siamo.html", "regolamento.html", "contatti.html"]
    urls = [""] + first + ["cookie.html"] + sorted(k for k in out if k not in first)
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
          "".join(f"  <url><loc>https://umc-melagodo.com/{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    (DOCS / "sitemap.xml").write_text(sm, encoding="utf-8")
    print(f"{len(out)} pagine generate, sitemap con {len(urls)} indirizzi")
    bust_cache()


def bust_cache():
    """Mette in ogni pagina ?v=<impronta del file> per js e css: quando un file cambia, il browser
    scarica subito quello nuovo invece di tenere la copia vecchia in cache (es. data.js)."""
    import hashlib
    ver = {}
    for f in list(DOCS.glob("*.js")) + list(DOCS.glob("*.css")):
        ver[f.name] = hashlib.sha1(f.read_bytes()).hexdigest()[:10]
    rx = re.compile(r'((?:src|href)=")([A-Za-z0-9_.-]+\.(?:js|css))(?:\?v=[^"]*)?(")')
    for f in DOCS.glob("*.html"):
        old = f.read_text(encoding="utf-8")
        new = rx.sub(lambda m: m.group(1) + m.group(2) + (f"?v={ver[m.group(2)]}" if m.group(2) in ver else "") + m.group(3), old)
        if new != old:
            f.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
