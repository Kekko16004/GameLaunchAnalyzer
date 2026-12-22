"""What to make and where to send it: the two lists behind the pages «Contenuti» and «Dove mandarlo» of app.py.

Contents: a fixed, short list of what a small PC game needs (store images, trailer, texts, press kit...), each due before the page, the
demo or the release; plus the clips of the game and a posting calendar that fits the hours the person really has. One clip goes on
TikTok, Shorts and Reels the same day. The texts on the clips come from the game (launch/clips.json): when they are
missing the calendar says so and nothing generic is put in their place. Real numbers of the posts (social_posts.csv) decide what comes back.

Places: Steam's own events (steam_events.py), showcases, third-party fests, press, creators and communities (promo_events.py), publishers
(publisher_scout.py), the project's creators.csv and the places added by hand. Each one says how realistic it is and why, what is missing
today, the deadline and whether that deadline is published or only usual, and keeps its state: to send, sent, answer.
Nothing is ever sent from here: `message()` writes a text to copy, with [brackets] where a fact is missing.

State, in launch/percorso.json:  dates {page, demo} + release · hours (a week, for contents) · facts {studio, team, country, email, steam,
trailer, demo_link, press_kit} · made {content id: date} · sent {place: {state, on, note}} · places [added by hand] · clips {id: date recorded}
"""
from __future__ import annotations

import datetime as dt
import os
import re
import secrets

import promo_events as pe
import publisher_scout as ps
import social_content as sc
import steam_events as se
from common import load_json, write_json

HERE = os.path.dirname(os.path.abspath(__file__))
CONTENTS, OUTLETS = os.path.join(HERE, "data", "contents.json"), os.path.join(HERE, "data", "outlets.json")
VIDEO = ("tiktok", "youtube_shorts", "instagram")
PLATFORM = dict(sc.PLAT_IT, x="X")
HOURS_PER_CLIP = 1.5            # [STIMA] of this skill: record, edit, post on three platforms, write the numbers the day after
WEEKS = 8
DAYS = {1: [3], 2: [1, 5], 3: [1, 3, 5]}
STATES = ("mandato", "si", "no", "scartato")
FACTS = ("studio", "team", "country", "email", "steam", "trailer", "demo_link", "press_kit")
GROUPS = dict(steam="Eventi di Steam", showcase="Showcase online", fest="Festival di altri su Steam", italia="Italia", stampa="Stampa e siti", creator="Creator e curatori", community="Community", publisher="Publisher", mio="Aggiunti da te")
KIND_GROUP = dict(showcase="showcase", steam_fest_3rd="fest", itch="community", reddit_recurring="community", stream="creator", newsletter="creator", italian="italia", press="stampa", trailer_channel="stampa", creator_platform="creator", creator="creator", fund="italia")
NEED = dict(steam_page="pagina Steam", itch_page="pagina itch.io", demo="demo pubblica", build="build da provare", trailer="trailer", gameplay_video="video di gioco", press_kit="press kit", key="chiavi del gioco", unreleased="gioco non ancora uscito", released="gioco uscito")
WAITS = dict(steam_page="page", itch_page="demo", demo="demo", build="demo", released="release")                  # what a place asks -> the date that brings it
MAKES = dict(trailer="trailer", gameplay_video="gioco30", press_kit="presskit")       # what a place asks -> the content that covers it


def day(x) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(x)[:10]) if x else None
    except ValueError:
        return None


def as_dict(x) -> dict:
    """What a hand-edited file holds where a table is expected: the table, or nothing."""
    return x if isinstance(x, dict) else {}


def as_list(x) -> list:
    return x if isinstance(x, list) else []


def suggest(p, d: dict, winner: dict) -> dict:
    """From the release backwards: the demo online as long as in the games that made it, the page two months before the demo."""
    if not d["release"] or d["release"] <= p.today or d["page"] or d["demo"]:
        return {}
    demo = d["release"] - dt.timedelta(days=int(winner["demo_days"]))
    page = demo - dt.timedelta(days=60)
    return dict(page=page.isoformat(), demo=demo.isoformat()) if page > p.today else {}


def dates(p, release: dt.date | None) -> dict:
    d, reg = as_dict(p.own.get("dates")), p.json("clips.json")
    back = lambda n: p.today - dt.timedelta(days=int(n)) if isinstance(n, (int, float)) and n > 0 else None  # noqa: E731
    return dict(page=day(d.get("page")) or back(p.pre.get("news_days")) or day(reg.get("page_live")), demo=day(d.get("demo")) or back(p.pre.get("demo_days")), release=release)


def date_notes(d: dict, today: dt.date, winner: dict) -> list[str]:
    """What does not fit in the three dates, in one line each."""
    out, pg, dm, rl = [], d["page"], d["demo"], d["release"]
    if pg and rl and (rl - pg).days < 14:
        out.append("Steam vuole la pagina pubblica almeno due settimane prima dell'uscita.")
    elif pg and rl and (rl - pg).days < winner["news_days"]:
        out.append(f"Fra pagina e uscita ci sono {(rl - pg).days} giorni. Chi ce la fa di solito ne ha almeno {winner['news_days']}.")
    if dm and rl and dm < rl and (rl - dm).days < winner["demo_days"]:
        out.append(f"La demo resterebbe online {(rl - dm).days} giorni prima dell'uscita. Chi ce la fa di solito arriva a {winner['demo_days']}.")
    if dm and rl and dm >= rl:
        out.append("La demo viene dopo l'uscita: così non porta wishlist.")
    if pg and dm and dm < pg:
        out.append("La demo viene prima della pagina Steam: serve prima la pagina.")
    if rl:
        for e in se.load().get("events", []):
            a, b = day(e.get("start")), day(e.get("end"))
            if e["kind"] in ("seasonal_sale", "next_fest") and a and b and a - dt.timedelta(days=2) <= rl <= b:
                out.append(f"L'uscita cade durante {e['name']}: il negozio è occupato, meglio spostarla.")
    return out


# ---------------------------------------------------------------- contents
def item_list(p, d: dict) -> list[dict]:
    made, out = as_dict(p.own.get("made")), []
    kit = p.json("store_kit.json")
    for c in load_json(CONTENTS)["items"]:
        base = d[c["before"]]
        due = base - dt.timedelta(days=c["days"]) if base else None
        done = made.get(c["id"])
        auto = c["id"] == "testi" and bool(as_dict(kit.get("steam")).get("fields"))
        out.append(dict({k: c.get(k) for k in ("id", "group", "title", "spec", "why", "owner", "before", "source")}, due=due and due.isoformat(), done=bool(done) or auto, on=done, late=bool(due and due < p.today and not (done or auto))))
    return out


def clip_list(p) -> list[dict]:
    """The clips of the game: the registry when there is one, else the moments of the concept, still without texts."""
    seen, reg, out = as_dict(p.own.get("clips")), p.json("clips.json"), []
    if reg.get("clips"):
        for c in as_list(reg["clips"]):
            if isinstance(c, dict) and c.get("id") and c.get("status") != "retired":
                rec = as_dict(c.get("record"))
                out.append(dict(id=str(c["id"]), title=str(c.get("title") or c["id"]), hooks=[str(h) for h in as_list(c.get("hooks"))], caption=str(c.get("caption") or ""), reddit=str(c.get("reddit_title") or ""), how=" ".join(str(rec[k]) for k in ("scene", "how", "setup") if rec.get(k)),
                                shots=[dict(t=str(s.get("t") or ""), screen=str(s.get("screen") or "")) for s in as_list(c.get("shots")) if isinstance(s, dict)], length=c.get("length_s"), recorded=str(c.get("status")) in ("recorded", "posted") or str(c["id"]) in seen))
    else:
        for n, t in enumerate(as_list(p.concept.get("clips")), 1):
            out.append(dict(id=f"C{n:02d}", title=str(t), hooks=[], caption="", reddit="", how="", shots=[], length=None, recorded=f"C{n:02d}" in seen))
    return out


def rhythm(hours) -> dict:
    """How many clips fit in the hours the person has. Never more than three a week."""
    h = hours if isinstance(hours, (int, float)) and hours > 0 else 3
    n = min(3, int(h / HOURS_PER_CLIP + 1e-9))
    return dict(hours=h, said=bool(hours), clips=n, every_two_weeks=n == 0, posts=max(n, .5) * len(VIDEO), used=round(max(n, .5) * HOURS_PER_CLIP, 1))


def cta(d: dict, on: dt.date, name: str) -> str:
    if d["release"] and on >= d["release"]:
        return f"{name} is out now on Steam"
    if d["demo"] and on >= d["demo"]:
        return "Free demo on Steam"
    if d["page"] and on >= d["page"]:
        return "Wishlist on Steam"
    return "Follow: the Steam page is coming"


def make_calendar(p, release: dt.date | None, tags: list[str], weeks: int = WEEKS) -> dict:
    """The next weeks of posts, in the format of social_content.py (one row per platform), so the older pages read it too."""
    d, clips = dates(p, release), [c for c in clip_list(p)]
    if not clips:
        raise ValueError("mancano le clip da registrare: arrivano con il concept")
    if not d["page"]:
        raise ValueError("prima serve la data della pagina Steam: i post partono da lì")
    r, learned = rhythm(p.own.get("hours")), sc.learn(sc.read_posts(p.path("social_posts.csv")))
    weight = sc.learned_weights(learned)
    good = {x["key"]: x["lift"] for x in learned["by_hook"] if x["n"] >= 2 and x["lift"] >= 1.3}
    old = as_list(p.json("_raw/social_plan.json").get("posts"))
    kept = [x for x in old if isinstance(x, dict) and (x.get("date") or "") < p.today.isoformat() and "clip" in x]
    start = p.today + dt.timedelta(days=(7 - p.today.weekday()) % 7)
    if d["page"] > start:                                                  # before the page a clip has nothing to point to; Valve: open the page when you start talking
        start = d["page"] - dt.timedelta(days=d["page"].weekday())
    used, posts = {}, []
    reg = [x["sub"] for x in as_list(p.json("clips.json").get("reddit")) if isinstance(x, dict) and x.get("sub")]
    subs = reg or [x["sub"] for x in sc.subreddit_queue(sc.load_db(), tags) if x["sub"] not in ("r/gaming", "r/playmygame")]     # the first removes most posts by developers, the second wants a build to play
    for w in range(weeks):
        monday, week = start + dt.timedelta(days=7 * w), []
        for k in DAYS[max(1, r["clips"])] if not (r["every_two_weeks"] and w % 2) else []:
            on = monday + dt.timedelta(days=k)
            if on < d["page"]:
                continue
            c = min(clips, key=lambda c: (used.get(c["id"], 0) / weight.get(c["id"], 1.0), clips.index(c)))
            i, n = used.get(c["id"], 0), len(c["hooks"])
            used[c["id"]] = i + 1
            win = next((j for j in range(n) if f"{c['id']}-{chr(65 + j)}" in good), None)
            j = win if win is not None else i % n if n else None
            week.append(c)
            for pl in VIDEO:
                posts.append(dict(date=on.isoformat(), platform=pl, clip=c["id"], moment=c["id"], moment_label=c["title"], hook=f"{c['id']}-{chr(65 + j)}" if n else None, hook_a=c["hooks"][j] if n else "", hook_b=c["hooks"][(j + 1) % n] if n > 1 else "", caption=c["caption"], cta=cta(d, on, p.name), length="15-30 s"))
        on = monday + dt.timedelta(days=2)
        if week and w % 2 == 0 and d["page"] and on >= d["page"]:           # Reddit once every two weeks, one community at a time
            c = week[0]
            posts.append(dict(date=on.isoformat(), platform="reddit", clip=c["id"], moment=c["id"], moment_label=c["title"], hook=None, hook_a=c["reddit"], hook_b="", caption="", subreddit=subs[(w // 2) % len(subs)], cta="", length="15-30 s"))
    pl = dict(generated_on=p.today.isoformat(), start=start.isoformat(), weeks=weeks, by="app", per_week={v: r["clips"] or .5 for v in VIDEO}, posts=kept + posts, rules={}, learned=bool(weight or good), steam_live=d["page"] and d["page"].isoformat(), itch_live=None, evidence_date=None, note=None)
    p.writable("_raw/social_plan.json")
    if old and p.json("_raw/social_plan.json").get("by") != "app":          # a plan written by hand or by social_content.py: kept beside
        os.replace(p.path("_raw/social_plan.json"), p.path(f"_raw/social_plan-{p.today.isoformat()}.json"))
    write_json(pl, p.path("_raw/social_plan.json"))
    return pl


def post_list(p) -> list[dict]:
    """The calendar, one line per clip and day with its platforms, and the numbers already written."""
    logged = {(r.get("date"), r.get("platform"), r.get("clip") or r.get("moment")): r for r in sc.read_posts(p.path("social_posts.csv"))}
    out: dict = {}
    for x in as_list(p.json("_raw/social_plan.json").get("posts")):
        if not isinstance(x, dict) or not day(x.get("date")):
            continue
        c, pl = str(x.get("clip") or x.get("moment") or ""), str(x.get("platform") or "")
        g = out.setdefault(f"{x['date']}|{c}|{'reddit' if pl == 'reddit' else 'video'}", dict(date=x["date"], clip=c, title=str(x.get("moment_label") or x.get("title") or x.get("text") or c), hook=x.get("hook"), text="" if x.get("generic") else str(x.get("hook_a") or ""), other="" if x.get("generic") else str(x.get("hook_b") or ""), caption=str(x.get("caption") or ""), cta=str(x.get("cta") or ""), sub=x.get("subreddit"), platforms=[]))
        r = logged.get((x["date"], pl, c))
        g["platforms"].append(dict(id=pl, name=PLATFORM.get(pl, pl), done=bool(r), views=sc.num((r or {}).get("views")), wishlists=sc.num((r or {}).get("wishlists_delta"))))
    return [dict(g, id=k, done=all(x["done"] for x in g["platforms"]), late=g["date"] < p.today.isoformat() and not any(x["done"] for x in g["platforms"])) for k, g in sorted(out.items())]


def contents(p, release: dt.date | None, winner: dict) -> dict:
    d, posts, clips = dates(p, release), post_list(p), clip_list(p)
    ln = sc.learn(sc.read_posts(p.path("social_posts.csv")))
    name = {c["id"]: c["title"] for c in clips}
    say = lambda r: (name.get(r["key"], r["key"]) if r["field"] in ("moment", "clip") else next((f"testo «{h}»" for c in clips for j, h in enumerate(c["hooks"]) if f"{c['id']}-{chr(65 + j)}" == r["key"]), r["key"]))  # noqa: E731
    uniq = lambda rs: list({say(r): dict(what=say(r), lift=r["lift"], n=r["n"]) for r in rs if r["field"] != "format"}.values())  # noqa: E731
    return dict(dates={k: v and v.isoformat() for k, v in d.items()}, date_notes=date_notes(d, p.today, winner), suggest=suggest(p, d, winner), rhythm=rhythm(p.own.get("hours")), items=item_list(p, d), clips=clips, posts=posts,
                evidence=load_json(CONTENTS)["evidence"], learned=dict(n=ln["n"], few=ln["warnings"], platforms=[dict(x, name=PLATFORM.get(x["platform"], x["platform"])) for x in ln["platforms"]], good=uniq(ln["winners"]), bad=uniq(ln["losers"])))


def log_post(p, pid: str, numbers: dict | None, done: bool = True):
    """A post is out (or its numbers arrived). Rows go to social_posts.csv, the file the learning reads."""
    g = next((x for x in post_list(p) if x["id"] == pid), None)
    if not g:
        raise ValueError("post non trovato: il calendario è cambiato, ricarica la pagina")
    if numbers is not None and not isinstance(numbers, dict):
        raise ValueError("numeri non validi")
    rows, path = sc.read_posts(p.path("social_posts.csv")), p.path("social_posts.csv")
    if os.path.exists(path) and os.path.getsize(path) > 60 and not (rows and "platform" in rows[0]):
        raise ValueError("social_posts.csv non si legge: correggilo prima, così non si perde niente")
    key = lambda r: (r.get("date"), r.get("platform"), r.get("clip") or r.get("moment"))  # noqa: E731
    mine = {(g["date"], x["id"], g["clip"]) for x in g["platforms"]}
    if not done:
        if any(key(r) in mine and any(r.get(k) for k in ("views", "likes", "wishlists_delta", "url")) for r in rows):
            raise ValueError("questo post ha già dei numeri: resta segnato come pubblicato")
        return sc.write_posts(path, [r for r in rows if key(r) not in mine])
    for x in g["platforms"]:
        n = (numbers or {}).get(x["id"]) or {}
        for v in n.values():
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v < 1e10):
                raise ValueError("serve un numero")
        r = next((r for r in rows if key(r) == (g["date"], x["id"], g["clip"])), None)
        if r is None:
            r = dict(date=g["date"], platform=x["id"], moment=g["clip"], clip=g["clip"], hook=g["hook"] or "", notes="dall'app")
            rows.append(r)
        for k, col in (("views", "views"), ("wishlists", "wishlists_delta")):
            if n.get(k) is not None:
                r[col] = f"{n[k]:.0f}"
    sc.write_posts(path, rows)


# ---------------------------------------------------------------- places
def ready(p, d: dict, at: dt.date | None = None) -> set[str]:
    """What the game has at a date (default today)."""
    at, made, f = at or p.today, as_dict(p.own.get("made")), as_dict(p.own.get("facts"))
    has = {k for k, c in MAKES.items() if made.get(c)} | {k for k in ("trailer", "press_kit") if f.get(k)}
    has |= {"steam_page"} if d["page"] and d["page"] <= at else set()
    has |= {"demo", "build", "itch_page"} if d["demo"] and d["demo"] <= at else set()
    has |= {"released", "key"} if d["release"] and d["release"] <= at else {"unreleased"}
    return has


def places(p, release: dt.date | None, tags: list[str], price=None, multiplayer=False) -> dict:
    d, facts, sent, rows = dates(p, release), as_dict(p.own.get("facts")), as_dict(p.own.get("sent")), []
    has, today = ready(p, d), p.today
    iso = lambda x: x and x.isoformat()  # noqa: E731

    def add(key, group, name, **k):
        s = as_dict(sent.get(key))
        need = [r for r in k.pop("requires", None) or [] if r in NEED]
        first = k.pop("first", None)
        missing = [first] if first else [NEED[r] for r in need if r not in has]
        opens = day(k.get("frm"))
        if not k.get("deadline") and k.get("frm"):                       # always open: it starts for you when the thing they ask for is out
            opens = max([opens] + [d[w] for r, w in WAITS.items() if r in need and r not in has and d.get(w)])
            k["frm"] = opens.isoformat()
        seen = not k.get("estimated") or bool(opens)                     # a call nobody has published yet cannot be answered today
        rows.append(dict(dict(key=key, group=group, name=name, deadline=None, estimated=False, start=None, frm=None, cost=None, chance=None, why=None, note=None, url=None, contact=None, reach=None, priority="bassa", source=None, read_on=None), **k,
                         needs=[NEED[r] for r in need], missing=missing, now=not missing and seen and not (opens and opens > today), state=s.get("state"), on=s.get("on"), said=s.get("note") or "", chase=chase(group, s, today)))
    if d["page"] and d["release"]:
        # one Next Fest only: the last one that ends before the release and after the demo is out
        fests = [e for e in se.load().get("events", []) if e["kind"] == "next_fest" and day(e.get("start")) and day(e["start"]) > today and (not day(e.get("registration_deadline")) or day(e["registration_deadline"]) >= today) and day(e["end"]) < d["release"] and d["demo"] and d["demo"] <= day(e["start"])]
        for n, e in enumerate(fests):
            best = n == len(fests) - 1
            add(e["key"], "steam", e["name"], start=e["start"], deadline=e.get("registration_deadline"), estimated=False, requires=["steam_page", "demo", "unreleased"], cost="gratis", chance="alta", priority="alta" if best else "bassa", url=e.get("source") or se.URL, source=e.get("source") or se.URL, read_on=e.get("read_on"),
                why="Entra chi si iscrive in tempo con una demo funzionante." if best else "Si può fare un solo Next Fest: conviene l'ultimo prima dell'uscita, con la demo già provata.")
        for e in se.load().get("events", []):
            if e["kind"] == "themed_fest" and day(e.get("start")) and day(e["start"]) > max(today, d["page"]) and se.fest_match(e, tags, False):
                add(e["key"], "steam", e["name"], start=e["start"], deadline=e.get("registration_deadline") or iso(day(e["start"]) - dt.timedelta(days=42)), estimated=not e.get("registration_deadline"), requires=["steam_page"], cost="gratis", chance="media", priority="media", url=e.get("source") or se.URL, source=e.get("source") or se.URL, read_on=e.get("read_on"),
                    why="Il tema tocca i tuoi tag. L'invito arriva in Steamworks.")
    tl = pe.Timeline(page=d["page"], itch=d["demo"], demo=d["demo"], launch=d["release"], ea=False, country=facts.get("country"), eligible=[x for x in as_list(p.own.get("eligible")) if isinstance(x, str)])
    ev, out = pe.load_fallback(), load_json(OUTLETS)
    ev = dict(ev, events=ev["events"] + out["events"])
    by = {e["key"]: e for e in ev["events"]}
    res = pe.plan(ev, today, tl, tags, to=max(today + dt.timedelta(days=365), (d["release"] or today) + dt.timedelta(days=60)))
    taken, left = {}, {}
    for r in sorted(res["matches"], key=lambda r: r["deadline"] or ""):
        e = by[r["event_key"]]
        if e.get("active") is False:                                      # over, or not worth the money: said, not offered
            left.setdefault(r["event_key"], dict(name=e["name"], why=plain(e.get("odds_why") or "", e)))
            continue
        if r["event_key"] in taken and r["key"] not in sent:             # one row per event: the next call, then the others by month
            taken[r["event_key"]].setdefault("then", []).append(pe.MESI[int(r["month"][5:7])] + " " + r["month"][:4] if r.get("month") else r["name"])
            continue
        add(r["key"], KIND_GROUP.get(r["kind"], "community"), r["name"], start=r["start"] or r["month"], deadline=r["deadline"], estimated=bool(r["estimated"] or r["dl_lead"]), frm=r["trigger"] or r["opens"], requires=[x for x in r["requires"]], cost="gratis" if r["cost"] == "free" else (r["cost_note"] or "da chiedere prima"), chance=r["odds"], priority=r["priority"] or "bassa",
            why=r["odds_why"], base=re.sub(r"\s*\(.*?\)", "", e["name"]), then=[], note=e.get("wants") or r["next_step"], url=r["url"], contact=e.get("contact"), person=e.get("person"), lang=e.get("lang"), reach=r["reach"], source=r["source"], read_on=r["read_on"], usual=r["pattern"])
        taken[r["event_key"]] = rows[-1]
    for r in res["rejected"]:
        if r["event_key"] not in taken:
            e = by[r["event_key"]]
            left.setdefault(r["event_key"], dict(name=e["name"], why=plain(r["reasons"][0] if r["reasons"] else "", e), only=e["key"] if e.get("team_only") and "riservato" in " ".join(r["reasons"]) else None))
    for r in p.rows("creators.csv")[:200]:
        pr = str(r.get("priorita") or "").strip().upper()
        if r.get("nome") and pr in ("A", "B"):
            add("cr:" + pe._slug(f"{r.get('piattaforma')}-{r['nome']}"), "creator", r["nome"], requires=["demo"], cost="gratis", chance="media" if pr == "A" else "bassa", priority="media" if pr == "A" else "bassa", why=r.get("perche"), url=r.get("url") or r.get("url_video"), contact=r.get("contatto") or None, reach=" ".join(x for x in (r.get("piattaforma"), r.get("iscritti_follower")) if x), read_on=r.get("data_verifica"), person=True)
    pub = publishers(p, d, tags, price)
    for r in pub:
        add("pub:" + r["id"], "publisher", r["name"], cost="gratis", chance=dict(realistic_now="alta", realistic_after="media").get(r["tier"], "bassa"), priority="media" if r["tier"] == "realistic_now" else "bassa", why=re.sub(r"stato: \w+ \(vedi note\)", "non è chiaro se firmino ancora giochi", "; ".join(r["why"][:2])).capitalize() + ".", note=r["next_step"], url=r["submission_url"], reach=f"probabilità per proposta {r['band']} [STIMA]", read_on=r["checked"], first=r["unlock"] or ("qualcosa da giocare" if pub_stage(p, d) == "concept" else None))
    for x in as_list(p.own.get("places")):
        if isinstance(x, dict) and x.get("id") and x.get("name"):
            add("own:" + str(x["id"]), "mio", str(x["name"]), url=x.get("url"), deadline=(day(x.get("deadline")) or None) and x["deadline"], priority="media")
    for key, s in sent.items():                                          # what you sent stays, also when the call is over
        if key not in {r["key"] for r in rows} and as_dict(s).get("name") and not key.startswith("mob:"):       # those of the phone are in its own page
            add(key, s.get("group") if s.get("group") in GROUPS else "mio", s["name"], url=s.get("url"))
    rank = dict(alta=0, media=1, bassa=2)
    rows.sort(key=lambda r: (r["deadline"] or r["frm"] or "9999", rank.get(r["priority"], 3)))
    count = {s: sum(r["state"] == s for r in rows) for s in STATES}
    return dict(ok=bool(d["page"] and d["release"]), rows=rows, left=sorted(left.values(), key=lambda x: (not x.get("only"), x["name"])), groups=GROUPS, facts={k: facts.get(k) for k in FACTS}, count=count, read_on=ev.get("read_on"), physical=[dict(name=e["name"], url=e["url"], cost=e.get("cost_note")) for e in res["physical"]], physical_note=re.sub(r"[*]", "", str(res["physical_note"] or "")).split(" Il post su Reddit")[0])


def plain(why: str, e: dict) -> str:
    """The reason of the event planner in words for the person, not for the command line."""
    m = re.match(r"alla data dell'evento saremo '(\w+)'", why)
    if m:
        return dict(none="A quella data la pagina Steam non sarà ancora online.", coming_soon="A quella data non ci sarà ancora la demo.", released="A quella data il gioco sarà già uscito.").get(m[1], "Prende solo giochi già usciti.")
    if why.startswith("solo team con sede in"):
        return "Solo per studi italiani: scrivi IT nel paese, fra i tuoi dati." if e.get("team_country") == "IT" else "Solo per studi di un altro paese."
    if "tag" in why:
        return "Tema diverso dal tuo gioco."
    return re.sub(r"\s*\(--.*", "", why[:1].upper() + why[1:]).rstrip(".") + "."


def set_eligible(p, key: str, on: bool):
    if key not in {e["key"] for e in pe.load_fallback()["events"] if e.get("team_only")}:
        raise ValueError("evento sconosciuto")
    p.own["eligible"] = sorted(set(p.own.get("eligible") or []) - {key} | ({key} if on else set()))
    p.save()


def pub_stage(p, d: dict) -> str:
    """How far the game is, in the words publishers use."""
    said = as_dict(p.own.get("stages"))
    if d["release"] and d["release"] <= p.today:
        return "released"
    if d["demo"] and d["demo"] <= p.today:
        return "demo"
    return "vertical_slice" if said.get("pezzo", {}).get("done") else "prototype" if said.get("prova", {}).get("done") else "concept"


def publishers(p, d: dict, tags: list[str], price) -> list[dict]:
    if not tags:
        return []
    f, stage = as_dict(p.own.get("facts")), pub_stage(p, d)
    wl = next((sc.num(r.get("value")) for r in reversed(p.rows("metrics.csv")) if r.get("metric") in ("wishlists", "steam_wishlists")), 0)
    r = ps.rank(ps.load_db(), dict(name=p.name, tags=tags, stage=stage, wishlists=wl or 0, has_demo=stage in ("demo", "released"), team_size=f.get("team") or 1, price_usd=price or 0, platforms=["pc"], country=f.get("country") or "", languages=["en"] + ([f["country"].lower()] if f.get("country") else [])))
    good = [x for x in r["rows"] if x["tier"] in ("realistic_now", "realistic_after")][:8]
    return good + [x for x in r["rows"] if x["tier"] == "stretch"][:max(0, 8 - len(good))]


def chase(group: str, s: dict, today: dt.date) -> str | None:
    """One reminder only, after the usual silence."""
    wait = dict(publisher=28, creator=14, stampa=14).get(group)
    on = day(s.get("on"))
    return (on + dt.timedelta(days=wait)).isoformat() if s.get("state") == "mandato" and wait and on else None


def set_place(p, key: str, state: str | None, note: str = "", known: dict | None = None):
    """known: the rows of the page by key; name, group and link are kept so that the row survives the end of the call."""
    if state not in (*STATES, None) or (known is not None and key not in known and key not in (as_dict(p.own.get("sent")))):
        raise ValueError("posto o stato sconosciuto")
    s = p.own.setdefault("sent", {})
    if state is None:
        s.pop(key, None)
    else:
        old, row = s.get(key) or {}, (known or {}).get(key) or {}
        s[key] = dict({k: row.get(k) or old.get(k) for k in ("name", "group", "url")}, state=state, on=(s.get(key) or {}).get("on") if (s.get(key) or {}).get("state") == state else p.today.isoformat(), note=" ".join(str(note).split())[:300])
    p.save()


def add_place(p, name: str, url: str = "", deadline: str | None = None):
    name = " ".join(str(name).split())
    if not 2 <= len(name) <= 120 or (url and not re.fullmatch(r"https?://[^\s<>\"']{3,300}", url)) or (deadline and not day(deadline)):
        raise ValueError("servono un nome, un link che cominci con https:// e una data vera")
    p.own.setdefault("places", []).append(dict(id=secrets.token_hex(4), name=name, url=url or None, deadline=deadline or None))
    p.save()


def set_facts(p, change: dict):
    out = {}
    for k, v in (change or {}).items():
        if k not in FACTS:
            raise ValueError("dato sconosciuto")
        v = " ".join(str(v if v is not None else "").split())
        if not v:
            out[k] = None
        elif k == "team":
            if not v.isdigit() or not 1 <= int(v) <= 500:
                raise ValueError("quante persone siete? Serve un numero")
            out[k] = int(v)
        elif k == "country":
            if not re.fullmatch(r"[A-Za-z]{2}", v):
                raise ValueError("il paese va scritto con due lettere, per esempio IT")
            out[k] = v.upper()
        elif k in ("steam", "trailer", "demo_link", "press_kit"):
            if not re.fullmatch(r"https?://[^\s<>\"']{3,300}", v):
                raise ValueError("i link devono cominciare con https://")
            out[k] = v
        elif k == "email" and not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", v):
            raise ValueError("indirizzo email non valido")
        else:
            out[k] = v[:120]
    p.own["facts"] = {k: v for k, v in dict(as_dict(p.own.get("facts")), **out).items() if v}
    p.save()


def set_dates(p, change: dict):
    d = p.own.setdefault("dates", {})
    for k, v in change.items():
        if v and not day(v):
            raise ValueError("data non valida")
        if k == "release":
            p.own["release"] = v or None
        elif k in ("page", "demo"):
            d[k] = v or None
        else:
            raise ValueError("data sconosciuta")
    p.save()


# ---------------------------------------------------------------- the text to copy
MON = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def message(p, place: dict, release: dt.date | None, tags: list[str], price=None, multiplayer=False) -> dict:
    """A short, honest text for one place. Every fact comes from the project; what is not there stays in [brackets] and is listed."""
    f, d, today = as_dict(p.own.get("facts")), dates(p, release), p.today
    en = lambda x: f"{MON[x.month]} {x.year}"  # noqa: E731
    it_ = lambda x: f"{pe.MESI[x.month]} {x.year}"  # noqa: E731
    italian = place["group"] == "italia"
    one = (p.concept.get("pitch") if italian else p.concept.get("pitch_en")) or p.concept.get("short_description") or ("[una frase sul gioco]" if italian else "[one sentence about the game]")
    out_now, demo_on, page_on = bool(d["release"] and d["release"] <= today), bool(d["demo"] and d["demo"] <= today), bool(d["page"] and d["page"] <= today)
    steam = f.get("steam") or ("[link Steam]" if page_on else None)
    studio, mail = f.get("studio") or "[studio]", f.get("email") or "[email]"
    kind = ", ".join(tags[:3]) or "[genre]"
    n = f.get("team")
    if italian:
        L = [f"Gioco: {p.name}", f"In una frase: {one}", f"Genere: {kind}"]
        L += [f"Uscita: {'già uscito' if out_now else it_(d['release']) if d['release'] else '[data]'} su PC (Steam)", f"Prezzo: {price:g} $" if price else ""]
        L += [f"Pagina Steam: {steam}" if steam else f"Pagina Steam: online da {it_(d['page'])}" if d["page"] else "", (f"Demo gratuita: {f.get('demo_link') or steam or '[link demo]'}" if demo_on else f"Demo gratuita: prevista per {it_(d['demo'])}" if d["demo"] else ""), f"Trailer: {f.get('trailer') or '[link trailer]'}", f"Immagini e testi: {f['press_kit']}" if f.get("press_kit") else ""]
        sub = f"{p.name}: " + ("esce oggi su Steam" if d["release"] == today else "la demo gratuita è su Steam" if demo_on and not out_now else "gioco italiano in arrivo su Steam" if f.get("country") == "IT" and not out_now else "su Steam")
        body = "\n".join(["Buongiorno,", f"siamo {studio}" + (f", {n} persone" if n and n > 1 else "") + (" in Italia" if f.get("country") == "IT" else "") + f", e stiamo facendo {p.name}." if not out_now else f"siamo {studio} e abbiamo pubblicato {p.name}.", "", *[x for x in L if x], "", "Se vi interessa possiamo mandarvi una chiave e rispondere alle domande.", "", "[il tuo nome]", mail])
    else:
        L = [f"Game: {p.name}", f"In one sentence: {one}", f"Genre: {kind}" + (", solo or co-op" if multiplayer else "")]
        L += [f"Release: {'out now' if out_now else en(d['release']) if d['release'] else '[date]'}, PC (Steam)", f"Price: ${price:g}" if price else ""]
        L += [f"Steam page: {steam}" if steam else f"Steam page: live in {en(d['page'])}" if d["page"] else "", (f"Free demo: {f.get('demo_link') or steam or '[demo link]'}" if demo_on else f"Free demo: planned for {en(d['demo'])}" if d["demo"] else ""), f"Trailer: {f.get('trailer') or '[trailer link]'}", f"Press kit: {f['press_kit']}" if f.get("press_kit") else ""]
        L = [x for x in L if x]
        who = f"We are {studio}" + (f", a team of {n}" if n and n > 1 else "") + (" from Italy" if f.get("country") == "IT" else "")
        if place["group"] == "publisher":
            sub = f"{p.name}: {kind} for PC, looking for a publisher"
            body = "\n".join([f"Hi {place['name']} team,", "", f"{who}, making {p.name}. {one}", "", "Why you: [one of their games you know well, and what it shares with yours]", "", *L[2:], "What we have today: [prototype / playable build / demo, with a link]", "What we ask for: [funding, marketing, porting: and how much]", "", "[your name]", mail])
        elif place["group"] == "creator" and place.get("person"):
            sub = f"{p.name}: " + ("free demo on Steam" if demo_on else "[demo or key] for you")
            body = "\n".join([f"Hi {place['name']},", "", "[One true line about a recent video of theirs that is close to your game.]", "", f"{who}. {p.name}: {one}", "", *[x for x in L[3:] if not x.startswith("Price")], "", "Want a key? Reply and I will send it. No strings attached.", "", "[your name]", mail])
        elif place["group"] in ("stampa", "creator"):
            sub = f"{p.name}: " + ("out now on Steam" if out_now else "free demo out now" if demo_on else "new " + kind.split(",")[0].lower() + " game for PC")
            body = "\n".join(["Hi,", "", f"{who}, making {p.name}.", "", *L[1:], "", "Happy to send a key or answer questions.", "", "[your name]", mail])
        elif place["group"] == "community":
            sub = "[Personal title: what you made and why, no \"wishlist now\"]"
            body = "\n".join([one, "", "[What you want to know from them, one question.]", "", *[x for x in L[3:] if x.startswith(("Steam", "Free"))]])
        else:
            sub = f"{p.name}: submission for {place.get('base') or place['name']}"
            body = "\n".join([*L, f"Studio: {studio}" + (f", {n} people" if n and n > 1 else "") + (", Italy" if f.get("country") == "IT" else ""), f"Contact: [your name], {mail}"])
    return dict(subject=sub, body=body, blanks=sorted(set(re.findall(r"\[[^\]]+\]", sub + "\n" + body)), key=(sub + body).index), lang="it" if italian else "en")


def soon(p, c: dict, pl: dict, days: int = 21) -> list[dict]:
    """The nearest things of both pages, for the first page of the app."""
    lim, today, out = (p.today + dt.timedelta(days=days)).isoformat(), p.today.isoformat(), []
    for x in c["items"]:
        if not x["done"] and x["due"] and x["due"] <= lim:
            out.append(dict(on=x["due"], text=x["title"], page="contenuti", late=x["due"] < today))
    for x in c["posts"]:
        if not x["done"] and today <= x["date"] <= (p.today + dt.timedelta(days=7)).isoformat():
            out.append(dict(on=x["date"], text=f"Pubblica: {x['title']}", page="contenuti", late=False))
    for x in pl["rows"]:
        if x["state"] is None and x["deadline"] and today <= x["deadline"] <= lim and x["priority"] != "bassa":
            out.append(dict(on=x["deadline"], text=f"Candidati: {x['name']}", page="invii", late=False, estimated=x["estimated"]))
        if x["chase"] and x["chase"] <= lim:
            out.append(dict(on=x["chase"], text=f"Un solo sollecito a {x['name']}", page="invii", late=False))
    return sorted(out, key=lambda x: x["on"])[:6]
