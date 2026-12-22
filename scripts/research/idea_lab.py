#!/usr/bin/env python3
"""Idea lab: from the real market to five ideas with evidence, then one full concept ready for game-developer.

  idea_lab.py market   [--tags Horror Puzzle] [--price-max 15] [--top 25]     combinations of tags where small studios do well
  idea_lab.py position --tags "Walking Simulator" Medieval "Story Rich" [--price 9.99]   where a raw idea stands, which change of tag helps
  idea_lab.py sparks   [--n 30] [--seed 1] [--love Medieval] [--avoid Gore]    starting cards drawn from real data, against the usual ideas
  idea_lab.py clones   --pitch "english pitch" --tags ... [--name Title]       the most similar games, released and upcoming
  idea_lab.py check    [--ideas launch/_raw/ideas.json]                        are the five ideas complete, different, with evidence?
  idea_lab.py compare  [--ideas ...]                                           same plan for all -> forecast, hours, clones -> launch/idea/idee.md
  idea_lab.py improve  --id I2 [--target 0.45]   (or --tags ... --price N --languages N)    stronger versions of one idea, and what the game must really become
  idea_lab.py concept  [--concept launch/_raw/concept.json]                    checks the chosen concept, writes concept.md and GDD-bozza.md
  idea_lab.py test init|record|verdict                                         the quick test: thresholds fixed before, verdict after

The market comes from steam_base.py (`daily` once is enough: only the list of releases is needed here).
  * Success here = the game is in the most reviewed 20% of the games released in its own month, so old and new games compare fairly.
  * Small studio = publishes itself and had no earlier game with 500 reviews. Paid games only, adult-only excluded.
  * `lift` = successes / successes expected from the price bands of those games. Dearer games are usually bigger games: without this,
    every "gap" would just say "make a bigger game".
  * Every run of `market` tests itself: combinations are chosen on the older half and scored on the newer one.
  * A combination says where players are not yet served by small teams. It does not say that a given game will be good.
"""
from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import math
import os
import random
import re

import forecast as fc
import steam_base as sb
from common import load_json, user_dir, write_json

N_TAGS = 8
PRIOR = 40                                     # games of average result added to each combination: few games = close to the average
# tags that say how a game is sold or how many play, not what it is
VAGUE = {"Singleplayer", "Indie", "Casual", "2D", "3D", "Colorful", "Early Access", "Free to Play", "Great Soundtrack", "Replay Value", "Controller", "Difficult", "Beautiful", "Classic", "Masterpiece", "Cult Classic",
         "Family Friendly", "Linear", "Action", "Adventure", "Simulation", "Strategy"}
ADULT = {"Sexual Content", "Nudity", "NSFW", "Hentai", "Mature"}
# true of a game, but not something to do in it: never proposed as a new ingredient
NOT_A_CHANGE = {"Female Protagonist", "LGBTQ+", "Memes", "Dark Humor", "Funny", "Comedy", "Atmospheric", "Stylized", "Realistic", "Anime", "Cute", "Pixel Graphics", "Dark", "Relaxing", "Cozy", "Surreal", "Story Rich", "Emotional", "Minimalist", "Cartoony", "Cartoon",
                "Hand-drawn", "Retro", "1980s", "1990's", "Old School", "Artificial Intelligence", "Short", "Top-Down", "Isometric", "Third Person", "First-Person", "PvE", "Addictive", "Psychedelic", "Violent", "Gore", "Blood", "Soundtrack", "Software", "Kickstarter",
                "Moddable", "Touch-Friendly", "VR", "Experimental", "Unforgiving", "Fast-Paced", "Ambient", "Capitalism", "Gambling", "Politics", "Political"}
LABELS = ("FATTO", "STIMA", "OPINIONE")


# ---------------------------------------------------------------- the market
def tag_names(db, refresh=False) -> dict[int, str]:
    """Steam's own tag names, kept in the base so the tool also works offline."""
    r = db.execute("select value from meta where key='tag_names'").fetchone()
    if r and not refresh:
        return {int(k): v for k, v in json.loads(r["value"]).items()}
    got = fc.tag_names()
    if got:
        db.execute("insert or replace into meta values('tag_names', ?)", (json.dumps(got),))
        db.commit()
        return got
    known = load_json(fc.SHIPPED).get("tag_names", {}) if os.path.exists(fc.SHIPPED) else {}
    return {v: k for k, v in known.items()}


def month(t: int) -> str:
    return sb.day(t)[:7]


def games(db, names: dict[int, str]) -> list[dict]:
    """New paid games with their result relative to the month of release."""
    out, best = [], {}
    for r in db.execute("select * from games where release_ts > 0 order by release_ts"):
        makers, pubs = json.loads(r["developers"]), json.loads(r["publishers"])
        past = max((best.get(m, 0) for m in makers), default=0)
        for m in makers:
            best[m] = max(best.get(m, 0), r["reviews_now"] or 0)
        if r["is_free"] or not r["price_cents"] or r["adult"] or (r["first_release_ts"] and r["first_release_ts"] < r["release_ts"] - 30 * sb.DAY):
            continue
        tags = [names.get(t, "") for t in json.loads(r["tags"])[:N_TAGS]]
        if ADULT & set(tags):
            continue
        out.append(dict(appid=r["appid"], name=r["name"], ts=r["release_ts"], month=month(r["release_ts"]), n=r["reviews_now"] or 0, price=r["price_cents"] / 100, tags=[t for t in tags if t], languages=r["n_languages"] or 1, wide=frozenset(names.get(t, "") for t in json.loads(r["tags"])[:12]),
                        small=bool(set(makers) & set(pubs) or not pubs) and past < 500, about=" ".join((r["description"] or "").split())))
    by: dict[str, list] = {}
    for g in out:
        by.setdefault(g["month"], []).append(g["n"])
    cut = {m: sorted(v)[int(.8 * len(v))] for m, v in by.items() if len(v) >= 30}
    out = [g for g in out if g["month"] in cut]
    for g in out:
        g["hit"] = int(g["n"] > cut[g["month"]])
    return out


def expected(gs: list[dict]) -> dict[int, float]:
    acc = {}
    for g in gs:
        a = acc.setdefault(fc.band(g["price"]), [0, 0])
        a[0] += 1
        a[1] += g["hit"]
    base = sum(g["hit"] for g in gs) / max(1, len(gs))
    return {b: (h + 20 * base) / (n + 20) for b, (n, h) in acc.items()}


def combos(gs: list[dict], size=(1, 2, 3), least: int = 40) -> dict[tuple, dict]:
    """Every combination of telling tags with at least `least` games: count, successes, lift at equal price."""
    ex, acc = expected(gs), {}
    base = sum(g["hit"] for g in gs) / max(1, len(gs))
    for g in gs:
        e = ex[fc.band(g["price"])]
        tags = sorted(set(g["tags"]) - VAGUE)
        for k in size:
            for t in itertools.combinations(tags, k):
                a = acc.setdefault(t, [0, 0, 0.0])
                a[0] += 1
                a[1] += g["hit"]
                a[2] += e
    return {t: dict(n=n, hits=h, share=h / n, lift=(h + PRIOR * base) / (e + PRIOR * base)) for t, (n, h, e) in acc.items() if n >= least}


def halves(gs: list[dict]) -> tuple[list, list, int]:
    """Older and newer half of the period studied (at most the last 24 months)."""
    end = max(g["ts"] for g in gs)
    start = max(min(g["ts"] for g in gs), end - 730 * sb.DAY)
    mid = (start + end) // 2
    return [g for g in gs if start <= g["ts"] < mid], [g for g in gs if g["ts"] >= mid], mid


def self_test(old: list[dict], new: list[dict]) -> dict:
    """Choose on the older half, score on the newer one."""
    a, b = combos(old, (2,)), combos(new, (2,), 15)
    both = sorted((t for t in a if t in b), key=lambda t: -a[t]["lift"])
    if len(both) < 60:
        return dict(ok=False, why=f"solo {len(both)} combinazioni in tutti e due i periodi: ne servono 60")
    k = len(both) // 10
    share = lambda ts: sum(b[t]["hits"] for t in ts) / sum(b[t]["n"] for t in ts)  # noqa: E731
    lift = lambda ts: sum(b[t]["lift"] for t in ts) / len(ts)  # noqa: E731
    base = sum(g["hit"] for g in new) / len(new)
    return dict(ok=share(both[:k]) > 1.15 * base and lift(both[:k]) > 1.05, combos=len(both), chosen=k, best=round(share(both[:k]), 3), worst=round(share(both[-k:]), 3), average=round(base, 3), best_lift=round(lift(both[:k]), 2),
                worst_lift=round(lift(both[-k:]), 2))


def ground(gs: list[dict]) -> dict:
    """What tags and price alone say, measured out of time: rates learned on the older half, the newer half split in fifths by that score."""
    old, new, _ = halves(gs)
    pairs, ex = combos(old, (2,), 25), expected(old)
    base = sum(g["hit"] for g in old) / max(1, len(old))

    def score(tags, price):
        v = [pairs[k]["lift"] for k in itertools.combinations(sorted(set(tags) - VAGUE), 2) if k in pairs]
        return sum(v) / len(v) * ex.get(fc.band(price), base) if v else None

    s = sorted(((x, g["hit"]) for g in new if (x := score(g["tags"], g["price"])) is not None), key=lambda t: -t[0])
    q = len(s) // 5
    if q < 200:
        return dict(score=score, fifths=[])
    return dict(score=score, fifths=[dict(floor=s[(i + 1) * q - 1][0], rate=round(sum(h for _, h in s[i * q:(i + 1) * q]) / q, 3), n=q) for i in range(5)])


def fifth(gr: dict, tags: list[str], price) -> dict | None:
    x = gr["score"](tags[:N_TAGS], float(price or 0))
    if x is None or not gr["fifths"]:
        return None
    i = next((i for i, f in enumerate(gr["fifths"]) if x >= f["floor"]), 4)
    return dict(place=i + 1, rate=gr["fifths"][i]["rate"], n=gr["fifths"][i]["n"])


def peers(gs: list[dict], tags: list[str], price, languages, year: int = 0, least: int = 30) -> dict | None:
    """The real average: small studios' games of the last year with the same main tags, similar price and similar number of languages.
    Tags are taken in the idea's own order and dropped from the last until enough games remain, so the best looking group is never picked."""
    end = max(g["ts"] for g in gs) - (30 + 365 * year) * sb.DAY
    lo, hi, few = .75 * float(price or 0), 1.6 * float(price or 0), .7 * float(languages or 1)
    pool = [g for g in gs if end - 365 * sb.DAY <= g["ts"] < end and lo <= g["price"] <= hi and (g["languages"] >= few if few >= 6 else g["languages"] < 10)]
    core = [t for t in tags if t not in VAGUE][:3]
    for k in range(len(core), 0, -1):
        mine = [g for g in pool if set(core[:k]) <= g["wide"]]
        if len(mine) >= least:
            hits = sum(g["n"] >= 30 for g in mine)
            a, b = wilson(hits, len(mine))
            mine.sort(key=lambda g: -g["n"])
            return dict(tags=core[:k], n=len(mine), hits=hits, rate=round(hits / len(mine), 3), low=round(a, 3), high=round(b, 3), median=mine[len(mine) // 2]["n"], examples=[dict(appid=g["appid"], name=g["name"], reviews=g["n"]) for g in mine[:3]],
                        flops=[dict(appid=g["appid"], name=g["name"], reviews=g["n"]) for g in mine[int(.6 * len(mine)):][:2]])
    return None


def market(db, only=(), price_max: float | None = None, top: int = 25, avoid=()) -> dict:
    names = tag_names(db)
    gs = [g for g in games(db, names) if g["small"]]
    if len(gs) < 3000:
        raise SystemExit(f"solo {len(gs)} giochi di piccoli studi nell'archivio: lancia prima `steam_base.py daily`")
    old, new, mid = halves(gs)
    test = self_test(old, new)
    if price_max:
        old, new = [g for g in old if g["price"] <= price_max], [g for g in new if g["price"] <= price_max]
    a, b = combos(old, least=20), combos(new, least=30)
    rows = []
    for t, v in b.items():
        if len(t) < 2 or t not in a or (only and not set(only) & set(t)) or set(avoid) & set(t):
            continue
        p = a[t]
        if min(p["lift"], v["lift"]) <= 1.08:            # good in both periods, or it is a coincidence
            continue
        rows.append(dict(tags=list(t), n=v["n"], hits=v["hits"], share=round(v["share"], 3), lift=round(v["lift"], 2), lift_before=round(p["lift"], 2), growth=round((v["n"] / len(new)) / (p["n"] / len(old)) - 1, 2),
                         score=min(p["lift"], v["lift"])))
    rows.sort(key=lambda r: -r["score"])
    out: list = []
    used: dict[str, int] = {}
    for r in rows:                                        # the same gap told by near-identical combinations is shown once, and no tag fills the table
        if all(len(set(r["tags"]) & set(o["tags"])) < 2 for o in out) and all(used.get(t, 0) < 3 or t in only for t in r["tags"]):
            out.append(r)
            for t in r["tags"]:
                used[t] = used.get(t, 0) + 1
        if len(out) >= top:
            break
    for r in out:
        mine = sorted((g for g in new if set(r["tags"]) <= set(g["tags"])), key=lambda g: -g["n"])
        r["examples"] = [dict(appid=g["appid"], name=g["name"], reviews=g["n"], price=g["price"], month=g["month"]) for g in mine[:3]]
        r["median_reviews"] = mine[len(mine) // 2]["n"]
        r["price"] = sorted(g["price"] for g in mine if g["hit"])[r["hits"] // 2] if r["hits"] else None
        r.pop("score")
    base = sum(g["hit"] for g in new) / len(new)
    return dict(as_of=sb.day(max(g["ts"] for g in gs)), split=sb.day(mid), games=len(old) + len(new), average=round(base, 3), test=test, fifths=ground(gs)["fifths"], rows=out)


def market_md(m: dict) -> str:
    t = m["test"]
    L = ["# Dove i piccoli studi riescono più della media", "", f"{fc.fmt(m['games'])} giochi a pagamento di piccoli studi, dati fino al {m['as_of']} [FATTO]. \"Ce la fa\" = entra nel 20% più recensito del suo mese; la media dei piccoli è {fc.pct(m['average'])}.", ""]
    if t.get("best"):
        L.append(f"**Prova:** scelte sulla prima metà del periodo, le {t['chosen']} combinazioni migliori hanno poi fatto {fc.pct(t['best'])}, le peggiori {fc.pct(t['worst'])}, la media {fc.pct(t['average'])}. "
                 + ("La tabella ha quindi un valore." if t["ok"] else "**Differenza troppo piccola: usa la tabella solo come spunto.**"))
    else:
        L.append(f"**Prova non possibile:** {t['why']}. Usa la tabella solo come spunto.")
    if m.get("fifths"):
        L.append(f"Con i soli tag e prezzo, il quinto migliore dei giochi più recenti ce l'ha fatta nel {fc.pct(m['fifths'][0]['rate'])} dei casi, il quinto peggiore nel {fc.pct(m['fifths'][-1]['rate'])} [FATTO].")
    L += ["", "| Combinazione | Giochi | Ce la fa | A parità di prezzo | Offerta | Gioco a metà classifica | Esempi (recensioni) |", "|---|---|---|---|---|---|---|"]
    for r in m["rows"]:
        L.append(f"| {' + '.join(r['tags'])} | {r['n']} | {fc.pct(r['share'])} | {r['lift']}× (prima {r['lift_before']}×) | {'+' if r['growth'] >= 0 else ''}{round(100 * r['growth'])}% | {r['median_reviews']} rec. | "
                 + ", ".join(f"[{e['name']}](https://store.steampowered.com/app/{e['appid']}) ({fc.fmt(e['reviews'])})" for e in r["examples"]) + " |")
    L += ["", "\"A parità di prezzo\" toglie il vantaggio dei giochi più grandi e costosi. \"Offerta\" = quanto è cresciuta la fetta di uscite con quei tag rispetto alla prima metà del periodo: negli anni passati ha pesato poco, è un avviso e non un divieto.",
          "Anche nelle combinazioni migliori la maggior parte dei giochi non ce la fa: guarda la colonna del gioco a metà classifica."]
    return "\n".join(L) + "\n"


def position(db, tags: list[str], price: float | None = None) -> dict:
    """A raw idea: how games like it did, and which single change of tag moves it to a better served place."""
    names = tag_names(db)
    known = {v.lower(): v for v in names.values()}
    mine = [known[t.lower()] for t in tags if t.lower() in known]
    strange = [t for t in tags if t.lower() not in known]
    gs = [g for g in games(db, names) if g["small"]]
    if not gs:
        raise SystemExit("archivio vuoto: lancia prima `steam_base.py daily`")
    place = fifth(ground(gs), mine, price) if price else None
    end = max(g["ts"] for g in gs)
    gs = [g for g in gs if g["ts"] >= end - 730 * sb.DAY]
    c, telling = combos(gs, least=25), [t for t in mine if t not in VAGUE]
    own = [dict(tags=list(k), **{x: round(v, 3) if isinstance(v, float) else v for x, v in c[k].items()}) for size in (3, 2, 1) for k in itertools.combinations(sorted(set(telling)), size) if k in c]
    now = [c[k]["lift"] for k in itertools.combinations(sorted(set(telling)), 2) if k in c]
    mean = sum(now) / len(now) if now else None
    swaps, older = [], [g for g in gs if g["ts"] < end - 365 * sb.DAY]
    for new in {t for k in c if len(k) == 1 for t in k} - set(mine) - ADULT:
        ps = [c[k] for t in telling if (k := tuple(sorted((t, new)))) in c]
        if len(ps) >= 2:
            swaps.append(dict(add=new, lift=round(sum(p["lift"] for p in ps) / len(ps), 2), n=sum(p["n"] for p in ps), pairs=len(ps), no_history=sum(new in g["tags"] for g in older) < 20))
    swaps.sort(key=lambda s: -s["lift"])
    like = sorted((g for g in gs if len(set(telling) & set(g["tags"])) >= max(2, len(telling) - 2)), key=lambda g: -g["n"])
    return dict(tags=mine, not_recognised=strange, average=round(sum(g["hit"] for g in gs) / len(gs), 3), mean_lift=round(mean, 2) if mean else None, ground=place, own=own, better_with=[s for s in swaps if s["lift"] > max(1.05, mean or 0)][:8],
                similar=dict(n=len(like), hits=sum(g["hit"] for g in like), top=[dict(appid=g["appid"], name=g["name"], reviews=g["n"]) for g in like[:5]], median=like[len(like) // 2]["n"] if like else None),
                forecast=idea_forecast(dict(name="idea", tags=mine, price=price)) if price and mine else None)


# ---------------------------------------------------------------- sparks: against the usual ideas
LENSES = ["Capovolgi il ruolo: il giocatore è ciò che di solito si combatte, si vende o si salva", "Un solo verbo, portato all'estremo", "Prendi il lavoro più noioso che conosci e rendilo teso", "Il limite è il gancio: togli una cosa che tutti danno per scontata",
          "Parti dal video di 5 secondi e costruisci il gioco intorno", "Una regola del mondo vero che nel gioco funziona al contrario", "Fai toccare con le mani ciò che gli altri mettono in un menu", "Il nemico è il tempo, il rumore o la luce, non un mostro",
          "Una partita dura 10 minuti e racconta una storia diversa ogni volta", "Un posto che la squadra conosce davvero e che nessun gioco mostra", "Cosa odiano i giocatori del genere? Togli quello e guarda cosa resta", "Due persone, una sola informazione a testa"]


def sparks(db, n: int = 30, seed: int = 1, love=(), avoid=()) -> list[dict]:
    """Cards = a gap + an ingredient that is good on its own but rarely mixed in + a lens + a real hook by a small studio.
    Drawn at random on purpose: asked for ideas directly, an assistant returns the same few."""
    names, rnd = tag_names(db), random.Random(seed)
    rows = market(db, top=60, avoid=avoid)["rows"]
    if love:
        rows = [r for r in rows if set(love) & set(r["tags"])] or rows
    gs = [g for g in games(db, names) if g["small"]]
    end = max(g["ts"] for g in gs)
    gs = [g for g in gs if g["ts"] >= end - 730 * sb.DAY]
    one = {t[0]: v for t, v in combos(gs, (1,), 60).items() if v["lift"] > 1.0 and t[0] not in avoid}
    out, lens = [], []
    for i in range(n):
        r = rows[i % len(rows)] if i < len(rows) else rnd.choice(rows)
        have = [g for g in gs if set(r["tags"]) <= set(g["tags"])]
        seen = {t: sum(t in g["tags"] for g in have) / max(1, len(have)) for t in one if t not in r["tags"]}
        rare = sorted(t for t in seen if seen[t] < .06) or sorted(one)
        lens = lens or rnd.sample(LENSES, len(LENSES))
        hook = rnd.choice(sorted((g for g in have if g["hit"]), key=lambda g: -g["n"])[:12] or have)
        third = rnd.choice(love) if love and not set(love) & set(r["tags"]) else rnd.choice(rare)
        out.append(dict(card=i + 1, gap=r["tags"], gap_lift=r["lift"], rare=third, rare_share=round(seen.get(third, 0), 3), lens=lens.pop(), hook=dict(appid=hook["appid"], name=hook["name"], reviews=hook["n"], about=hook["about"][:220])))
    return out


# ---------------------------------------------------------------- clones
STOP = set("a an the of to in on for and or with your you is are be as at by from into this that it its their his her our can will game games play player players where who which each every all more most new up out while through "
           "then than but not no one two world experience unique explore discover adventure steam".split())


def words(s: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z][a-z'-]{2,}", (s or "").lower()):
        w = w.split("'")[0]
        for end in ("ing", "ers", "ies", "es", "er", "ed", "s"):
            if w.endswith(end) and len(w) - len(end) >= 4:
                w = w[:-len(end)]
                break
        if w not in STOP and len(w) > 2:
            out.append(w)
    return out


def upcoming(db, today: str) -> int:
    """Descriptions of the games in Steam's most wishlisted list, so that a clone is also seen before it comes out. Refreshed weekly."""
    db.execute("create table if not exists upcoming(appid integer primary key, name text, description text, tags text, release_ts integer, position integer, seen_on text)")
    last = db.execute("select max(seen_on) from upcoming").fetchone()[0]
    if last and (dt.date.fromisoformat(today) - dt.date.fromisoformat(last)).days < 7:
        return 0
    spot = {r["appid"]: r["position"] for r in db.execute("select appid, position from ranks where day=(select max(day) from ranks)")}
    if not spot:
        sb.ranks(db, today)
        spot = {r["appid"]: r["position"] for r in db.execute("select appid, position from ranks where day=(select max(day) from ranks)")}
    got = [sb.flat(i, today) for i in sb.items(sorted(spot))]
    if got:
        db.execute("delete from upcoming")
        for f in got:
            db.execute("insert or replace into upcoming values(?,?,?,?,?,?,?)", (f["appid"], f["name"], f["description"], f["tags"], f["release_ts"], spot.get(f["appid"]), today))
        db.commit()
    return len(got)


def clones(db, pitch: str, tags: list[str], name: str | None = None, top: int = 12) -> dict:
    """The nearest games by words and tags. It retrieves; whether one really is the same game is judged by reading them."""
    names = tag_names(db)
    ids = {v.lower(): k for k, v in names.items()}
    q, qt = set(words(pitch)), {ids[t.lower()] for t in tags if t.lower() in ids and t not in VAGUE}
    if len(q) < 4:
        raise SystemExit("il pitch va scritto in inglese, con almeno 4 parole che descrivono il gioco: le descrizioni di Steam sono in inglese")
    docs, df = [], dict.fromkeys(q, 0)
    has = db.execute("select 1 from sqlite_master where name='upcoming'").fetchone()
    lists = [("uscito", "select appid, name, description, tags, release_ts, reviews_now, null position from games where description is not null")]
    if has:
        lists.append(("in arrivo", "select appid, name, description, tags, release_ts, null reviews_now, position from upcoming where description is not null and appid not in (select appid from games where release_ts > 0)"))
    total = 0
    same = []
    for state, sql in lists:
        for r in db.execute(sql):
            total += 1
            w = set(words(r["description"])) | set(words(r["name"]))
            hit = q & w
            for x in hit:
                df[x] += 1
            if name and r["name"] and r["name"].strip().lower() == name.strip().lower():
                same.append(dict(appid=r["appid"], name=r["name"], state=state))
            if len(hit) >= 2:
                docs.append((state, r, hit, len(w)))
    idf = {w: math.log(total / (1 + n)) for w, n in df.items()}
    full = sum(v * v for v in idf.values()) or 1
    out = []
    for state, r, hit, size in docs:
        text = sum(idf[w] ** 2 for w in hit) / full / (1 + max(0, size - 30) / 60)
        t = set(json.loads(r["tags"] or "[]")[:12])
        near = len(t & qt) / max(1, len(qt))
        out.append(dict(appid=r["appid"], name=r["name"], state=state, date=sb.day(r["release_ts"]), reviews=r["reviews_now"], wishlist_position=r["position"], similarity=round(.65 * text + .35 * near, 3), words=sorted(hit, key=lambda w: -idf[w])[:6],
                        about=" ".join(r["description"].split()), url=f"https://store.steampowered.com/app/{r['appid']}"))
    out.sort(key=lambda o: -o["similarity"])
    return dict(searched=total, upcoming_included=bool(has), same_name=same, rows=out[:top])


# ---------------------------------------------------------------- the five ideas
PLAN = dict(demo_days=90, news_n=4, news_60=2, news_days=150, next_fest=True, playtest=False, publisher="", early_access=False)      # the same decent plan for every idea


def idea_forecast(i: dict, dev_games: int = 0, dev_best: int = 0) -> dict:
    m = fc.load_model()
    g = dict(PLAN, name=i.get("name") or "idea", price=i.get("price"), tags=i.get("tags"), languages=i.get("languages") or 5, multiplayer=bool(i.get("multiplayer")), dev_games=dev_games, dev_best=dev_best,
             demo_reviews=m["typical_winner"].get("demo_reviews_all", 0) if m.get("typical_winner") else 0)
    if i.get("costs"):
        g["costs"] = i["costs"]
    return fc.predict(m, g, dt.date.today().isoformat())


def careful(p: float | None, m: dict) -> float | None:
    """The forecast lowered by what it still got wrong on games it had never seen. Never raised."""
    t = [(c["said"], c["happened"]) for c in (m.get("backtest") or {}).get("calibration") or [] if c["n"] >= 100]
    if p is None or not t:
        return p
    t = [(0.0, 0.0), *t, (1.0, 1.0)]
    for (a, x), (b, y) in zip(t, t[1:]):
        if a <= p <= b:
            return round(min(p, x + (y - x) * (p - a) / (b - a or 1)), 3)
    return p


TARGET = .45                                   # careful probability an idea should reach before it is worth a concept
TOGETHER = {"Co-op", "Online Co-Op", "Multiplayer", "Local Co-Op"}


def improve(gs: list[dict], idea: dict, target: float = TARGET, team: dict | None = None) -> dict:
    """Stronger versions of one idea. At most two new ingredients, then price and languages up to what the winners of that ground do.
    Choosing the best of many flatters the choice, so only half of an ingredient's gain is counted."""
    m, t = fc.load_model(), team or {}
    end = max(g["ts"] for g in gs)
    year = [g for g in gs if g["ts"] >= end - 365 * sb.DAY]
    tags = [x for x in idea["tags"]]
    core = next((x for x in tags if x not in VAGUE), tags[0])
    near = [g for g in year if core in g["wide"]]
    p_of = lambda i: idea_forecast(i, t.get("dev_games") or 0, t.get("dev_best") or 0).get("p_30_reviews") or 0  # noqa: E731
    now = dict(idea, tags=tags, price=float(idea.get("price") or 4.99), languages=int(idea.get("languages") or 5))
    start = p = p_of(now)
    steps, seen = [], {}
    for g in near:
        for x in set(g["wide"]) - set(tags) - VAGUE - ADULT - {""}:
            seen.setdefault(x, []).append(g)
    before = [g for g in gs if g["ts"] < end - 365 * sb.DAY]
    avoid = set(t.get("avoid") or [])
    pool = {x: v for x, v in seen.items() if len(v) >= 15 and x not in avoid | NOT_A_CHANGE and sum(x in g["wide"] for g in before) >= 60}
    for _ in range(2):
        best = max(((p_of(dict(now, tags=[*now["tags"][:2], x, *now["tags"][2:]], multiplayer=now.get("multiplayer") or x in TOGETHER)), x) for x in pool if x not in now["tags"]), default=(0, None))
        gain = (best[0] - p_of(now)) / 2
        if best[1] is None or gain < .015:
            break
        x = best[1]
        now = dict(now, tags=[*now["tags"][:2], x, *now["tags"][2:]], multiplayer=now.get("multiplayer") or x in TOGETHER)
        p += gain
        top = sorted(pool[x], key=lambda g: -g["n"])
        steps.append(dict(kind="ingrediente", what=x, p=round(p, 3), gain=round(gain, 3), must=f"nel gioco \"{x}\" dev'essere qualcosa che si fa o si vede nei primi minuti, non un'etichetta", examples=[dict(appid=g["appid"], name=g["name"], reviews=g["n"]) for g in top[:3]], n=len(top)))
        pool = {k: v for k, v in pool.items() if not (k in TOGETHER and x in TOGETHER)}
    won = sorted((g for g in near if g["hit"]), key=lambda g: g["price"])
    if len(won) >= 10:
        for key, top_v, text in (("price", won[int(.8 * len(won))]["price"], "il gioco deve durare e valere quanto quelli che riescono a quel prezzo: con meno contenuto il prezzo alto porta recensioni negative"),
                                 ("languages", min(16, sorted(g["languages"] for g in won)[int(.7 * len(won))]), "traduzioni curate, non solo della pagina")):
            if top_v > now[key]:
                old = p_of(now)
                now = dict(now, **{key: top_v})
                gain = p_of(now) - old
                if gain > .005:
                    p += gain
                    steps.append(dict(kind="prezzo" if key == "price" else "lingue", what=f"{top_v} $" if key == "price" else f"{top_v} lingue", p=round(p, 3), gain=round(gain, 3), must=text, examples=[], n=len(won)))
    shift = p_of(now) - p                                    # the uncounted half of the ingredients
    g = dict(PLAN, name=now.get("name") or "idea", price=now["price"], tags=now["tags"], languages=now["languages"], multiplayer=bool(now.get("multiplayer")), dev_games=t.get("dev_games") or 0, dev_best=t.get("dev_best") or 0)
    demo = [dict(reviews=k, p=careful(max(0, fc.predict(m, dict(g, demo_reviews=k), dt.date.today().isoformat())["p_30_reviews"] - shift), m)) for k in (0, 3, 5, 12)]
    return dict(name=idea.get("name"), start=round(start, 3), start_careful=careful(start, m), p=round(p, 3), careful=careful(p, m), target=target, reached=(careful(p, m) or 0) >= target, steps=steps, demo=demo,
                version=dict(tags=now["tags"][:10], price=now["price"], languages=now["languages"], multiplayer=bool(now.get("multiplayer"))), peers=peers(gs, now["tags"], now["price"], now["languages"]))


def improve_md(v: dict) -> str:
    L = [f"### Come renderla più forte: {v['name'] or 'idea'}", "", f"Oggi {fc.pct(v['start'])} previsto, {fc.pct(v['start_careful'])} prudente. Con questi cambi **{fc.pct(v['p'])} previsto, {fc.pct(v['careful'])} prudente** [STIMA]; obiettivo {fc.pct(v['target'])}: " + ("raggiunto." if v["reached"] else "**non raggiunto**."), ""]
    for x in v["steps"]:
        L.append(f"- **{x['what']}** (+{round(100 * x['gain'])} punti): {x['must']}." + (" Esempi: " + ", ".join(f"[{e['name']}](https://store.steampowered.com/app/{e['appid']}) ({fc.fmt(e['reviews'])})" for e in x["examples"]) + "." if x["examples"] else ""))
    if not v["steps"]:
        L.append("- Nessun cambio semplice la migliora: serve un'idea diversa, non un ritocco.")
    L.append("- **La demo decide:** " + ", ".join(f"{d['reviews']} recensioni {fc.pct(d['p'])}" for d in v["demo"]) + " (numeri prudenti). È un esame, non una leva: comprare o chiedere recensioni non cambia il gioco.")
    q = v["peers"]
    if q:
        L.append(f"- **Giochi simili dell'ultimo anno** ({' + '.join(q['tags'])}, prezzo e lingue vicini): {q['hits']} su {q['n']} oltre 30 recensioni a oggi, {fc.pct(q['rate'])} [FATTO]. Non è una promessa: nella prova i gruppi migliori l'anno dopo sono scesi di circa un terzo.")
    return "\n".join(L) + "\n"


def check_ideas(d: dict, names: dict[int, str]) -> list[str]:
    """What is missing before the ideas may be shown. Empty = ready."""
    bad, ideas = [], d.get("ideas") or []
    known = {v.lower() for v in names.values()}
    if len(ideas) != 5:
        bad.append(f"servono 5 idee, ce ne sono {len(ideas)}")
    if len(d.get("discarded") or []) < 10:
        bad.append("meno di 10 idee scartate con il motivo: le prime che vengono in mente sono quelle di tutti")
    for i in ideas:
        who = i.get("name") or i.get("id") or "?"
        for k in ("id", "name", "pitch", "pitch_en", "start", "tags", "price", "verbs", "loop", "hook", "clip", "why_us", "risk", "stop_if", "hours", "evidence", "clones", "web_search"):
            if not i.get(k):
                bad.append(f"{who}: manca `{k}`")
        if len((i.get("pitch") or "").split()) > 25:
            bad.append(f"{who}: il pitch supera le 25 parole")
        if i.get("start") and i["start"] not in ("mercato", "squadra", "idea grezza"):
            bad.append(f"{who}: `start` = mercato, squadra o idea grezza")
        lost = [t for t in i.get("tags") or [] if t.lower() not in known]
        if lost:
            bad.append(f"{who}: tag che Steam non ha: {', '.join(lost)}")
        if len(i.get("tags") or []) < 5:
            bad.append(f"{who}: almeno 5 tag Steam, i più importanti prima")
        ev = i.get("evidence") or []
        if sum(e.get("label") == "FATTO" and bool(e.get("source")) for e in ev) < 2:
            bad.append(f"{who}: servono almeno 2 prove [FATTO] con la fonte")
        if any(e.get("label") not in LABELS for e in ev):
            bad.append(f"{who}: ogni prova ha un'etichetta tra {', '.join(LABELS)}")
        cl = i.get("clones") or []
        if len(cl) < 3 or any(c.get("verdict") not in ("uguale", "vicino", "diverso") or not c.get("difference") for c in cl):
            bad.append(f"{who}: giudica almeno i 3 giochi più simili (uguale / vicino / diverso) e scrivi la differenza che un giocatore vede")
        if any(c.get("verdict") == "uguale" for c in cl):
            bad.append(f"{who}: esiste già un gioco uguale, cambia l'idea o scartala")
        h = i.get("hours") or []
        if len(h) != 2 or not all(isinstance(x, (int, float)) for x in h) or not 0 < h[0] <= h[1]:
            bad.append(f"{who}: `hours` = [minimo, massimo]")
    for a, b in itertools.combinations(ideas, 2):
        ta, tb = set((a.get("tags") or [])[:5]) - VAGUE, set((b.get("tags") or [])[:5]) - VAGUE
        if ta and tb and len(ta & tb) / len(ta | tb) > .5 and set(a.get("verbs") or []) & set(b.get("verbs") or []):
            bad.append(f"{a.get('name')} e {b.get('name')} sono la stessa idea: cambiane una")
    return bad


def capacity(p: dict) -> float | None:
    """Working hours of the team until the wanted release."""
    try:
        return float(p["people"]) * float(p["hours_week"]) * float(p["weeks"])
    except (KeyError, TypeError, ValueError):
        return None


def compare(d: dict, gr: dict, gs: list[dict]) -> list[dict]:
    p, m = d.get("team") or {}, fc.load_model()
    cap, out = capacity(p), []
    for i in d["ideas"]:
        o = idea_forecast(i, p.get("dev_games") or 0, p.get("dev_best") or 0)
        ratio = [round(h / cap, 2) for h in i["hours"]] if cap else None
        fits = None if not ratio else "ci sta" if ratio[1] <= 1 else "al limite" if ratio[0] <= 1 else "troppo grande"
        year = (o.get("money") or {}).get("year")
        out.append(dict(id=i["id"], name=i["name"], per_hour=round(year["mid"] / (sum(i["hours"]) / 2), 1) if year else None, p=o.get("p_30_reviews"), careful=careful(o.get("p_30_reviews"), m), better=improve(gs, i, d.get("target") or TARGET, p), copies_1y=o.get("copies_1y"), year=year, ground=fifth(gr, i["tags"], i["price"]), hours=i["hours"], ratio=ratio, fits=fits,
                        near=[c["name"] for c in i["clones"] if c["verdict"] == "vicino"]))
    order = {"ci sta": 0, None: 0, "al limite": 1, "troppo grande": 2}
    return sorted(out, key=lambda r: (order[r["fits"]], -(r["p"] or 0)))


def ideas_md(d: dict, rows: list[dict]) -> str:
    by, cap = {i["id"]: i for i in d["ideas"]}, capacity(d.get("team") or {})
    L = ["# Cinque idee", "", ("In ordine: prima quelle che la squadra riesce a finire, poi per probabilità" if cap else "**Mancano le ore della squadra:** la tabella non sa quali riuscite a finire. In ordine di probabilità") + " di superare 30 recensioni nel primo mese. **Il piano è uguale per tutte** (pagina attiva da 5 mesi, demo da 3, Next Fest): così la differenza viene dall'idea.", "",
         "| | Idea | Terreno [FATTO] | Probabilità [STIMA] | Versione più forte, prudente [STIMA] | Copie nel primo anno [STIMA] | Netto primo anno in $ [STIMA] | Ore" + (f" (ne avete {fc.fmt(round(cap))})" if cap else "") + " | $ per ora | Giochi vicini |", "|---|---|---|---|---|---|---|---|---|---|"]
    for n, r in enumerate(rows, 1):
        L.append(f"| {n} | **{r['name']}** | {str(r['ground']['place']) + '° quinto, ' + fc.pct(r['ground']['rate']) if r['ground'] else 'n/d'} | {fc.pct(r['p']) + ', prudente ' + fc.pct(r['careful']) if r['p'] is not None else 'n/d'} | {fc.pct(r['better']['careful'])} | {fc.rng(r['copies_1y'])} | {fc.rng(r['year'])} | {fc.fmt(r['hours'][0])}-{fc.fmt(r['hours'][1])}{' · ' + r['fits'] if r['fits'] else ''} | {str(r['per_hour']).replace('.', ',') if r['per_hour'] is not None else 'n/d'} | {', '.join(r['near']) or 'nessuno'} |")
    L += ["", "**Terreno** = tag e prezzo messi a confronto con i giochi usciti dopo: quante volte ce l'hanno fatta quelli dello stesso quinto (1° = migliore). **Probabilità** = la previsione completa, che conta anche piano, lingue e studio. **$ per ora** = netto centrale del primo anno diviso le ore centrali [STIMA]: quasi sempre è poco, serve a confrontare le idee."]
    low = [r["name"] for r in rows if not r["better"]["reached"]]
    goal = d.get("target") or TARGET
    L += ["", "**Prudente** = la previsione abbassata di quanto ha sbagliato sui giochi mai visti. " + (f"Obiettivo {fc.pct(goal)}: non ci arrivano nemmeno nella versione più forte " + ", ".join(low) + "." if low else f"Tutte arrivano all'obiettivo ({fc.pct(goal)}) nella versione più forte.")]
    ps = [r["p"] for r in rows if r["p"] is not None]
    if ps and max(ps) - min(ps) < .08:
        L += ["", "**Le probabilità sono troppo vicine per scegliere con quelle.** Decidete per ore, rischio e voglia di farla."]
    L += ["", "La previsione conosce genere, prezzo e lingue, non quanto sarà bello il gioco. Un'idea si sceglie con la prova rapida, non con questa tabella."]
    for r in rows:
        i = by[r["id"]]
        L += ["", f"## {i['name']}", "", f"**{i['pitch']}**", "", f"- **Nasce da:** {i['start']}", f"- **Cosa fai:** {', '.join(i['verbs'])}. {i['loop']}", f"- **Perché ci si ferma a guardarlo:** {i['hook']}", f"- **Il video da 5 secondi:** {i['clip']}",
              f"- **Perché voi:** {i['why_us']}", f"- **Tag:** {', '.join(i['tags'])} · **prezzo:** {i['price']} $", "- **Prove:**"]
        L += [f"  - {e['text']} [{e['label']}]" + (f" ({e['source']})" if e.get("source") else "") for e in i["evidence"]]
        L += ["- **Giochi simili:**"] + [f"  - {c['name']}: {c['verdict']}. {c['difference']}" for c in i["clones"]] + [f"  - ricerca web: {i['web_search']}"]
        L += [f"- **Rischio più grande:** {i['risk']}", f"- **Ci si ferma se:** {i['stop_if']}", "", improve_md(r["better"]).rstrip()]
    if d.get("discarded"):
        L += ["", "## Scartate", ""] + [f"- {x['idea']}: {x['why']}" for x in d["discarded"]]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- the chosen concept
CONCEPT = {   # key -> what it must contain
    "name": "titolo", "pitch": "una frase, massimo 25 parole", "pitch_en": "la stessa frase in inglese", "intent": "cosa prova chi gioca", "audience": "chi lo compra e cosa gioca oggi", "difference": "la cosa che nessun gioco vicino ha",
    "references": "2-3 giochi, ognuno con cosa prendere e cosa no", "genre": "genere principale", "loop_30s": "cosa si ripete ogni 30 secondi", "loop_10m": "cosa succede in 10 minuti", "session_end": "cosa fa finire bene una partita e tornare",
    "verbs": "verbo, tasto e sensazione", "win": "come si vince", "fail": "come si perde e cosa succede dopo", "progression": "cosa cresce tra una partita e l'altra", "content": "conteggi: livelli, nemici, oggetti, ore di gioco",
    "first_hour": "minuto per minuto, almeno 6 momenti", "clips": "almeno 5 momenti da registrare", "style": "stile visivo", "world": "tipo di mondo", "landmark": "il punto di riferimento", "camera": "inquadratura", "mood": "luce e atmosfera", "palette": "4-6 colori esadecimali",
    "audio": "ambiente, musica, suoni dei verbi", "slice": "il primo pezzo giocabile", "price": "prezzo in dollari", "tags": "tag Steam", "short_description": "descrizione breve in inglese, massimo 300 caratteri",
    "hours": "[minimo, massimo]", "milestones": "tappe con ore e cosa si deve vedere", "risks": "rischi con segnale e risposta", "out_of_scope": "cosa non si fa", "open_questions": "cosa deve decidere il proprietario"}
LISTS = {"references": 2, "verbs": 2, "first_hour": 6, "clips": 5, "palette": 4, "tags": 5, "milestones": 3, "risks": 3, "out_of_scope": 3}
STYLES = ("lowpoly", "toon", "stylized", "voxel", "realistic", "2d-pixel")


def check_concept(c: dict, names: dict[int, str], team: dict | None = None) -> list[str]:
    bad = [f"manca `{k}`: {v}" for k, v in CONCEPT.items() if not c.get(k)]
    bad += [f"`{k}`: almeno {n} voci" for k, n in LISTS.items() if c.get(k) and len(c[k]) < n]
    if len((c.get("pitch") or "").split()) > 25:
        bad.append("il pitch supera le 25 parole")
    if len(c.get("short_description") or "") > 300:
        bad.append("la descrizione breve supera i 300 caratteri di Steam")
    if c.get("style") and c["style"] not in STYLES:
        bad.append(f"`style` tra {', '.join(STYLES)} (gli stili di game-developer)")
    bad += [f"`verbs`: {v.get('verb', '?')} senza tasto o sensazione" for v in c.get("verbs") or [] if not (v.get("key") and v.get("feel"))]
    bad += [f"`risks`: \"{r.get('risk', '?')}\" senza segnale o risposta" for r in c.get("risks") or [] if not (r.get("signal") and r.get("answer"))]
    bad += [f"`palette`: {x} non è un colore esadecimale" for x in c.get("palette") or [] if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(x))]
    known = {v.lower() for v in names.values()}
    bad += [f"tag che Steam non ha: {t}" for t in c.get("tags") or [] if t.lower() not in known]
    h, m = c.get("hours") or [], c.get("milestones") or []
    if len(h) == 2 and m and all(isinstance(x.get("hours"), (int, float)) for x in m):
        tot = sum(x["hours"] for x in m)
        if not .85 * h[0] <= tot <= 1.15 * h[1]:
            bad.append(f"le tappe sommano {tot} ore, fuori dall'intervallo dichiarato {h[0]}-{h[1]}")
    cap = capacity(team or {})
    if cap and len(h) == 2 and h[0] > cap:
        bad.append(f"servono almeno {h[0]} ore e la squadra ne ha {round(cap)}: riduci il gioco prima di consegnarlo")
    return bad


def listed(v) -> str:
    return "\n".join(f"- {x}" for x in v) if isinstance(v, list) else str(v)


def concept_md(c: dict, o: dict | None, team: dict | None) -> str:
    cap = capacity(team or {})
    L = [f"# {c['name']}", "", f"**{c['pitch']}**", "", f"*{c['pitch_en']}*", "", "## In breve", "", f"- **Cosa prova chi gioca:** {c['intent']}", f"- **Per chi:** {c['audience']}", f"- **Cosa lo rende diverso:** {c['difference']}",
         f"- **Prezzo:** {c['price']} $ · **ore di lavoro:** {fc.fmt(c['hours'][0])}-{fc.fmt(c['hours'][1])} [STIMA]" + (f" su {fc.fmt(round(cap))} disponibili" if cap else "")]
    if o and o.get("mode") == "model":
        m = fc.load_model()
        L += [f"- **Previsione con un buon piano di lancio [STIMA]:** {fc.pct(o['p_30_reviews'])}, prudente **{fc.pct(careful(o['p_30_reviews'], m))}**, di superare 30 recensioni nel primo mese (giochi simili {fc.pct(o['similar']['share'])}); copie nel primo anno {fc.rng(o['copies_1y'])}"]
        t = team or {}
        g = dict(PLAN, name=c["name"], price=c["price"], tags=c["tags"], languages=c.get("languages") or 5, multiplayer=bool(c.get("multiplayer")), dev_games=t.get("dev_games") or 0, dev_best=t.get("dev_best") or 0)
        L += ["- **Esame della demo (numeri prudenti) [STIMA]:** " + ", ".join(f"{k} recensioni {fc.pct(careful(fc.predict(m, dict(g, demo_reviews=k), dt.date.today().isoformat())['p_30_reviews'], m))}" for k in (0, 3, 5, 12))]
    L += ["", "## Da chi impara", ""] + [f"- **{r['name']}**: prendere {r['take']}; evitare {r['avoid']}" for r in c["references"]]
    L += ["", "## Il gioco", "", f"- **Ogni 30 secondi:** {c['loop_30s']}", f"- **In 10 minuti:** {c['loop_10m']}", f"- **Fine partita:** {c['session_end']}", f"- **Vittoria:** {c['win']}", f"- **Sconfitta:** {c['fail']}", f"- **Cosa cresce:** {c['progression']}", "",
          "| Verbo | Tasto | Sensazione |", "|---|---|---|"] + [f"| {v['verb']} | {v['key']} | {v['feel']} |" for v in c["verbs"]]
    L += ["", "## Quanto contenuto", "", "\n".join(f"- {k}: {v}" for k, v in c["content"].items()) if isinstance(c["content"], dict) else listed(c["content"]), "", "## La prima ora", "", listed(c["first_hour"]), "", "## Momenti da registrare", "", listed(c["clips"]),
          "", "## Aspetto e suono", "", f"- **Stile:** {c['style']} · **mondo:** {c['world']} · **inquadratura:** {c['camera']}", f"- **Punto di riferimento:** {c['landmark']}", f"- **Atmosfera:** {c['mood']}", f"- **Colori:** {', '.join(c['palette'])}", f"- **Suono:** {c['audio']}",
          "", "## Il primo pezzo giocabile", "", listed(c["slice"]), "", "## Tappe", "", "| Tappa | Ore | Cosa si deve vedere |", "|---|---|---|"] + [f"| {m['name']} | {m['hours']} | {m['proof']} |" for m in c["milestones"]]
    L += ["", "## Rischi", "", "| Rischio | Segnale | Cosa si fa |", "|---|---|---|"] + [f"| {r['risk']} | {r['signal']} | {r['answer']} |" for r in c["risks"]]
    L += ["", "## Non si fa", "", listed(c["out_of_scope"]), "", "## Per la pagina Steam", "", f"> {c['short_description']}", "", f"Tag: {', '.join(c['tags'])}", "", "## Da decidere insieme", "", listed(c["open_questions"])]
    return "\n".join(L) + "\n"


def gdd_draft(c: dict, team: dict | None) -> str:
    """The same content in the layout of game-developer's gdd-template.md. `draft`: its interview confirms it and asks the production questions."""
    q = lambda s: str(s).replace("\n", " ")  # noqa: E731
    engine = (team or {}).get("engine")
    L = ["---", "status: draft", f"genre: {q(c['genre'])}"] + ([f"engine: {engine}"] if engine else []) + [f"style: {c['style']}", f"world: {q(c['world'])}", f"landmark: \"{q(c['landmark'])}\"", f"camera: {q(c['camera'])}", "platform: pc", "phase: gdd", "sold: yes", "verbs:"]
    L += [f"  - {q(v['verb'])}" for v in c["verbs"]] + ["---", "", f"# {c['name']}", "", "> Bozza scritta da `game-launch-strategist` (generatore di idee). Tutto ciò che segue è *inferito*: va confermato nell'intervista di `game-developer`."
                                                        + ("" if engine else " Motore, cartella dei contenuti e modalità di lavoro restano da chiedere."), "",
          "## Intent", c["pitch"], "", c["intent"], "", "## References"] + [f"- {r['name']}: prendere {r['take']}; evitare {r['avoid']}" for r in c["references"]]
    L += ["", "## Loop", f"Ogni 30 secondi: {c['loop_30s']}", f"Ogni 10 minuti: {c['loop_10m']}", f"Fine partita: {c['session_end']}", f"Progressione: {c['progression']}", "", "## Win / fail", f"Win: {c['win']}", f"Fail: {c['fail']}", "", "## Camera / controls", f"Camera: {c['camera']}"]
    L += [f"{v['verb']}: {v['key']} ({v['feel']})" for v in c["verbs"]] + ["", "## Palette"] + [f"- {x}" for x in c["palette"]] + [f"Mood: {c['mood']}", f"Audio: {c['audio']}", "", "## Slice", listed(c["slice"]), "", "## First hour", listed(c["first_hour"]),
          "", "## Content (whole game)", "\n".join(f"- {k}: {v}" for k, v in c["content"].items()) if isinstance(c["content"], dict) else listed(c["content"]), "", "## Risks"] + [f"- {r['risk']} | segnale: {r['signal']} | risposta: {r['answer']}" for r in c["risks"]]
    return "\n".join(L + ["", "## Out of scope", listed(c["out_of_scope"]), "", "## Open questions", listed(c["open_questions"])]) + "\n"


# ---------------------------------------------------------------- the quick test
TESTS = [   # thresholds are a choice of this skill [OPINIONE], fixed before looking at any result
    dict(key="racconto", day="1", what="Mostra il pitch e un'immagine a persone che giocano al genere e non ti conoscono. Il giorno dopo chiedi di che gioco si trattava.", yes="lo ripete giusto con parole sue", need=15, go=.6, stop=.35),
    dict(key="gesto", day="2-4", what="Prototipo del solo gesto principale, con forme grezze e senza menu. Prova dal vivo o in chiamata, senza aiutare.", yes="continua da solo dopo che gli hai detto che può smettere", need=8, go=.6, stop=.35),
    dict(key="scelta", day="5", what="Metti il pitch accanto a due giochi simili appena usciti, senza dire qual è il tuo. Quale proveresti?", yes="sceglie il tuo", need=15, go=.4, stop=.2),
]


def wilson(k: int, n: int, z: float = 1.28) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def test_verdict(t: dict) -> dict:
    rows = []
    for s in t["steps"]:
        k, n = s.get("yes_count") or 0, s.get("asked") or 0
        share = k / n if n else None
        state = "da fare" if not n else "poche persone" if n < s["need"] else "passata" if share >= s["go"] else "fallita" if share < s["stop"] else "incerta"
        rows.append(dict(key=s["key"], state=state, yes=k, asked=n, share=round(share, 2) if n else None, range=[round(x, 2) for x in wilson(k, n)] if n else None, go=s["go"], stop=s["stop"], need=s["need"]))
    st = [r["state"] for r in rows]
    if "fallita" in st:
        call = "fermati: una prova è sotto la soglia fissata prima. Cambia idea o cambia il punto che non ha funzionato, poi ripeti quella prova"
    elif all(s == "passata" for s in st):
        call = "avanti: tutte le prove hanno superato la soglia. Non garantisce le vendite, dice che vale la pena fare il primo pezzo giocabile"
    elif "da fare" in st or "poche persone" in st:
        call = "non ancora: mancano prove o persone"
    else:
        call = "incerto: cambia una cosa sola e ripeti la prova incerta con persone nuove"
    return dict(idea=t.get("idea"), call=call, rows=rows)


def run_test(a) -> str:
    path = os.path.join(a.launch_dir, "_raw", "idea_test.json")
    if a.step == "init":
        if os.path.exists(path):
            raise SystemExit(f"{path} esiste già: le soglie non si cambiano a prova iniziata. Rinomina il file per un'altra idea")
        t = dict(idea=a.name or "", fixed_on=a.today, steps=TESTS)
        write_json(t, path)
        L = [f"# Prova rapida: {t['idea']}", "", f"Cinque giorni. Soglie fissate il {a.today}, prima di vedere i risultati [OPINIONE].", ""]
        for s in t["steps"]:
            L += [f"## Giorno {s['day']}: {s['key']}", "", s["what"], "", f"- Conta un sì quando: {s['yes']}", f"- Servono {s['need']} persone. Avanti da {fc.pct(s['go'])} in su, stop sotto {fc.pct(s['stop'])}", ""]
        text = "\n".join(L + ["Amici e parenti non contano. Chi ha già risposto non risponde due volte.", ""])
        out = os.path.join(a.launch_dir, "idea", "prova-rapida.md")
    else:
        t = load_json(path)
        if a.step == "record":
            s = next((x for x in t["steps"] if x["key"] == a.key), None)
            if not s or a.yes is None or not a.asked or not 0 <= a.yes <= a.asked:
                raise SystemExit("serve --key racconto|gesto|scelta con --yes e --asked (sì non più dei chiesti)")
            s["yes_count"], s["asked"] = (s.get("yes_count") or 0) + a.yes, (s.get("asked") or 0) + a.asked
            t.setdefault("log", []).append(dict(day=a.today, key=a.key, yes=a.yes, asked=a.asked, note=a.note or ""))
            write_json(t, path)
        v = test_verdict(t)
        L = [f"# Esito della prova rapida: {v['idea']}", "", f"**{v['call'].capitalize()}.**", "", "| Prova | Sì | Quota | Potrebbe essere | Avanti da | Stop sotto | Stato |", "|---|---|---|---|---|---|---|"]
        L += [f"| {r['key']} | {r['yes']} su {r['asked']} | {fc.pct(r['share']) if r['asked'] else 'n/d'} | {fc.pct(r['range'][0]) + ' - ' + fc.pct(r['range'][1]) if r['asked'] else 'n/d'} | {fc.pct(r['go'])} | {fc.pct(r['stop'])} | {r['state']} |" for r in v["rows"]]
        text = "\n".join(L + ["", "Con così poche persone il valore vero può stare in tutto l'intervallo \"potrebbe essere\".", ""])
        out = os.path.join(a.launch_dir, "idea", "prova-rapida-esito.md")
    save(text, out)
    return text


def save(text: str, path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db"); ap.add_argument("--today", default=dt.date.today().isoformat()); ap.add_argument("--launch-dir", default="launch")
    s = ap.add_subparsers(dest="cmd", required=True)
    m = s.add_parser("market"); m.add_argument("--tags", nargs="*", default=[]); m.add_argument("--avoid", nargs="*", default=[]); m.add_argument("--price-max", type=float); m.add_argument("--top", type=int, default=25)
    p = s.add_parser("position"); p.add_argument("--tags", nargs="+", required=True); p.add_argument("--price", type=float)
    k = s.add_parser("sparks"); k.add_argument("--n", type=int, default=30); k.add_argument("--seed", type=int, default=1); k.add_argument("--love", nargs="*", default=[]); k.add_argument("--avoid", nargs="*", default=[])
    c = s.add_parser("clones"); c.add_argument("--pitch", required=True); c.add_argument("--tags", nargs="+", required=True); c.add_argument("--name"); c.add_argument("--top", type=int, default=12)
    for x in ("check", "compare"):
        s.add_parser(x).add_argument("--ideas")
    v = s.add_parser("improve"); v.add_argument("--id"); v.add_argument("--ideas"); v.add_argument("--tags", nargs="*"); v.add_argument("--price", type=float); v.add_argument("--languages", type=int); v.add_argument("--target", type=float)
    s.add_parser("concept").add_argument("--concept")
    t = s.add_parser("test"); t.add_argument("step", choices=["init", "record", "verdict"]); t.add_argument("--name"); t.add_argument("--key"); t.add_argument("--yes", type=int); t.add_argument("--asked", type=int); t.add_argument("--note")
    a = ap.parse_args(argv)
    raw, out = os.path.join(a.launch_dir, "_raw"), os.path.join(a.launch_dir, "idea")
    if a.cmd == "test":
        print(run_test(a))
        return 0
    db = sb.open_db(a.db)
    if a.cmd == "market":
        r = market(db, a.tags, a.price_max, a.top, a.avoid)
        write_json(r, os.path.join(raw, "idea_market.json"))
        text = market_md(r)
        save(text, os.path.join(out, "mercato.md"))
        print(text)
    elif a.cmd == "position":
        print(json.dumps(position(db, a.tags, a.price), ensure_ascii=False, indent=1))
    elif a.cmd == "sparks":
        r = sparks(db, a.n, a.seed, a.love, a.avoid)
        write_json(r, os.path.join(raw, "idea_sparks.json"))
        for x in r:
            print(f"{x['card']:>2}. {' + '.join(x['gap'])} ({x['gap_lift']}×) con {x['rare']}\n    {x['lens']}\n    gancio vero: {x['hook']['name']} ({x['hook']['reviews']} rec.): {x['hook']['about']}")
    elif a.cmd == "improve":
        path = a.ideas or os.path.join(raw, "ideas.json")
        d = load_json(path) if os.path.exists(path) else {}
        i = next((x for x in d.get("ideas") or [] if x.get("id") == a.id), None) if a.id else dict(name="idea", tags=a.tags, price=a.price, languages=a.languages) if a.tags else None
        if not i:
            raise SystemExit("serve --id di un'idea in ideas.json, oppure --tags")
        r = improve([g for g in games(db, tag_names(db)) if g["small"]], i, a.target or d.get("target") or TARGET, d.get("team"))
        write_json(r, os.path.join(raw, f"idea_improve_{a.id or 'tags'}.json"))
        print(improve_md(r))
    elif a.cmd == "clones":
        upcoming(db, a.today)
        r = clones(db, a.pitch, a.tags, a.name, a.top)
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        d = load_json(getattr(a, "ideas", None) or os.path.join(raw, "ideas.json")) if a.cmd != "concept" else load_json(a.concept or os.path.join(raw, "concept.json"))
        names = tag_names(db)
        ideas_file = os.path.join(raw, "ideas.json")
        team = d.get("team") or (load_json(ideas_file).get("team") if os.path.exists(ideas_file) else None)
        bad = check_concept(d, names, team) if a.cmd == "concept" else check_ideas(d, names)
        if bad:
            print("Da sistemare prima di mostrarlo:\n" + "\n".join("- " + x for x in bad))
            return 1
        if a.cmd == "check":
            print("Le cinque idee sono complete.")
        elif a.cmd == "compare":
            small = [g for g in games(db, names) if g["small"]]
            rows = compare(d, ground(small), small)
            write_json(rows, os.path.join(raw, "ideas_compare.json"))
            text = ideas_md(d, rows)
            save(text, os.path.join(out, "idee.md"))
            print(text)
        else:
            t = team or {}
            save(concept_md(d, idea_forecast(d, t.get("dev_games") or 0, t.get("dev_best") or 0), team), os.path.join(out, "concept.md"))
            save(gdd_draft(d, team), os.path.join(out, "GDD-bozza.md"))
            print(f"scritti {os.path.join(out, 'concept.md')} e {os.path.join(out, 'GDD-bozza.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
