#!/usr/bin/env python3
"""A game on the phone, without paying for advertising: is it worth it, how to earn, what to do and when, where to show it for free.

  mobile.py --launch-dir launch show [--md FILE]            the whole picture of this game
  mobile.py --launch-dir launch set kind=port money=pagamento price=2.99 release=2028-02-01 account=old
  mobile.py market                                          genres: how often a small studio gets found
  mobile.py compare --ideas ideas.json                      phone ideas side by side: [{"name", "category", "money", "price"}]
  mobile.py near "idle bell" [--downloads]                  games already on the phone (Apple's official search)

Two different questions, two different sources (data/mobile_model.json, built by mobile_base.py):
  kind=new    a game born for the phone: chances from a random sample of Google Play, with a model tested on studios it never saw
  kind=port   a Steam game brought to the phone: what happened to real Steam games of the same size, by the same studio

Downloads are Google's own count. Money is an estimate built in the open: every factor is in data/mobile_rules.json with its basis.
The state of the game is in launch/mobile.json; places already contacted stay in launch/percorso.json with the others.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.parse

import forecast as fc
import mobile_base as mb
from common import http_get, load_json, write_json

HERE = os.path.dirname(os.path.abspath(__file__))
RULES, PLACES = os.path.join(HERE, "data", "mobile_rules.json"), os.path.join(HERE, "data", "mobile_places.json")
GENRES = dict(GAME_ACTION="Azione", GAME_ADVENTURE="Avventura", GAME_ARCADE="Arcade", GAME_BOARD="Da tavolo", GAME_CARD="Carte", GAME_CASINO="Casinò", GAME_CASUAL="Casual", GAME_EDUCATIONAL="Educativi", GAME_MUSIC="Musica",
              GAME_PUZZLE="Rompicapo", GAME_RACING="Corse", GAME_ROLE_PLAYING="Giochi di ruolo", GAME_SIMULATION="Simulazione", GAME_SPORTS="Sport", GAME_STRATEGY="Strategia", GAME_TRIVIA="Quiz", GAME_WORD="Parole")
FROM_TAGS = (("GAME_SIMULATION", ("idler", "clicker", "incremental", "simulation", "management", "farming sim", "life sim", "building", "economy", "automation")), ("GAME_CARD", ("card game", "card battler", "deckbuilding", "solitaire")),
             ("GAME_PUZZLE", ("puzzle", "logic", "hidden object", "match 3", "sokoban")), ("GAME_ROLE_PLAYING", ("rpg", "jrpg", "roguelike", "dungeon crawler")), ("GAME_STRATEGY", ("strategy", "tower defense", "turn-based strategy", "city builder", "rts")),
             ("GAME_WORD", ("word game", "typing")), ("GAME_BOARD", ("board game", "tabletop", "chess")), ("GAME_RACING", ("racing", "driving")), ("GAME_SPORTS", ("sports", "football (soccer)", "golf")), ("GAME_MUSIC", ("rhythm", "music")),
             ("GAME_ADVENTURE", ("adventure", "visual novel", "point & click", "interactive fiction", "exploration", "horror")), ("GAME_ACTION", ("action", "shooter", "platformer", "survival")), ("GAME_ARCADE", ("arcade", "score attack")), ("GAME_CASUAL", ("casual", "cozy", "relaxing")))
MONEY = dict(pagamento="A pagamento", pubblicita="Gratis con pubblicità", acquisti="Gratis, poi sblocco unico")
KINDS, ACCOUNTS = ("port", "new", "no"), ("old", "new", "org", "unknown")
PLATFORMS = ("android", "ios")
WHEN = dict(prova="Per provarlo prima", editore="Editori", evento="Eventi", prima="Prima dell'uscita", uscita="Il giorno dell'uscita", dopo="Dopo l'uscita")
VAGUE = {"casual", "indie", "singleplayer", "2d", "3d", "adventure", "action", "simulation", "strategy", "colorful", "cute", "funny", "relaxing", "atmospheric", "family friendly", "early access", "free to play", "great soundtrack", "multiplayer", "pixel graphics", "first-person", "story rich"}
YEAR = 365
WORTH = 1000                                                                # dollars: under this, half of the games did not pay for the work
FIELDS = ("kind", "category", "money", "price", "account", "release", "apps", "steam_reviews", "platforms", "fit", "done", "web")
ITALIAN = ("mob:tuttoandroid", "mob:multiplayer_it", "mob:svilupparty", "mob:first_playable")


def day(x) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(x)[:10]) if x else None
    except ValueError:
        return None


# ---------------------------------------------------------------- the game
def clean(d) -> tuple[dict, list[str]]:
    """The fields that make sense, and the names of those that do not."""
    d, out, bad = d if isinstance(d, dict) else {}, {}, []
    num = lambda v, a, b: isinstance(v, (int, float)) and not isinstance(v, bool) and a <= v <= b  # noqa: E731
    ok = dict(kind=lambda v: v in KINDS, category=lambda v: v in GENRES, money=lambda v: v in MONEY, price=lambda v: num(v, .49, 99.99), account=lambda v: v in ACCOUNTS, release=lambda v: bool(day(v)), apps=lambda v: num(v, 0, 500), steam_reviews=lambda v: num(v, 0, 1e7),
              platforms=lambda v: isinstance(v, list) and bool(v) and all(x in PLATFORMS for x in v), fit=lambda v: isinstance(v, dict) and all(isinstance(x, bool) for x in v.values()), done=lambda v: isinstance(v, dict) and all(day(x) for x in v.values()), web=lambda v: isinstance(v, bool))
    for k, v in d.items():
        if k in ok and v is not None:
            if ok[k](v):
                out[k] = v
            else:
                bad.append(k)
    return out, bad


def category_of(tags: list[str]) -> str:
    low = [str(t).lower() for t in tags or []]
    best = min(((low.index(w), n) for n, (_, ws) in enumerate(FROM_TAGS) for w in ws if w in low), default=None)
    return FROM_TAGS[best[1]][0] if best else "GAME_CASUAL"


def phone_price(steam: float | None, m: dict) -> float:
    """What Steam games ask on the phone, compared with their Steam price: the usual ratio, on a price that exists."""
    r = sorted(x["price"] / x["steam_price"] for x in m["ports"] if not x["free"])
    want = (steam or 5) * (r[len(r) // 2] if r else .5)
    return min((.99, 1.99, 2.99, 3.99, 4.99, 5.99, 6.99, 7.99, 9.99, 12.99, 14.99), key=lambda p: abs(p - want))


# ---------------------------------------------------------------- what happened to others
def usual(rows: list[dict], today: dt.date) -> list[dict]:
    """Phone versions that came out with Steam or after it, at least six months ago."""
    old = (today - dt.timedelta(days=180)).isoformat()
    return [r for r in rows if r["gap"] >= -30 and "2018" <= r["released"] <= old]


def band(rows: list[dict], reviews: float, free: bool, least: int = 25) -> tuple[list[dict], tuple[float, float]] | None:
    """The games closest in size on Steam: the range widens until there are enough."""
    mine, w = [r for r in rows if r["free"] == free], 2.0
    if len(mine) < least:
        return None
    while True:
        lo, hi = max(0.0, reviews / w), max(20.0, reviews * w)
        got = [r for r in mine if lo <= r["reviews"] <= hi]
        if len(got) >= least or w > 1e4:
            return got, (lo, hi)
        w *= 1.3


def like(rows: list[dict], tags: list[str], reviews: float | None = None, top: int = 8) -> list[dict]:
    """Steam games on the phone that share the tags that say something. The poor results stay in the list."""
    one = lambda t: "idler" if str(t).lower() in ("incremental", "clicker", "idler") else str(t).lower()  # noqa: E731
    mine: dict = {}
    for n, t in enumerate(tags or []):                                     # the first tags say what the game is
        mine.setdefault(one(t), (3.0 if n == 0 else 2.0 if n == 1 else 1.0) * (.25 if one(t) in VAGUE else 1))
    score = lambda r: sum(mine.get(t, 0) for t in {one(t) for t in r["tags"]})  # noqa: E731
    got = sorted(((score(r), r) for r in rows), key=lambda x: (-x[0], abs((x[1]["reviews"] or 0) - (reviews or 50))))
    return [dict({k: r[k] for k in ("name", "reviews", "downloads", "price", "free", "released", "package")}, url=f"https://play.google.com/store/apps/details?id={r['package']}") for s, r in got if s >= 1][:top]


def fan(p: dict[str, float]) -> dict:
    """Downloads reached by nine games in ten, one in two, one in ten."""
    cv = sorted((int(c), v) for c, v in p.items())
    return {k: round(fc.reviews_at(cv, q)) for k, q in (("low", .9), ("mid", .5), ("high", .1))}


# ---------------------------------------------------------------- money
def income(downloads: dict, way: str, price: float | None, rules: dict) -> dict:
    """Net dollars from the downloads, before taxes. Each factor is declared in mobile_rules.json."""
    m = rules["money"]
    if way == "pagamento":
        f = [m["paid_share"] * price / m["vat"] * m["net"]] * 3
    elif way == "acquisti":
        f = [s * price / m["vat"] * m["net"] for s in m["unlock_share"]]
    else:
        f = m["ads_per_download"]
    return {k: round(downloads[k] * f[n]) for n, k in enumerate(("low", "mid", "high"))}


def ways(g: dict, m: dict, rules: dict, today: dt.date) -> list[dict]:
    """The three ways to earn, on the same game."""
    out, price = [], g["price"]
    for w in MONEY:
        cost = price if w == "pagamento" else max(2.99, price) if w == "acquisti" else None
        if g["kind"] == "port":
            got = band(usual(m["ports"], today), g["reviews"], free=w != "pagamento")
            if not got:
                continue
            s = mb.share([r["downloads"] for r in got[0]])
            half = s["mid"] if w == "pagamento" else s["q1"]             # free games of this kind often had advertising or a publisher behind: without them, count the lower quarter
            row = dict(downloads=dict(low=s["low"], mid=half, high=s["high"]), n=s["n"], half=s["mid"], reach=s["reach"], steam=[round(got[1][0]), round(got[1][1])])
        else:
            p = mb.chances(m["fit"], dict(age=YEAR, price=price if w == "pagamento" else 0, purchases=w == "acquisti", ads=w == "pubblicita", dev_n=(g["apps"] or 0) + 1, category=g["category"], shots=8)) if m["fit"]["usable"] else (m["small_money"].get(w) or m["small"])["reach"]
            row = dict(downloads=fan(p), n=m["n"], reach=p, steam=None)
        out.append(dict(row, id=w, name=MONEY[w], price=cost, net=income(row["downloads"], w, cost, rules)))
    return out


def advised(ws: list[dict]) -> dict:
    """The way that earns most; when none is worth real money, the one that more people find: a few dollars of difference mean nothing."""
    best = max(ws, key=lambda w: w["net"]["mid"])
    return best if best["net"]["mid"] >= WORTH else max(ws, key=lambda w: w["downloads"]["mid"])


def sizes(m: dict, today: dt.date) -> list[dict]:
    """The same table for every size on Steam: how many downloads the paid phone version got."""
    rows, out = [r for r in usual(m["ports"], today) if not r["free"]], []
    for lo, hi in ((0, 50), (50, 200), (200, 1000), (1000, 5000), (5000, 1e9)):
        s = mb.share([r["downloads"] for r in rows if lo <= r["reviews"] < hi])
        if s["n"] >= 10:
            out.append(dict(lo=lo, hi=hi if hi < 1e9 else None, n=s["n"], low=s["low"], mid=s["mid"], high=s["high"]))
    return out


def verdict(g: dict, fit: list[dict], best: dict) -> dict:
    no = [f for f in fit if f["ok"] is False and f["id"] in ("dito", "breve", "leggibile")]
    if no:
        return dict(tone="stop", title="Prima va ripensato per il telefono", why=no[0]["bad"])
    if g["kind"] == "port" and not g["on_steam"]:
        return dict(tone="wait", title="Prima Steam, poi il telefono", why=f"Se su Steam va come previsto, i giochi della stessa dimensione arrivano su Android ad almeno {it(best['downloads']['mid'])} download {'nella metà dei casi' if best['id'] == 'pagamento' else 'tre volte su quattro'}, con la via «{best['name'].lower()}». La dimensione vera però la saprai solo dopo l'uscita: intanto fai comandi e testi già adatti al dito.")
    mid = best["net"]["mid"]
    if mid >= WORTH:
        return dict(tone="go", title="Vale la pena provarci", why=f"Con la via «{best['name'].lower()}» un gioco come il tuo guadagna di solito circa {it(mid)} $ netti in tutto. È una stima con un margine molto largo.")
    if g["kind"] == "port":
        return dict(tone="small", title="Solo se ti costa poche settimane", why=f"Un gioco come il tuo guadagna di solito circa {it(mid)} $ netti in tutto. Ha senso se il lavoro è poco, o se lo fa un editore a sue spese.")
    return dict(tone="small", title="Come prova sì, per guadagnare no", why=f"Senza pubblicità metà dei giochi nuovi come questo resta sotto {it(max(best['downloads']['mid'], 1))} download nel primo anno. Fallo piccolo, in poche settimane, e guarda se le persone tornano.")


# ---------------------------------------------------------------- what to do, where to show it
def holds(only: str | None, g: dict, tags: list[str], way: str) -> bool:
    low = {str(t).lower() for t in tags or []}
    return {None: True, "android": "android" in g["platforms"], "ios": "ios" in g["platforms"], "port": g["kind"] == "port", "port_hit": g["kind"] == "port" and (g["reviews"] or 0) >= 1000 and g["on_steam"], "ads": way == "pubblicita", "free": way != "pagamento", "paid": way == "pagamento",
            "new_account": "android" in g["platforms"] and g["account"] in ("new", "unknown"), "web": g["web"], "incremental": bool(low & {"incremental", "idler", "clicker"})}[only]


def steps(g: dict, tags: list[str], way: str, rules: dict, today: dt.date) -> list[dict]:
    out, rel = [], day(g["release"])
    for s in rules["steps"]:
        if not holds(s["only"], g, tags, way):
            continue
        due = day(s.get("fixed")) or (rel - dt.timedelta(days=s["days"]) if rel else None)
        on = g["done"].get(s["id"])
        maybe = s["only"] == "new_account" and g["account"] == "unknown"
        out.append(dict(id=s["id"], days=s.get("days", 999), title=s["title"], why=("Solo se il tuo account è personale e nato dopo il 13 novembre 2023. " if maybe else "") + s["why"], who=s["who"], source=s["source"], due=due and due.isoformat(), fixed=bool(s.get("fixed")), done=bool(on), on=on, late=bool(due and due < today and not on)))
    return sorted(out, key=lambda x: (x["due"] or "9999", -x["days"]))


def places(g: dict, tags: list[str], way: str, sent: dict, today: dt.date) -> list[dict]:
    out, rel = [], day(g["release"])
    for x in load_json(PLACES)["places"]:
        if not holds(x["only"], g, tags, way) or not (set(x["platform"]) & (set(g["platforms"]) | ({"web"} if g["web"] else set()))):
            continue
        s = sent.get("mob:" + x["id"])
        s = s if isinstance(s, dict) else {}
        last = day(x["deadline"])
        if last and not s and (last < today or not rel or not -30 <= (rel - last).days <= 270):      # an event is worth it only with something to show
            continue
        best = rel + dt.timedelta(days=x["days"]) if rel and x["days"] is not None else None
        out.append(dict({k: x[k] for k in ("name", "kind", "when", "gives", "asks", "cost", "deadline", "url", "chance", "why", "source", "read_on", "checked")}, key="mob:" + x["id"], best=best and best.isoformat(), now=bool(last or best and best <= today), state=s.get("state"), on=s.get("on"), said=s.get("note") or ""))
    rank = dict(alta=0, media=1, bassa=2)
    return sorted(out, key=lambda x: (list(WHEN).index(x["when"]), rank[x["chance"]], x["name"]))


def message(name: str, pitch: str | None, g: dict, way: str, place: dict, facts: dict, tags: list[str]) -> dict:
    """A short text for one place. What the project does not know stays in [brackets]."""
    italian = place["key"] in ITALIAN
    f, rel = facts if isinstance(facts, dict) else {}, day(g["release"])
    mail, studio = f.get("email") or "[email]", f.get("studio") or "[studio]"
    store = " + ".join(dict(android="Google Play", ios="App Store")[p] for p in g["platforms"])
    free = way != "pagamento"
    if italian:
        L = ["Buongiorno,", f"siamo {studio}" + (", in Italia" if f.get("country") == "IT" else "") + f", e portiamo {name} su telefono.", "", f"In una frase: {pitch or '[una frase sul gioco]'}", f"Dove: {store}", f"Quando: {rel.strftime('%d/%m/%Y') if rel else '[data]'}", "Prezzo: " + ("gratis" if free else f"{g['price']:.2f} $".replace(".", ",")), "Link: [link allo store]", f"Video: {f.get('trailer') or '[link video]'}",
             *([f"Su Steam: {f['steam']}"] if f.get("steam") and g["kind"] == "port" else []), "", "Se vi serve, mandiamo un codice per provarlo.", "", "[il tuo nome]", mail]
        sub = f"{name}: gioco italiano per telefono"
    else:
        what = " ".join(tags[:2]).lower() or "[genre]"
        L = [f"Hi {place['name']} team,", "", f"we are {studio}" + (" from Italy" if f.get("country") == "IT" else "") + f", making {name}. {pitch or '[One sentence about the game.]'}", "", f"Stores: {store}", f"Release: {rel.isoformat() if rel else '[date]'}", "Price: " + ("free" if free else f"${g['price']:.2f}"), "Store link: [link]", f"Video: {f.get('trailer') or '[video link]'}",
             *([f"Steam page: {f['steam']}"] if f.get("steam") and g["kind"] == "port" else []), "Build to try: [Android file or code]", *(["", "What we are looking for: [porting, publishing, both]"] if place["kind"] == "publisher" else []), "", "[your name]", mail]
        sub = f"{name}: {what} game for the phone" + (", looking for a publisher" if place["kind"] == "publisher" else "")
    body = "\n".join(L)
    return dict(subject=sub, body=body, blanks=sorted(set(re.findall(r"\[[^\]]+\]", sub + body)), key=(sub + body).index), lang="it" if italian else "en")


# ---------------------------------------------------------------- the whole picture
def view(state: dict, name: str, tags: list[str], steam_price: float | None, steam_release: dt.date | None, steam_guess: float | None, sent: dict | None, today: dt.date, reviews_now: float | None = None) -> dict:
    """state: launch/mobile.json · steam_guess: reviews foreseen on Steam, when the game is not out yet."""
    m, rules = mb.load_model(), load_json(RULES)
    s, bad = clean(state)
    on_steam = bool(steam_release and steam_release <= today) or s.get("steam_reviews") is not None
    reviews = s.get("steam_reviews") if s.get("steam_reviews") is not None else reviews_now if on_steam and reviews_now is not None else steam_guess
    g = dict(kind=s.get("kind"), category=s.get("category") or category_of(tags), money=s.get("money"), price=s.get("price") or phone_price(steam_price, m), account=s.get("account") or "unknown", platforms=s.get("platforms") or ["android"], release=s.get("release"), apps=s.get("apps") or 0, web=bool(s.get("web")), done=s.get("done") or {}, reviews=reviews if reviews is not None else 30, on_steam=on_steam)
    base = dict(state=dict(g, guessed=reviews is None), bad=bad, genres=GENRES, moneys=MONEY, whens=WHEN, read_on=rules["read_on"], n=m["n"], trained_on=m["trained_on"])
    if g["kind"] not in ("port", "new"):
        return dict(base, ok=False)
    fit = [dict(q, ok=(s.get("fit") or {}).get(q["id"])) for q in rules["fit"]]
    ws = ways(g, m, rules, today)
    best = advised(ws)
    mine = next((w for w in ws if w["id"] == g["money"]), best)
    if not g["release"] and g["kind"] == "port" and steam_release:
        base["suggest"] = max(steam_release + dt.timedelta(days=90), today + dt.timedelta(days=120)).isoformat()
    low = {str(t).lower() for t in tags or []}
    cases = sorted(rules["cases"], key=lambda c: -len(low & set(c["tags"]) | ({"incremental"} & set(c["tags"]) if low & {"idler", "clicker"} else set())))
    return dict(base, ok=True, ways=ws, best=best["id"], chosen=mine["id"], verdict=verdict(g, fit, mine), sizes=sizes(m, today) if g["kind"] == "port" else [], market=market(m) if g["kind"] == "new" else [], fit=fit, steps=steps(g, tags, mine["id"], rules, today), places=places(g, tags, mine["id"], sent or {}, today), closed=load_json(PLACES)["closed"],
                like=like(usual(m["ports"], today), tags, g["reviews"]) if tags else [], cases=[{k: c[k] for k in ("game", "text", "source", "good")} for c in cases[:4]], retention=rules["retention"], basis={k: rules["money"][k] for k in ("paid_basis", "ads_basis", "ads_source", "unlock_basis")},
                languages={k: v["reach"].get("100") for k, v in m["iphone"]["languages"].items()}, iphone_n=m["iphone"]["n"], small=m["small"], ports_n=len(usual(m["ports"], today)), tested=dict(m["fit"]["newest"].get("1000", {}), usable=m["fit"]["usable"]))


def market(m: dict) -> list[dict]:
    """Genres on Google Play: how often a game gets found, and the chance of a first game that earns the way first games usually do."""
    out, mix = [], {k: v["n"] for k, v in m["small_money"].items()}
    how = dict(pagamento=[(1.99, False, False)], pubblicita=[(0, False, True)], acquisti=[(0, True, True), (0, True, False)], niente=[(0, False, False)])

    def first(c: str) -> dict:
        got = [(n / len(how[k]), mb.chances(m["fit"], dict(age=YEAR, price=a, purchases=b, ads=d, dev_n=1, category=c, shots=8))) for k, n in mix.items() for a, b, d in how[k]]
        return {cut: sum(w * p[cut] for w, p in got) / sum(w for w, _ in got) for cut in got[0][1]}

    for c, s in m["genre"].items():
        if c in GENRES:
            p = first(c) if m["fit"]["usable"] else {}
            out.append(dict(id=c, name=GENRES[c], n=s["n"], mid=s["mid"], reach=s["reach"], first=p.get("1000"), first10=p.get("10000")))
    return sorted(out, key=lambda r: -(r["first10"] or r["reach"]["10000"]))


def compare(ideas: list[dict], m: dict, rules: dict, today: dt.date) -> list[dict]:
    out = []
    for i in ideas:
        s, bad = clean(i)
        g = dict(kind="new", category=s.get("category") or category_of(i.get("tags") or []), price=s.get("price") or 2.99, apps=s.get("apps") or 0)
        ws = {w["id"]: w for w in ways(g, m, rules, today)}
        w = ws[s["money"]] if s.get("money") else advised(list(ws.values()))
        out.append(dict(name=str(i.get("name") or "?"), category=GENRES[g["category"]], way=w["name"], reach=w["reach"], downloads=w["downloads"], net=w["net"], bad=bad))
    return sorted(out, key=lambda r: -r["reach"].get("1000", 0))


def near(text: str, downloads: bool = False, top: int = 15) -> list[dict]:
    """Phone games with these words, from Apple's official search. With downloads: the Android version, when it has the same package name."""
    u = "https://itunes.apple.com/search?" + urllib.parse.urlencode(dict(term=text, entity="software", country="us", genreId=6014, limit=50))
    out = []
    for x in json.loads(http_get(u, throttle=mb.LOOKUP)).get("results", []):
        if mb.is_game(x):
            o = mb.ios_facts(x)
            out.append(dict(name=o["name"], dev=o["dev"], released=str(o["released"])[:10], price=o["price"], votes=o["votes"], genres=o["genres"], url=str(x.get("trackViewUrl") or "").split("?")[0], package=o["package"]))
    out = out[:top]
    for r in out if downloads else []:
        a = mb.play_app(r["package"]) if r["package"] else None
        r["downloads"] = a and a["downloads"]
    return out


def it(n) -> str:
    return "?" if n is None else f"{n:,.0f}".replace(",", ".")


def to_md(v: dict, name: str) -> str:
    if not v["ok"]:
        return f"# {name} su telefono\n\nPrima serve una scelta: `mobile.py set kind=port` (versione del gioco Steam) oppure `kind=new` (gioco nato per il telefono).\n"
    g = v["state"]
    L = [f"# {name} su telefono", "", f"**{v['verdict']['title']}.** {v['verdict']['why']}", "", "## Come guadagnare", "", "| Via | Download: se va male | di solito | se va molto bene | Netto: se va male | di solito | se va molto bene |", "|---|---|---|---|---|---|---|"]
    L += [f"| {w['name']}{' · ' + format(w['price'], '.2f') + ' $' if w['price'] else ''} | {it(w['downloads']['low'])} | {it(w['downloads']['mid'])} | {it(w['downloads']['high'])} | {it(w['net']['low'])} $ | {it(w['net']['mid'])} $ | {it(w['net']['high'])} $ |" for w in v["ways"]]
    L += ["", (f"Download [FATTO]: contati da Google su {v['ways'][0]['n']} giochi a pagamento e {v['ways'][-1]['n']} gratis, di dimensione simile su Steam, usciti anche su Android. Per le vie gratis il valore «di solito» è quello superato da tre giochi su quattro, perché molti avevano pubblicità o un editore. Mancano i giochi tolti dallo store: la media vera è più bassa." if g["kind"] == "port" else f"Download [STIMA]: modello su {v['n']} giochi presi a caso da Google Play, primo anno."), f"Soldi [STIMA]: {v['basis']['paid_basis']} {v['basis']['ads_basis']} {v['basis']['unlock_basis']}"]
    if v["sizes"]:
        L += ["", "## Se su Steam arrivi a...", "", "| Recensioni su Steam | Giochi | Download Android a pagamento: 1 su 2 | da - a (8 su 10) |", "|---|---|---|---|", *[f"| {it(r['lo'])}{'-' + it(r['hi']) if r['hi'] else ' o più'} | {r['n']} | {it(r['mid'])} | {it(r['low'])} - {it(r['high'])} |" for r in v["sizes"]]]
    if v["like"]:
        L += ["", "## Giochi Steam simili, su Android", "", "| Gioco | Recensioni Steam | Download Android | Prezzo |", "|---|---|---|---|", *[f"| [{r['name']}]({r['url']}) | {it(r['reviews'])} | {it(r['downloads'])} | {'gratis' if r['free'] else format(r['price'], '.2f') + ' $'} |" for r in v["like"]]]
    if v.get("suggest"):
        L += ["", f"Data consigliata per il telefono: {v['suggest']}, tre mesi dopo Steam. Scrivila con `mobile.py set release={v['suggest']}` e le scadenze qui sotto si calcolano da sole."]
    L += ["", "## Cosa fare", "", *[f"- [{'x' if s['done'] else ' '}] {s['due'] or 'senza data'} · **{s['title']}** — {s['why']}" + (f" [fonte]({s['source']})" if s["source"] else "") for s in v["steps"]]]
    L += ["", "## Dove farlo vedere senza pagare", ""]
    for k, n in WHEN.items():
        rows = [p for p in v["places"] if p["when"] == k]
        if rows:
            L += [f"**{n}**", "", *[f"- [{p['name']}]({p['url'] or p['source']}) · probabilità {p['chance']}" + (f" · entro {p['deadline']}" if p["deadline"] else f" · da {p['best']}" if p["best"] else "") + f" — {p['why']}" for p in rows], ""]
    L += ["## Casi veri", "", *[f"- **{c['game']}**: {c['text']} [fonte]({c['source']})" for c in v["cases"]], "", f"Regole lette il {v['read_on']}, dati del {v['trained_on']}."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launch-dir", default="launch")
    ap.add_argument("--today")
    s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("show")
    x.add_argument("--md")
    x.add_argument("--json", action="store_true")
    x = s.add_parser("set")
    x.add_argument("change", nargs="+", help="campo=valore; campo= per togliere")
    s.add_parser("market")
    x = s.add_parser("compare")
    x.add_argument("--ideas", required=True)
    x = s.add_parser("near")
    x.add_argument("text")
    x.add_argument("--downloads", action="store_true")
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    if a.cmd == "market":
        m = mb.load_model()
        print("| Genere | Giochi | Download, metà ne ha almeno | Primo gioco: 1.000 download | 10.000 download |\n|---|---|---|---|---|")
        print("\n".join(f"| {r['name']} | {r['n']} | {it(r['mid'])} | {(r['first'] or r['reach']['1000']):.0%} | {(r['first10'] or r['reach']['10000']):.0%} |" for r in market(m)))
    elif a.cmd == "compare":
        d = load_json(a.ideas)
        rows = compare(d if isinstance(d, list) else d.get("ideas") or [], mb.load_model(), load_json(RULES), today)
        print("| Idea | Genere | Via | 1.000 download | 10.000 download | Netto medio |\n|---|---|---|---|---|---|")
        print("\n".join(f"| {r['name']} | {r['category']} | {r['way']} | {r['reach'].get('1000', 0):.0%} | {r['reach'].get('10000', 0):.0%} | {it(r['net']['mid'])} $ |" for r in rows))
    elif a.cmd == "near":
        rows = near(a.text, a.downloads)
        print("\n".join(f"- {r['name']} · {r['dev']} · {r['released']} · {'gratis' if not r['price'] else format(r['price'], '.2f') + ' $'} · {it(r['votes'])} voti USA" + (f" · {it(r['downloads'])} download Android" if r.get("downloads") is not None else "") + f" · {r['url']}" for r in rows) or "Nessun gioco trovato con queste parole.")
    else:
        import app                                                          # the project reader of the local app: same files, same rules
        p = app.Project(a.launch_dir, today.isoformat())
        if a.cmd == "set":
            try:
                app.set_mobile(p, parse(a.change))
            except ValueError as e:
                sys.exit(f"non salvato: {e}")
            print("salvato in " + p.path("mobile.json"))
        else:
            v = app.phone(p)
            out = json.dumps(v, ensure_ascii=False, indent=1) if a.json else to_md(v, p.name)
            if a.md:
                with open(a.md, "w", encoding="utf-8", newline="\n") as f:
                    f.write(out)
                print("scritto " + a.md)
            else:
                sys.stdout.write(out)


def parse(change: list[str]) -> dict:
    out = {}
    for c in change:
        k, _, v = c.partition("=")
        out[k] = None if v == "" else v.split(",") if k == "platforms" else (v.lower() in ("true", "si", "sì", "1")) if k == "web" else float(v.replace(",", ".")) if re.fullmatch(r"\d+([.,]\d+)?", v) else v
    return out


if __name__ == "__main__":
    main()
