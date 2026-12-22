#!/usr/bin/env python3
"""The app of the skill: a guided path from the idea to after the release, in the browser, on this computer only.

  app.py [open] [--launch-dir launch] [--port N] [--no-browser]     start it (or reuse the one already running) and open the project
  app.py show   [--launch-dir launch]                               the same data as JSON (what Claude reads instead of the page)
  app.py step add --stage demo --text "..." [--why "..."] [--owner me|claude|both|dev]      one more step on the path
  app.py step done|undo --id ID
  app.py export -o FILE.html [--audience private|partner|publisher] one read-only file to send; sending it is the owner's choice

It reads the files the skill already writes in `launch/` (old projects included: nothing is moved or converted on disk) and writes back
to the file each thing comes from: steps to calendar.md / TODO.md, tests to _raw/idea_test.json, game data to prelaunch.json, real numbers
to metrics.csv. What has no home there is in launch/percorso.json:
  stages  {stage: {"done": bool, "on": date}}     what the owner said about a stage; it wins over what is read from the files
  steps   [{id, stage, text, why, owner, done, on}]     steps added here;  ticked {id: date}  ticks of the standard steps
  plan    changes to the game data of the concept, before prelaunch.json exists;  history  the forecast each time the data changed
  dates, hours, facts, made, clips, sent, places     the pages «Contenuti» and «Dove mandarlo»: see outreach.py

The server listens on 127.0.0.1 only, answers only to its own address, and every change needs the key written in the page.
No request leaves this computer, except "Cerca giochi vicini", which reads Steam and is started by a click.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import functools
import hashlib
import http.server
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

import forecast as fc
import idea_lab as il
import mobile
import outreach
import plan_steps
import predictions
import todo_track
from common import load_json, user_dir

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(HERE, "..", "app")
LOCK = threading.RLock()
OWNERS = ("me", "claude", "both", "dev")

STAGES = [("idea", "Idea"), ("concept", "Concept"), ("prova", "Prova del gesto"), ("pezzo", "Primo pezzo giocabile"), ("pagina", "Pagina Steam"), ("demo", "Demo pubblica"), ("lancio", "Lancio"), ("dopo", "Dopo l'uscita")]
ORDER = [s for s, _ in STAGES]
LINE = dict(idea="Cinque idee con prove dal mercato, poi se ne sceglie una.", concept="Il gioco scritto in modo che si possa costruire.", prova="Cinque giorni per capire se l'idea si racconta e se il gesto diverte.",
            pezzo="20-30 minuti che sembrano già il gioco finito.", pagina="Testi, immagini e trailer: da qui partono le wishlist.", demo="L'esame vero: quello che succede qui sposta la previsione più di tutto.",
            lancio="La data, il prezzo e i primi giorni.", dopo="I numeri veri contro la previsione, e cosa correggere.")
# where a step of an old plan belongs, read from its title; the first that matches wins
WHERE = [("dopo", r"dopo (il |l')?(lancio|uscita)|post.?lancio|patch"), ("pagina", r"steam direct|coming soon|capsul|trailer|pagin|store|screenshot|tag steam"), ("demo", r"\bdemo\b|next fest|\bbeta\b|itch|playtest"),
         ("lancio", r"\blanci|uscita|\b1\.0\b|early access|creator|press|embargo"), ("pezzo", r"vertical slice|primo pezzo|build|gate \d|pilastr"), ("prova", r"prototip|prova rapida"), ("concept", r"\bgdd\b|concept")]


def standard(m: dict, c: dict) -> dict:
    """The steps of each stage when the project has none of its own."""
    w, verbs, cut = m["typical_winner"], ", ".join(v.get("verb", "") if isinstance(v, dict) else str(v) for v in c.get("verbs") or []), "; ".join(c.get("slice") or [])
    T = {t["key"]: t for t in il.TESTS}
    return dict(
        idea=[("claude", "Generare cinque idee e sceglierne una", "Partono dagli spazi liberi del mercato e da quello che sapete fare.")],
        concept=[("claude", "Scrivere il concept e la bozza del GDD", "Dall'idea scelta: cosa si fa, cosa si vede, quante ore costa.")],
        prova=[("me", f"Racconta il gioco a {T['racconto']['need']} persone che non ti conoscono", "Il giorno dopo chiedi di che gioco si trattava. Conta solo chi lo ripete giusto con parole sue."),
               ("dev", "Costruire solo il gesto principale", (f"{verbs[:1].upper() + verbs[1:]}. " if verbs else "") + "Forme grezze, niente menu."),
               ("me", f"Fallo provare a {T['gesto']['need']} persone, senza aiutare", "Conta chi continua da solo dopo che gli hai detto che può smettere."),
               ("me", "Mettilo accanto a due giochi simili appena usciti", "Senza dire qual è il tuo. Quale proverebbero?")],
        pezzo=[("dev", "Costruire il primo pezzo giocabile", cut or "Un solo tratto del gioco, ma finito: grafica, suono, inizio e fine."),
               ("me", "Fallo giocare a 5 persone nuove", "Segna il punto in cui si fermano e quello in cui smettono."),
               ("me", "Registra i momenti da far vedere", "; ".join((c.get("clips") or [])[:3]) or "Tre clip di pochi secondi che si capiscono senza audio.")],
        pagina=[("claude", "Preparare testi, tag e immagini della pagina", "Da copiare campo per campo in Steamworks."),
                ("me", "Paga Steam Direct e apri la pagina", "100 $ a gioco. Fra il pagamento e l'uscita servono almeno 30 giorni, e la pagina deve stare online almeno due settimane."),
                ("me", "Registra il trailer", "I primi secondi mostrano il gioco, non i loghi.")],
        demo=[("me", "Pubblica la demo", f"Chi ce la fa di solito la tiene online circa {w['demo_days']} giorni prima dell'uscita."),
              ("me", "Iscrivi il gioco a uno Steam Next Fest", "Solo quando la demo è già stata provata da altri: la partecipazione è una sola."),
              ("me", "Dopo 30 giorni scrivi qui le recensioni della demo", "La previsione si rifà da sola.")],
        lancio=[("claude", "Scegliere una data lontana dai giochi vicini", "Con le uscite già annunciate su Steam."), ("me", "Decidi prezzo e lingue definitivi", "Provali prima nella pagina Previsione."),
                ("claude", "Preparare la lista dei creator da contattare", "Solo chi ha già giocato giochi simili."), ("me", "Tieni liberi i giorni dopo l'uscita", "Le prime correzioni pesano sulle recensioni.")],
        dopo=[("me", "Scrivi i numeri veri dei primi 30 giorni", "Copie, recensioni, rimborsi: servono anche a correggere le previsioni."), ("claude", "Leggere le lamentele ripetute e proporre le correzioni", "Dalle recensioni vere, in ordine di quante persone toccano.")])


# ---------------------------------------------------------------- reading a project
OWN = dict(dates=dict, made=dict, facts=dict, sent=dict, clips=dict, stages=dict, places=list, eligible=list, hours=(int, float), release=str)      # percorso.json
CONCEPT = dict(clips=list, tags=(list, str), slice=list, milestones=list, steps=list, open_questions=list)


class Project:
    """The files of one launch folder. A broken or missing file becomes a note, never a crash."""

    def __init__(self, folder: str, today: str | None = None):
        self.dir = os.path.abspath(folder)
        self.root = os.path.dirname(self.dir) if os.path.basename(self.dir) == "launch" else self.dir
        self.today = dt.date.fromisoformat(today) if today else dt.date.today()
        self.notes: list[str] = []
        self.own = self.json("percorso.json")
        self.own = self.checked("percorso.json", self.own, OWN)
        self.concept, self.pre, self.status = self.checked("concept.json", self.json("_raw/concept.json"), CONCEPT), self.json("prelaunch.json"), self.json("status.json")
        self.ideas = self.json("_raw/ideas.json")

    def checked(self, name: str, d: dict, shape: dict) -> dict:
        """Fields edited by hand into something else count as empty, and the page says so."""
        bad = [k for k, v in d.items() if k in shape and v is not None and (not isinstance(v, shape[k]) or k in ("clips", "tags", "slice") and isinstance(v, list) and not all(isinstance(x, str) for x in v))]
        if bad:
            self.notes.append(f"{name}: {', '.join(bad)} non si legge, è stato saltato.")
        return {k: v for k, v in d.items() if k not in bad}

    def path(self, name: str) -> str:
        return os.path.join(self.dir, *name.split("/"))

    def json(self, name: str) -> dict:
        if not os.path.exists(self.path(name)):
            return {}
        try:
            d = load_json(self.path(name))
            if isinstance(d, dict):
                return d
        except (ValueError, OSError):
            pass
        self.notes.append(f"{name} non si legge: è stato saltato, non modificato.")
        return {}

    def rows(self, name: str) -> list[dict]:
        try:
            with open(self.path(name), encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
        except FileNotFoundError:
            return []
        except (OSError, csv.Error, UnicodeDecodeError):
            self.notes.append(f"{name} non si legge: è stato saltato, non modificato.")
            return []

    def has(self, *names: str) -> bool:
        return any(os.path.exists(self.path(n)) for n in names)

    def save(self):
        write_json(self.path("percorso.json"), dict(self.own, version=1))

    @property
    def name(self) -> str:
        return str(self.pre.get("name") or self.concept.get("name") or self.status.get("game") or self.own.get("name") or self.gdd_title() or os.path.basename(self.root) or "Il gioco")

    def gdd_title(self) -> str:
        """The game's name from the first heading of GDD.md, without words such as «GDD»."""
        try:
            with open(os.path.join(self.root, "GDD.md"), encoding="utf-8-sig") as f:
                head = next((x[2:].strip() for x in f.read(20000).splitlines() if x.startswith("# ")), "")
        except (OSError, UnicodeDecodeError):
            return ""
        word = r"(?:gdd|game design document|documento di design)"
        return re.sub(rf"^{word}\s*(?:di|of|for|[:|–—-])?\s*|\s*[(:|–—-]+\s*{word}\)?\s*$", "", head, flags=re.I).strip(" *_`")[:80]

    def writable(self, name: str):
        """Before writing on a file that exists but cannot be read: stop, or its content would be lost."""
        if self.has(name) and not self.json(name):
            try:
                ok = load_json(self.path(name)) == {}
            except (ValueError, OSError):
                ok = False
            if not ok:
                raise ValueError(f"{name} esiste ma non si legge: correggilo prima, così non si perde niente")


def write_json(path: str, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def plain(t) -> str:
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", str(t or ""))
    return re.sub(r"\s+", " ", re.sub(r"[*`]|(?<!\w)_|_(?!\w)|🤖|👤|⭐|📅", "", t)).strip(" ·—-:.\t")


def split_title(md: str) -> tuple[str, str]:
    """A line of an old plan -> what to do, and the rest."""
    m = re.match(r"^\W*\*\*(.+?)\*\*(.*)$", md.strip(), re.S)
    if m:
        return plain(m.group(1)), plain(m.group(2))
    t = plain(md)
    cut = re.match(r"^(.{12,110}?)(?:: |; |\. | \()(.*)$", t)
    return (cut.group(1), cut.group(2)) if cut else (t, "")


def place(*texts: str) -> str | None:
    for t in texts:
        for stage, rx in WHERE:
            if re.search(rx, t or "", re.I):
                return stage
    return None


def old_steps(p: Project) -> list[dict]:
    """The steps already written in calendar.md and TODO.md, with the way back to their line."""
    out = []
    if p.has("calendar.md"):
        try:
            with open(p.path("calendar.md"), encoding="utf-8") as f:
                plan = plan_steps.parse(f.read())
            for s in plan_steps.all_steps(plan):
                title, rest = split_title(s["text"])
                out.append(dict(id=f"cal:{s['n']}", text=title, why=rest, owner=s["owner"] if s["owner"] != "none" else "me", done=s["done"], due=s["due"], stage=place(title, s["phase"]), source="calendar.md"))
        except (OSError, UnicodeDecodeError, ValueError):
            p.notes.append("calendar.md non si legge: è stato saltato, non modificato.")
    try:
        todo = todo_track.parse(p.path("TODO.md"))
    except (OSError, UnicodeDecodeError, ValueError):
        todo = None
        p.notes.append("TODO.md non si legge: è stato saltato, non modificato.")
    seen = {norm(s["text"]) for s in out}
    for x in (todo or {}).get("items", []):
        title, rest = split_title(x["action"])
        if x["dropped"] or norm(title) in seen:
            continue
        why = " ".join(v for v in (rest, f"Ore: {plain(x['hours'])}." if x["hours"] and x["h"] else "", f"Fatto quando: {plain(x['metric'])}." if x["metric"] else "") if v)
        out.append(dict(id="todo:" + key_of(x["action"]), text=title, why=why, owner=x["owner"] or "me", done=x["done"], due=x["due_date"].isoformat() if x["due_date"] else None, stage=place(title, x["section"]), source="TODO.md"))
    return out


def norm(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def key_of(t: str) -> str:
    return hashlib.sha1(norm(t).encode()).hexdigest()[:10]


def day(v) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def release_day(p: Project) -> dt.date | None:
    wl = p.json("_raw/wl_plan.json")
    ms = [m for m in (p.status.get("roadmap") or {}).get("milestones") or [] if isinstance(m, dict) and re.search(r"early access|\b1\.0\b|lancio|uscita", str(m.get("title")), re.I)]
    return day(p.own.get("release") or wl.get("launch") or (ms[0].get("date") if ms else None))


def evidence(p: Project) -> dict:
    """What the files say is already behind. A stage passed without its own proof stays visible as such."""
    kind = str((p.status.get("product") or {}).get("kind") or "")
    past = [str(m.get("title")) for m in (p.status.get("roadmap") or {}).get("milestones") or [] if isinstance(m, dict) and m.get("state") == "done"]
    seen = lambda rx: any(re.search(rx, t, re.I) for t in past)  # noqa: E731
    gdd = os.path.exists(os.path.join(p.root, "GDD.md"))
    test = p.json("_raw/idea_test.json")
    num = lambda k: isinstance(p.pre.get(k), (int, float)) and p.pre[k] > 0  # noqa: E731
    return dict(idea=bool(p.concept) or gdd or p.has("00-brief.md", "status.json", "prelaunch.json"), concept=bool(p.concept) or gdd or p.has("00-brief.md", "01b-positioning.md"),
                prova=bool(test.get("steps")) and all(r["state"] == "passata" for r in il.test_verdict(test)["rows"]), pezzo=kind in ("vertical_slice", "demo", "beta", "full", "post_launch"),
                pagina=seen(r"coming soon|pagina.*steam|steam.*pagina") or num("news_days") or num("demo_days"), demo=seen(r"\bdemo\b"), lancio=kind == "post_launch", dopo=False)


def stages(p: Project, m: dict) -> list[dict]:
    said, ev = p.own.get("stages") or {}, evidence(p)
    done = {s: said[s]["done"] if isinstance(said.get(s), dict) and "done" in said[s] else ev[s] for s in ORDER}
    reopened = next((i for i, s in enumerate(ORDER) if isinstance(said.get(s), dict) and said[s].get("done") is False), None)
    last = max((i for i, s in enumerate(ORDER) if done[s]), default=-1)
    now = reopened if reopened is not None else min(last + 1, len(ORDER) - 1)
    mine = old_steps(p)
    for s in mine:
        s["stage"] = s["stage"] or ORDER[now]
    for s in p.own.get("steps") or []:
        mine.append(dict(id="own:" + s["id"], text=s["text"], why=s.get("why") or "", owner=s.get("owner") or "me", done=bool(s.get("done")), due=s.get("due"), stage=s["stage"], source="app"))
    ticked = p.own.get("ticked") or {}
    std = standard(m, p.concept)
    given = p.concept.get("steps") if isinstance(p.concept.get("steps"), list) else []
    out = []
    for i, (sid, name) in enumerate(STAGES):
        st = [s for s in mine if s["stage"] == sid]
        if not any(s["source"] != "app" for s in st):
            own = [(g.get("owner") or "me", g["text"], g.get("why") or "") for g in given if isinstance(g, dict) and g.get("stage") == sid and g.get("text")] or std[sid]
            st = [dict(id=f"std:{sid}:{key_of(t)}", text=t, why=y, owner=o, done=f"std:{sid}:{key_of(t)}" in ticked, due=None, stage=sid, source="app") for o, t, y in own] + st
        for s in st:
            s["late"] = bool(s["due"] and not s["done"] and (day(s["due"]) or p.today) < p.today)
        st.sort(key=lambda s: (s["done"], not s["late"], s["due"] or "9999"))
        state = "now" if i == now else "done" if done[sid] else "gap" if i < now else "next"
        if state == "done":                              # a stage already behind does not ask for the standard steps
            st = [s for s in st if s["done"] or not s["id"].startswith("std:")]
        out.append(dict(id=sid, name=name, state=state, line=line_of(p, sid), steps=st, on=(said.get(sid) or {}).get("on")))
    return out


def line_of(p: Project, sid: str) -> str:
    """The stage in one line; with a concept, its own hours and proof."""
    rx = dict(prova=r"prova|gesto|prototip", pezzo=r"primo pezzo|slice", demo=r"\bdemo\b", lancio=r"complet|rifinit|lanci|lingu").get(sid)
    ms = [x for x in p.concept.get("milestones") or [] if isinstance(x, dict) and rx and re.search(rx, str(x.get("name")), re.I)]
    if sid == "concept" and p.concept:
        return str(p.concept.get("pitch") or LINE[sid])
    if not ms:
        return LINE[sid]
    h, proof = sum(x.get("hours") or 0 for x in ms), str(ms[0].get("proof") or "").strip()
    return f"{fc.fmt(h)} ore. " + (f"Finita quando: {proof}." if len(ms) == 1 else "Finita quando: " + "; ".join(str(x.get("proof")) for x in ms) + ".")


# ---------------------------------------------------------------- the forecast
@functools.lru_cache(1)
def model() -> dict:
    return fc.load_model()


def game_data(p: Project) -> tuple[dict | None, str]:
    """What the model is asked about, and where it comes from."""
    if p.pre:
        return dict(p.pre), "dati"
    if p.concept:
        t = p.concept.get("team") or p.ideas.get("team") or {}
        g = dict(il.PLAN, name=p.name, price=p.concept.get("price"), tags=p.concept.get("tags"), languages=p.concept.get("languages") or 5, multiplayer=bool(p.concept.get("multiplayer")), dev_games=t.get("dev_games") or 0,
                 dev_best=t.get("dev_best") or 0, demo_reviews=model()["typical_winner"].get("demo_reviews_all", 0))
        return dict(g, **(p.own.get("plan") or {})), "piano"
    return (dict(p.own["plan"]), "piano") if p.own.get("plan") else (None, "")


CHANGE = dict(price=(0.49, 99.99), languages=(1, 60), demo_reviews=(0, 100000), demo_days=(0, 3000), news_n=(0, 500), dev_games=(0, 500), dev_best=(0, 1000000), costs=(0, 1e8))
YES_NO = ("multiplayer", "next_fest", "playtest", "early_access")


def clean(d: dict) -> dict:
    """Only known fields, in a sensible range."""
    if not isinstance(d, dict):
        raise ValueError("dati non validi")
    out = {}
    for k, v in d.items():
        if k in YES_NO:
            out[k] = bool(v)
        elif k == "tags":
            names = {n.lower(): n for n in model()["tag_names"]}
            out[k] = [names.get(str(t).strip().lower(), str(t).strip()) for t in (v if isinstance(v, list) else str(v).split(",")) if str(t).strip()][:20]
            bad = [t for t in out[k] if t.lower() not in names]
            if bad:
                raise ValueError("tag che Steam non ha: " + ", ".join(bad) + ". Vanno scritti in inglese")
        elif k in CHANGE:
            try:
                x = float(str(v).replace(",", "."))
            except ValueError:
                raise ValueError(f"{k}: serve un numero") from None
            lo, hi = CHANGE[k]
            if not lo <= x <= hi:
                raise ValueError(f"{fc.FIELDS.get(k, k)}: deve stare fra {lo:g} e {hi:g}")
            out[k] = round(x, 2) if k in ("price", "costs") else int(x)
        else:
            raise ValueError(f"campo sconosciuto: {k}")
    return out


def ask(g: dict, today: str) -> dict:
    """One forecast, in the few numbers the page shows."""
    m, o = model(), fc.predict(model(), g, today)
    if o.get("mode") != "model":
        return dict(ok=False, why=o.get("why"), similar=o.get("similar"))
    pick = lambda d: d and {k: d[k] for k in ("low", "mid", "high")}  # noqa: E731
    return dict(ok=True, p=o["p_30_reviews"], careful=il.careful(o["p_30_reviews"], m), copies=pick(o["copies_1y"]), copies_30d=pick(o["copies_30d"]), net=pick((o["money"] or {}).get("year")), breakeven=(o["money"] or {}).get("p_breakeven"),
                missing=o["missing"], similar=o["similar"], verdict=o["verdict"], full=o)


def outlook(p: Project) -> dict | None:
    g, basis = game_data(p)
    if not g or not (g.get("price") and g.get("tags")):
        return dict(ok=False, basis=basis, inputs=inputs(g or {}), need=True)
    today = p.today.isoformat()
    now = ask(g, today)
    if not now["ok"]:
        return dict(now, basis=basis, inputs=inputs(g))
    pts = []
    if g.get("multiplayer"):
        pts.append(dict(label="senza co-op", p=ask(dict(g, multiplayer=False, tags=[t for t in g["tags"] if t not in il.TOGETHER]), today)["careful"]))
    have = g.get("demo_reviews") or 0
    for k in (3, 5, 12, 30):
        if k > have and len([x for x in pts if x.get("demo")]) < 3:
            pts.append(dict(label=str(k), demo=k, p=ask(dict(g, demo_reviews=k, demo_positive=.8 * k, demo_days=max(g.get("demo_days") or 0, 60)), today)["careful"]))
    full = now.pop("full")
    lev = [dict(label=v["label"], gain=v["gain"]) for v in full["levers"]] if basis == "dati" else []
    m = model()
    facts = [dict(p=m["base"], label="giochi a pagamento", n=m["n"])]
    pe = PEERS.get(peer_key(g))
    if pe:
        facts = [dict(p=pe["small"], label="tutti i piccoli studi", n=pe["small_n"])]
        if pe.get("peers"):
            facts.append(dict(p=pe["peers"]["rate"], label="giochi come il tuo", n=pe["peers"]["n"], hits=pe["peers"]["hits"], tags=pe["peers"]["tags"], examples=pe["peers"]["examples"]))
    elif now["similar"]:
        facts.append(dict(p=now["similar"]["share"], label=now["similar"]["what"], n=now["similar"]["n"]))
    return dict(now, basis=basis, inputs=inputs(g), points=pts, facts=facts, levers=lev, history=[h for h in p.own.get("history") or [] if isinstance(h, dict) and h.get("p") is not None][-12:])


def inputs(g: dict) -> dict:
    d = {k: g.get(k) for k in ("price", "languages", "demo_reviews", *YES_NO[:2])}
    d["tags"] = [t for t in g.get("tags") or [] if isinstance(t, str)]
    return d


# the real average of similar games needs the archive: read once, in the background, and kept
PEERS: dict[str, dict] = {}


def base_path() -> str:
    return os.environ.get("GLS_BASE") or user_dir("base", "steam.db")


def peer_key(g: dict) -> str:
    return json.dumps([g.get("tags"), g.get("price"), g.get("languages")])


def load_peers(p: Project):
    g, _ = game_data(p)
    if not g or not g.get("tags") or not all(isinstance(t, str) for t in g["tags"]) or peer_key(g) in PEERS or not os.path.exists(base_path()):
        return
    store = user_dir("app", "peers.json")
    stamp = f"{int(os.path.getmtime(base_path()))}:{peer_key(g)}"
    try:
        kept = load_json(store)
    except (OSError, ValueError):
        kept = {}
    if stamp not in kept:
        import steam_base as sb
        db = sb.open_db(base_path())
        gs = [x for x in il.games(db, il.tag_names(db)) if x["small"]]
        end = max((x["ts"] for x in gs), default=0) - 30 * sb.DAY                 # the same year as il.peers: the last month has had no time yet
        year = [x for x in gs if end - 365 * sb.DAY <= x["ts"] < end]
        if not year:
            return
        kept = {stamp: dict(small=round(sum(x["n"] >= 30 for x in year) / len(year), 4), small_n=len(year), peers=il.peers(gs, g["tags"], g.get("price"), g.get("languages")))}
        write_json(store, kept)
    PEERS[peer_key(g)] = kept[stamp]


# ---------------------------------------------------------------- the rest of the page
def accuracy(p: Project) -> dict:
    b = model()["backtest"]
    try:
        r = predictions.evaluate(p.dir, p.today)
        rows = [dict(what=x.get("metric"), unit=x.get("unit"), said=[x.get("low"), x.get("high")] if x.get("low") is not None else [x.get("value")], date=x.get("date"), due=x.get("due"), actual=x.get("actual"), hit=x.get("hit"), status=x["status"], kind=x.get("label")) for x in r["rows"]][-40:]
        own = dict(rows=rows, evaluated=r["evaluated"], hits=r["hits"])
    except (OSError, ValueError, KeyError, TypeError):
        own = dict(rows=[], evaluated=0, hits=0)
        p.notes.append("predictions.json non si legge: è stato saltato, non modificato.")
    return dict(n=b["n"], auc=b["auc"], months=b["months"], interval=b["interval_80"], rows=[dict(said=c["said"], happened=c["happened"], n=c["n"]) for c in b["calibration"]], data_to=model().get("data_to"), own=own)


def market(p: Project) -> dict:
    near: dict[str, dict] = {}

    def add(name, appid=None, **kw):
        if not name:
            return
        link = f"https://store.steampowered.com/app/{int(appid)}" if str(appid or "").isdigit() and int(appid) else None
        x = near.setdefault(norm(str(name)), dict(name=str(name), url=link))
        x["url"] = x["url"] or link
        x.update({k: v for k, v in kw.items() if v not in (None, "", [])})

    mine = next((i for i in p.ideas.get("ideas") or [] if isinstance(i, dict) and i.get("name") == p.name), {})
    for c in mine.get("clones") or []:
        add(c.get("name"), c.get("appid"), note=c.get("difference"), verdict=c.get("verdict"))
    for c in p.concept.get("references") or []:
        add(c.get("name"), **({} if near.get(norm(str(c.get("name"))), {}).get("note") else dict(note=f"Prendere: {c.get('take')}. Evitare: {c.get('avoid')}.")))
    for r in p.rows("comps.csv")[:40]:
        add(r.get("name"), r.get("appid"), reviews=num(r.get("reviews_total") or r.get("reviews")), price=num(r.get("price")), date=r.get("release_date"))
    last: dict[str, list] = {}
    for r in p.rows("watchlist.csv"):
        last.setdefault(r.get("appid") or r.get("name") or "", []).append(r)
    alerts, launch = [], release_day(p)
    for rs in last.values():
        rs.sort(key=lambda r: r.get("date") or "")
        a, b = rs[0], rs[-1]
        cents = num(b.get("price_cents"))
        add(b.get("name"), b.get("appid"), reviews=num(b.get("reviews_total")), price=cents / 100 if cents else None, date=b.get("release_date"))
        d = day(b.get("release_date"))
        if launch and d and abs((d - launch).days) <= 14 and d >= p.today:
            alerts.append(dict(kind="data", text=f"{b['name']} esce il {fmt_day(d)}, a {abs((d - launch).days)} giorni da te."))
        prev = rs[-2] if len(rs) > 1 else a
        if b.get("release_date") != prev.get("release_date") and d:
            alerts.append(dict(kind="cambio", text=f"{b['name']} ha cambiato data: ora è il {fmt_day(d)}."))
        x, y = num(prev.get("reviews_total")) or 0, num(b.get("reviews_total")) or 0
        if y - x >= 50 and y >= 1.5 * max(x, 1):
            alerts.append(dict(kind="cresce", text=f"{b['name']} cresce in fretta: da {fc.fmt(int(x))} a {fc.fmt(int(y))} recensioni."))
    found = p.json("_raw/app_vicini.json")
    for r in found.get("rows") or []:
        add(r["name"], r["appid"], reviews=r.get("reviews"), date=r.get("date"), about=r.get("about"), similarity=r.get("similarity"))
        if r.get("new") and r.get("similarity", 0) >= .25:
            alerts.append(dict(kind="nuovo", text=f"Nuovo gioco vicino al tuo: {r['name']}" + (f", {fmt_day(day(r['date']))}." if day(r.get("date")) else ".")))
    im = p.json("_raw/idea_market.json")
    gaps = [dict(tags=r["tags"], share=r["share"], n=r["n"], hits=r["hits"], lift=r.get("lift"), examples=[e["name"] for e in r.get("examples") or []][:3]) for r in (im.get("rows") or [])[:8]]
    rank = dict(vicino=0, clone=0)
    rows = sorted(near.values(), key=lambda x: (rank.get(x.get("verdict"), 1), -(x.get("similarity") or 0), -(x.get("reviews") or 0)))
    return dict(near=rows[:40], alerts=alerts, gaps=gaps, average=im.get("average"), searched=found.get("on"), can_search=bool(search_words(p)), has_base=os.path.exists(base_path()))


def fmt_day(d: dt.date) -> str:
    return f"{d.day} {'gen feb mar apr mag giu lug ago set ott nov dic'.split()[d.month - 1]} {d.year}"


def num(v) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return None


def search_words(p: Project) -> tuple[str, list] | None:
    g, _ = game_data(p)
    pitch, tags = p.concept.get("pitch_en") or p.pre.get("pitch_en") or p.concept.get("short_description"), [t for t in (g or {}).get("tags") or [] if isinstance(t, str)]
    return (str(pitch), tags) if pitch and tags else None


def store_texts(p: Project) -> list[dict]:
    """What to paste in Steamworks, one field at a time."""
    import store_kit
    kit = p.json("store_kit.json").get("steam")
    if isinstance(kit, dict):
        try:
            return [dict(label=a, value=b) for a, b, *_ in store_kit.copy_rows(kit) if b][:30]
        except (KeyError, TypeError, AttributeError):
            p.notes.append("store_kit.json ha campi non previsti: i testi della pagina non si vedono qui.")
    out = [("Nome", p.concept.get("name")), ("Descrizione breve (inglese)", p.concept.get("short_description")), ("Tag, in ordine", ", ".join(p.concept.get("tags") or []))]
    return [dict(label=a, value=b) for a, b in out if b]


DOC_NAMES = {"REPORT.md": "Rapporto", "TODO.md": "Cose da fare", "calendar.md": "Calendario", "STATUS.md": "Stato dell'analisi", "00-brief.md": "In breve", "00-contesto.md": "Contesto", "00-intenzioni.md": "Decisioni e intenzioni", "01-dev.md": "Analisi del gioco",
             "01b-positioning.md": "Posizionamento", "01c-full-game.md": "Beta e gioco completo", "02-platform.md": "Piattaforme", "03-pricing.md": "Prezzo", "04-clips.md": "Clip", "04b-store-copy.md": "Testi della pagina", "05-focusgroup.md": "Focus group simulato",
             "05a-critiche-simulate.md": "Critiche simulate", "05b-critiche-reali.md": "Critiche reali dei giochi simili", "05c-premortem.md": "Cosa può andare storto", "05d-contingenze.md": "Se succede questo, fai quello", "06-creators.md": "Creator", "07-community.md": "Community",
             "08-brand-legal.md": "Nome e aspetti legali", "GDD.md": "GDD", "DECISIONI.md": "Decisioni di sviluppo", "concept.md": "Concept", "GDD-bozza.md": "Bozza del GDD", "idee.md": "Le cinque idee", "mercato.md": "Spazi liberi del mercato", "prova-rapida.md": "Prova rapida",
             "prova-rapida-esito.md": "Esito della prova rapida", "gdd-review.md": "Revisione del GDD", "store_kit.md": "Pagine da copiare", "post-launch.md": "Dopo l'uscita"}
PARTNER_NO = re.compile(r"creator|community|legal|intenzioni|decisioni", re.I)


def documents(p: Project) -> list[dict]:
    out = []
    for base, group in ((p.root, "Gioco"), (p.dir, "Lancio"), (os.path.join(p.dir, "idea"), "Idea"), (os.path.join(p.dir, "fg", "waves"), "Ondate")):
        if not os.path.isdir(base) or (group == "Gioco" and base == p.dir):
            continue
        for n in sorted(os.listdir(base)):
            f = os.path.join(base, n)
            if not n.endswith(".md") or not os.path.isfile(f) or os.path.islink(f) or (group == "Gioco" and n not in ("GDD.md", "DECISIONI.md")):
                continue
            title = DOC_NAMES.get(n) or plain(re.sub(r"^\d+[a-z]?-|\.md$", "", n).replace("-", " ").replace("_", " ")).capitalize()
            out.append(dict(id=key_of(os.path.relpath(f, p.root)), title=title, group=group, file=os.path.relpath(f, p.root).replace(os.sep, "/"), size=os.path.getsize(f), on=dt.date.fromtimestamp(os.path.getmtime(f)).isoformat(), path=f))
    return out


def document(p: Project, did: str) -> dict:
    d = next((x for x in documents(p) if x["id"] == did), None)      # only what is in the list can be opened
    if not d:
        raise KeyError("documento non trovato")
    from status_page import md_to_html
    with open(d["path"], encoding="utf-8", errors="replace") as f:
        text = f.read(2_000_000)
    return dict(title=d["title"], file=d["file"], html=md_to_html(re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)))


def tags_of(p: Project) -> tuple[list[str], float | None, bool]:
    g, _ = game_data(p)
    g = g or {}
    t = g.get("tags") or p.concept.get("tags") or []
    return [str(x) for x in t] if isinstance(t, list) else [x.strip() for x in str(t).split(",") if x.strip()], g.get("price"), bool(g.get("multiplayer"))


def to_make(p: Project) -> dict:
    return outreach.contents(p, release_day(p), model()["typical_winner"])


def to_send(p: Project) -> dict:
    return outreach.places(p, release_day(p), *tags_of(p))


def phone(p: Project) -> dict:
    """The same game on the phone: see mobile.py. On Steam it uses the reviews already there, or the ones foreseen for the first year."""
    g, _ = game_data(p)
    tags, price, _ = tags_of(p)
    year = None
    if g and g.get("price") and g.get("tags"):
        o = fc.predict(model(), g, p.today.isoformat())
        if o.get("mode") == "model":                                      # reviews after a year: those of the first month, grown like the copies
            year = o["reviews_30d"]["mid"] * o["copies_1y"]["mid"] / max(1, o["copies_30d"]["mid"])
    now = next((num(r.get("value")) for r in reversed(p.rows("metrics.csv")) if r.get("metric") in ("reviews", "reviews_total")), None)
    v = mobile.view(p.json("mobile.json"), p.name, tags, price, release_day(p), year, outreach.as_dict(p.own.get("sent")), p.today, now)
    if v["bad"]:
        p.notes.append(f"mobile.json: {', '.join(v['bad'])} non si legge, è stato saltato.")
    return v


def set_mobile(p: Project, change: dict):
    """Only known fields with values that make sense; None removes one."""
    if not isinstance(change, dict) or not change:
        raise ValueError("nessuna modifica")
    new = {k: v for k, v in change.items() if v is not None}
    good, bad = mobile.clean(new)
    unknown = set(change) - set(mobile.FIELDS)
    if bad or unknown:
        raise ValueError("valore non valido: " + ", ".join(sorted(set(bad) | unknown)))
    p.writable("mobile.json")
    old = p.json("mobile.json")
    out = {k: v for k, v in old.items() if k not in change}
    for k in ("fit", "done"):                                             # one answer or one step at a time
        if k in good and isinstance(old.get(k), dict):
            good[k] = dict(old[k], **good[k])
    os.makedirs(p.dir, exist_ok=True)
    write_json(p.path("mobile.json"), dict(out, **good, version=1))


def quality(p: Project) -> dict | None:
    """The verdict and the gates of an old analysis."""
    v, g = p.status.get("verdict") or {}, p.status.get("gates") or {}
    if not isinstance(v, dict) or not isinstance(g, dict) or not (v or g):
        return None
    names = {"0": "Posizionamento", "A": "Qualità percepita", "B": "Test con persone vere", "C": "Immagine di copertina"}
    risks = [plain(r.get("text") if isinstance(r, dict) else r) for r in v.get("risks") or []]
    return dict(summary=plain(v.get("summary")), color=v.get("color"), updated=p.status.get("updated"), risks=risks[:5], gates=[dict(name=names.get(k, plain(k)), state=x.get("state") if x.get("state") in ("pass", "fail", "pending") else "unknown", note=plain(x.get("note"))) for k, x in g.items() if isinstance(x, dict)])


def tests(p: Project) -> dict:
    t = p.json("_raw/idea_test.json")
    if t and norm(str(t.get("idea"))) not in ("", norm(p.name)):
        other, t = t.get("idea"), {}
    else:
        other = None
    t = t if t.get("steps") else dict(steps=il.TESTS)
    v = il.test_verdict(t)
    what = {s["key"]: s for s in t["steps"]}
    return dict(other=other, call=v["call"], started=any(r["asked"] for r in v["rows"]), rows=[dict(r, what=what[r["key"]]["what"], yes_when=what[r["key"]]["yes"]) for r in v["rows"]])


def actual(p: Project) -> list[dict]:
    names = dict(reviews_30d="Recensioni nei primi 30 giorni", copies_30d="Copie nei primi 30 giorni", copies_year1="Copie nel primo anno")
    rows = p.rows("metrics.csv")
    return [dict(key=k, label=n, value=next((num(r.get("value")) for r in reversed(rows) if r.get("metric") == k), None)) for k, n in names.items()]


def view(p: Project, readonly: bool = False) -> dict:
    m = model()
    st = stages(p, m)
    d = dict(game=p.name, folder=p.dir, today=p.today.isoformat(), readonly=readonly, empty=(not os.path.isdir(p.dir) or not os.listdir(p.dir)) and not os.path.exists(os.path.join(p.root, "GDD.md")), only_gdd=os.path.exists(os.path.join(p.root, "GDD.md")) and not (p.concept or p.status or p.pre or p.own), pitch=p.concept.get("pitch"), stages=st, forecast=outlook(p), market=market(p), store=store_texts(p), tests=tests(p), actual=actual(p),
             contents=(made := to_make(p)), places=(sent := to_send(p)), soon=outreach.soon(p, made, sent), phone=phone(p), quality=quality(p), accuracy=accuracy(p), docs=[{k: v for k, v in x.items() if k != "path"} for x in documents(p)], release=(release_day(p) or "") and release_day(p).isoformat(), questions=[str(q) for q in p.concept.get("open_questions") or []])
    return dict(d, notes=sorted(set(p.notes)))


# ---------------------------------------------------------------- changes
def set_step(p: Project, sid: str, done: bool):
    kind, _, rest = sid.partition(":")
    if kind == "cal":
        plan_steps.set_done(p.path("calendar.md"), [int(rest)], done)
    elif kind == "todo":
        t = todo_track.parse(p.path("TODO.md"))
        hit = [x for x in (t or {}).get("items", []) if key_of(x["action"]) == rest and not x["dropped"]]
        if len(hit) != 1:
            raise ValueError("la riga in TODO.md è cambiata: aggiorna la pagina e riprova")
        if hit[0]["done"] != done:
            (todo_track.mark_done if done else todo_track.reopen)(p.path("TODO.md"), f"#{hit[0]['n']}", today=p.today)
    elif kind == "own":
        s = next((x for x in p.own.get("steps") or [] if x["id"] == rest), None)
        if not s:
            raise ValueError("passo non trovato")
        s.update(done=done, on=p.today.isoformat() if done else None)
        p.save()
    elif kind == "std" and rest.split(":")[0] in ORDER:
        t = p.own.setdefault("ticked", {})
        t.update({sid: p.today.isoformat()}) if done else t.pop(sid, None)
        p.save()
    else:
        raise ValueError("passo non trovato")


def add_step(p: Project, stage: str, text: str, why: str = "", owner: str = "me", due: str | None = None) -> str:
    text = plain(text)
    if stage not in ORDER or owner not in OWNERS or not 3 <= len(text) <= 200 or (due and not day(due)):
        raise ValueError("servono una tappa, un testo da 3 a 200 caratteri e, se c'è, una data vera")
    s = dict(id=secrets.token_hex(4), stage=stage, text=text, why=plain(why)[:400], owner=owner, due=due or None, done=False)
    p.own.setdefault("steps", []).append(s)
    p.save()
    return "own:" + s["id"]


def set_stage(p: Project, stage: str, done: bool):
    if stage not in ORDER:
        raise ValueError("tappa sconosciuta")
    said = p.own.setdefault("stages", {})
    said[stage] = dict(done=done, on=p.today.isoformat())
    if done:
        return p.save()
    for s in ORDER[ORDER.index(stage) + 1:]:           # going back: what comes after is judged again from the files
        said.pop(s, None)
    p.save()


def record_test(p: Project, key: str, yes, asked, note: str = ""):
    if key not in {t["key"] for t in il.TESTS} or not isinstance(yes, int) or not isinstance(asked, int) or not 0 <= yes <= asked <= 1000 or asked < 1:
        raise ValueError("i sì non possono essere più delle persone sentite")
    p.writable("_raw/idea_test.json")
    path = p.path("_raw/idea_test.json")
    base = ["--launch-dir", p.dir, "--today", p.today.isoformat(), "test"]
    old = p.json("_raw/idea_test.json")
    if old and norm(str(old.get("idea"))) not in ("", norm(p.name)):
        os.replace(path, p.path(f"_raw/idea_test-{key_of(str(old.get('idea')))}.json"))      # another idea: kept beside, never overwritten
        old = {}
    quiet(il.main, [*base, "init", "--name", p.name]) if not old else None
    quiet(il.main, [*base, "record", "--key", key, "--yes", str(yes), "--asked", str(asked), "--note", plain(note)[:300]])


def quiet(f, *a):
    import contextlib
    import io
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return f(*a)
    except SystemExit as e:
        if e.code:
            raise ValueError(str(e.code)) from None


def save_plan(p: Project, change: dict, why: str = ""):
    """New game data: kept where it belongs, forecast redone and remembered."""
    change = clean(change)
    if not change:
        raise ValueError("niente da salvare")
    if "demo_reviews" in change:
        change["demo_positive"] = .8 * change["demo_reviews"]
    before = outlook(p)
    if p.pre:
        p.pre = dict(p.pre, **change)
        write_json(p.path("prelaunch.json"), p.pre)
    else:
        p.writable("prelaunch.json")
        p.own["plan"] = dict(p.own.get("plan") or {}, **change)
    g, basis = game_data(p)
    if g and g.get("price") and g.get("tags"):
        o = ask(g, p.today.isoformat())
        if o["ok"]:
            h = p.own.setdefault("history", [])
            if not h and before and before.get("ok"):
                h.append(dict(on=p.today.isoformat(), p=before["careful"], why="prima previsione"))
            h.append(dict(on=p.today.isoformat(), p=o["careful"], why=plain(why)[:120] or ", ".join(NAMES.get(k, k) for k in change if k in NAMES)))
            if basis == "dati":
                write_json(p.path("_raw/forecast.json"), o["full"])
                predictions.sync(p.dir, p.today, only="forecast")
    p.save()


NAMES = dict(price="prezzo", languages="lingue", multiplayer="co-op", tags="tag", demo_reviews="recensioni della demo", next_fest="Next Fest", demo_days="demo", costs="costi")


def record_metric(p: Project, key: str, value):
    if key not in {x["key"] for x in actual(p)} or not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value < 1e9:
        raise ValueError("serve un numero")
    rows, today = p.rows("metrics.csv"), p.today.isoformat()
    if p.has("metrics.csv") and not rows and os.path.getsize(p.path("metrics.csv")) > 60:
        raise ValueError("metrics.csv non si legge: correggilo prima, così non si perde niente")
    rows = [r for r in rows if not (r.get("date") == today and r.get("metric") == key)] + [dict(date=today, metric=key, value=f"{value:g}" if value < 1e6 else str(int(value)), note="dall'app")]
    os.makedirs(p.dir, exist_ok=True)
    with open(p.path("metrics.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "metric", "value", "note"], extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r.get("date") or "", r.get("metric") or "")))


def search_near(p: Project) -> str:
    """Games like this one, coming ones included. New since the last search = the alert."""
    if not os.path.exists(base_path()):
        raise ValueError("manca l'archivio dei giochi Steam: chiedi a Claude di avviare la raccolta (steam_base.py)")
    pitch, tags = search_words(p) or (None, None)
    if not pitch:
        raise ValueError("servono la frase del gioco in inglese e i tag")
    r = subprocess.run([sys.executable, os.path.join(HERE, "idea_lab.py"), "--db", base_path(), "--launch-dir", p.dir, "clones", "--pitch", pitch, "--name", p.name, "--tags", *tags], capture_output=True, text=True, encoding="utf-8", timeout=900, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if r.returncode or "{" not in r.stdout:
        raise ValueError("la ricerca non è riuscita: controlla la connessione e riprova")
    d, old = json.loads(r.stdout[r.stdout.index("{"):]), p.json("_raw/app_vicini.json")
    known = {x["appid"] for x in old.get("rows") or []}
    rows = [dict(x, new=bool(old) and x["appid"] not in known) for x in d["rows"] if norm(x["name"]) != norm(p.name)]
    write_json(p.path("_raw/app_vicini.json"), dict(on=p.today.isoformat(), rows=rows))
    n = sum(x["new"] for x in rows)
    return f"{len(rows)} giochi vicini" + (f", {n} nuovi" if n else ", nessuno nuovo" if old else "")


# ---------------------------------------------------------------- the server
def remember(folder: str) -> list[dict]:
    path = user_dir("app", "projects.json")
    try:
        ps = [x for x in load_json(path)["projects"] if isinstance(x, str)]
    except (OSError, ValueError, KeyError, TypeError):
        ps = []
    if folder:
        ps = [folder] + [x for x in ps if x != folder]
        write_json(path, dict(projects=ps[:20]))
    return [dict(folder=x, name=Project(x).name) for x in ps[:20] if os.path.isdir(x)]


class State:
    def __init__(self, folder: str, today: str | None = None):
        self.folder, self.today, self.key, self.job, self.touched = os.path.abspath(folder), today, secrets.token_urlsafe(24), dict(state="idle"), time.time()
        self.projects = remember(self.folder)

    def project(self) -> Project:
        return Project(self.folder, self.today)

    def warm(self):
        threading.Thread(target=self._warm, daemon=True).start()

    def _warm(self):
        try:
            load_peers(self.project())
        except Exception as e:  # noqa: BLE001  the page works without the real average
            print(f"media dei giochi simili non disponibile: {e.__class__.__name__}", file=sys.stderr)


def act(s: State, what: str, b: dict):
    p = s.project()
    if what == "step":
        set_step(p, str(b.get("id")), bool(b.get("done")))
    elif what == "step/add":
        add_step(p, str(b.get("stage")), str(b.get("text") or ""), str(b.get("why") or ""), str(b.get("owner") or "me"), b.get("due"))
    elif what == "stage":
        set_stage(p, str(b.get("id")), bool(b.get("done")))
    elif what == "test":
        record_test(p, str(b.get("key")), b.get("yes"), b.get("asked"), str(b.get("note") or ""))
    elif what == "metric":
        record_metric(p, str(b.get("key")), b.get("value"))
    elif what == "release":
        if b.get("date") and not day(b["date"]):
            raise ValueError("data non valida")
        p.own["release"] = b.get("date") or None
        p.save()
    elif what == "dates":
        outreach.set_dates(p, {k: v for k, v in b.items() if k in ("page", "demo", "release")})
    elif what == "hours":
        v = b.get("value")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 60:
            raise ValueError("quante ore a settimana? Serve un numero fra 1 e 60")
        p.own["hours"] = v
        p.save()
    elif what in ("content", "clip"):
        known = {x["id"] for x in to_make(p)["items" if what == "content" else "clips"]}
        if b.get("id") not in known:
            raise ValueError("contenuto non trovato")
        t = p.own.setdefault("made" if what == "content" else "clips", {})
        t.update({b["id"]: p.today.isoformat()}) if b.get("done") else t.pop(b["id"], None)
        p.save()
    elif what == "calendar":
        outreach.make_calendar(p, release_day(p), tags_of(p)[0])
    elif what == "post":
        outreach.log_post(p, str(b.get("id")), b.get("numbers"), b.get("done") is not False)
    elif what == "facts":
        outreach.set_facts(p, b.get("change") or {})
    elif what == "place":
        outreach.set_place(p, str(b.get("key")), b.get("state"), str(b.get("note") or ""), {x["key"]: x for x in to_send(p)["rows"]})
    elif what == "mobile":
        set_mobile(p, b.get("change") or {})
    elif what == "mobile/step":
        v = phone(p)
        if not v["ok"] or b.get("id") not in {x["id"] for x in v["steps"]}:
            raise ValueError("passo non trovato: ricarica la pagina")
        done = {k: d for k, d in outreach.as_dict(p.json("mobile.json").get("done")).items() if k != b["id"]}
        p.writable("mobile.json")
        write_json(p.path("mobile.json"), dict(p.json("mobile.json"), done=dict(done, **({b["id"]: p.today.isoformat()} if b.get("done") else {}))))
    elif what in ("mobile/place", "mobile/message"):
        v = phone(p)
        rows = {x["key"]: x for x in v.get("places") or []}
        if b.get("key") not in rows:
            raise ValueError("posto non trovato: ricarica la pagina")
        if what == "mobile/place":
            outreach.set_place(p, b["key"], b.get("state"), str(b.get("note") or ""), rows)
        else:
            italian = b["key"] in mobile.ITALIAN
            return mobile.message(p.name, p.concept.get("pitch" if italian else "pitch_en"), v["state"], v["chosen"], rows[b["key"]], p.own.get("facts") or {}, tags_of(p)[0])
    elif what == "place/mine":
        outreach.set_eligible(p, str(b.get("key")), bool(b.get("on")))
    elif what == "place/add":
        outreach.add_place(p, str(b.get("name") or ""), str(b.get("url") or "").strip(), b.get("deadline") or None)
    elif what == "place/remove":
        p.own["places"] = [x for x in p.own.get("places") or [] if "own:" + x["id"] != b.get("key")]
        (p.own.get("sent") or {}).pop(str(b.get("key")), None) if str(b.get("key")).startswith("own:") else None
        p.save()
    elif what == "message":
        r = next((x for x in to_send(p)["rows"] if x["key"] == b.get("key")), None)
        if not r:
            raise ValueError("posto non trovato: ricarica la pagina")
        return outreach.message(p, r, release_day(p), *tags_of(p))
    elif what == "plan":
        save_plan(p, b.get("change") or {}, str(b.get("why") or ""))
        s.warm()
    elif what == "whatif":
        g, _ = game_data(p)
        c = clean(b.get("change") or {})
        if "demo_reviews" in c:
            c.update(demo_positive=.8 * c["demo_reviews"], demo_days=max((g or {}).get("demo_days") or 0, 60) if c["demo_reviews"] else (g or {}).get("demo_days"))
        r = ask(dict(g or {}, **c), p.today.isoformat())
        r.pop("full", None)
        return r
    elif what == "search":
        if s.job["state"] != "running":
            s.job = dict(state="running")

            def run():
                try:
                    s.job = dict(state="done", text=search_near(p))
                except Exception as e:  # noqa: BLE001
                    s.job = dict(state="error", text=str(e) if isinstance(e, ValueError) else "la ricerca non è riuscita")
            threading.Thread(target=run, daemon=True).start()
        return s.job
    elif what == "open":
        f = os.path.abspath(str(b.get("folder") or ""))
        if not b.get("new") and f not in {x["folder"] for x in s.projects}:
            raise ValueError("progetto sconosciuto")
        s.folder, s.job = f, dict(state="idle")
        s.projects = remember(f)
        s.warm()
    else:
        raise KeyError(what)
    return None


FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.css": ("app.css", "text/css; charset=utf-8"), "/fonts.css": ("fonts.css", "text/css; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8")}


def handler(s: State):
    class H(http.server.BaseHTTPRequestHandler):
        server_version, sys_version, protocol_version = "gls", "", "HTTP/1.1"

        def log_message(self, *a):
            pass

        def out(self, code: int, body, kind="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
                         ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src data:; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def mine(self) -> bool:
            """Only this address: a site opened in the same browser cannot reach the app under another name."""
            port = self.server.server_address[1]
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            s.touched = time.time()
            path, _, query = self.path.partition("?")
            if not self.mine():
                return self.out(403, dict(error="indirizzo non ammesso"))
            if path in FILES:
                with open(os.path.join(UI, FILES[path][0]), "rb") as f:
                    data = f.read()
                return self.out(200, data.replace(b"__KEY__", s.key.encode()) if path == "/" else data, FILES[path][1])
            if path == "/api/ping":
                return self.out(200, dict(app="game-launch-strategist"))
            if self.headers.get("X-Key") != s.key:
                return self.out(403, dict(error="ricarica la pagina"))
            try:
                with LOCK:
                    if path == "/api/view":
                        return self.out(200, dict(view(s.project()), projects=s.projects, job=s.job))
                    if path == "/api/doc":
                        return self.out(200, document(s.project(), query.removeprefix("id=")))
            except KeyError:
                pass
            except Exception as e:  # noqa: BLE001
                return self.out(500, dict(error=f"errore nel leggere il progetto: {e.__class__.__name__}: {e}"))
            self.out(404, dict(error="non trovato"))

        def do_POST(self):
            s.touched = time.time()
            n = int(self.headers.get("Content-Length") or 0) if (self.headers.get("Content-Length") or "0").isdigit() else 0
            raw = self.rfile.read(n) if n <= 100_000 else b""
            if n > 100_000 or not self.mine() or not secrets.compare_digest((self.headers.get("X-Key") or "").encode(), s.key.encode()):
                self.close_connection = True
                return self.out(403, dict(error="ricarica la pagina"))
            what = self.path.removeprefix("/api/")
            if what == "quit":
                self.out(200, dict(ok=True))
                return threading.Thread(target=self.server.shutdown, daemon=True).start()
            try:
                b = json.loads(raw or b"{}")
                if not isinstance(b, dict):
                    raise ValueError("richiesta non valida")
                with LOCK:
                    r = act(s, what, b)
                    self.out(200, r if r is not None else dict(view(s.project()), projects=s.projects, job=s.job))
            except (ValueError, SystemExit) as e:
                self.out(400, dict(error=str(e) or "richiesta non valida"))
            except KeyError:
                self.out(404, dict(error="non trovato"))
            except Exception as e:  # noqa: BLE001
                self.out(500, dict(error=f"non salvato: {e.__class__.__name__}: {e}"))
    return H


def serve(folder: str, port: int = 0, today: str | None = None) -> tuple[http.server.ThreadingHTTPServer, State]:
    s = State(folder, today)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler(s))
    srv.daemon_threads = True
    s.warm()
    return srv, s


def running(folder: str) -> str | None:
    """An app already open on this computer: point it at this project instead of starting another."""
    try:
        r = load_json(user_dir("app", "server.json"))
        url = f"http://127.0.0.1:{int(r['port'])}"
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if json.load(op.open(url + "/api/ping", timeout=2)).get("app") != "game-launch-strategist":
            return None
        op.open(urllib.request.Request(url + "/api/open", data=json.dumps(dict(folder=folder, new=True)).encode(), headers={"X-Key": r["key"]}), timeout=20).read()
        return url
    except Exception:  # noqa: BLE001  no app, or an old file: start a new one
        return None


def export(p: Project, audience: str) -> str:
    """The same page in one file, without the server. What a reader should not see is not in it at all."""
    load_peers(p)
    v = view(p, readonly=True)
    v["folder"], v["notes"] = "", []
    docs = {d["id"]: document(p, d["id"]) for d in v["docs"]} if audience != "publisher" else {}
    if audience == "partner":
        docs = {k: d for k, d in docs.items() if not PARTNER_NO.search(d["file"] + d["title"])}
    v["docs"] = [d for d in v["docs"] if d["id"] in docs]
    if audience == "publisher":
        for s in v["stages"]:
            s["steps"] = []
        v.update(quality=None, questions=[], contents=None, tests=dict(rows=[]), phone=None)
        v["market"].update(alerts=[], gaps=[])
        v["accuracy"]["own"] = dict(rows=[], evaluated=0, hits=0)
    if audience != "private":                                            # who was contacted, and how it went, stays with the owner
        v.update(places=None, soon=[])
        if v["phone"]:
            v["phone"].update(places=[])
    if audience != "private" and v["forecast"]:
        v["forecast"].update(breakeven=None, history=[])
    read = lambda n: open(os.path.join(UI, n), encoding="utf-8").read()  # noqa: E731,SIM115
    data = json.dumps(dict(view=v, docs=docs), ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = read("index.html").replace("__KEY__", "")
    page = page.replace('<link rel="stylesheet" href="/fonts.css">', "<style>" + read("fonts.css") + "</style>").replace('<link rel="stylesheet" href="/app.css">', "<style>" + read("app.css") + "</style>")
    return page.replace('<script src="/app.js" defer></script>', "").replace("</body>", f'<script type="application/json" id="data">{data}</script><script>{read("app.js")}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launch-dir"); ap.add_argument("--today")
    sub = ap.add_subparsers(dest="cmd")
    o = sub.add_parser("open"); o.add_argument("--port", type=int, default=0); o.add_argument("--no-browser", action="store_true"); o.add_argument("--idle-hours", type=float, default=8)
    sub.add_parser("show")
    t = sub.add_parser("step"); t.add_argument("do", choices=["add", "done", "undo"]); t.add_argument("--id"); t.add_argument("--stage", choices=ORDER); t.add_argument("--text", default=""); t.add_argument("--why", default=""); t.add_argument("--owner", default="me", choices=OWNERS); t.add_argument("--due")
    e = sub.add_parser("export"); e.add_argument("-o", "--out", required=True); e.add_argument("--audience", default="private", choices=["private", "partner", "publisher"])
    argv = sys.argv[1:] if argv is None else list(argv)
    if not any(x in ("open", "show", "step", "export", "-h", "--help") for x in argv):
        argv = [*argv, "open"]
    known = {"--port", "--no-browser", "--idle-hours"}
    if "open" in argv and any(x.split("=")[0] in known for x in argv[: argv.index("open")]):      # `app.py --no-browser` without the word open
        argv = [x for x in argv if x != "open"]
        i = next(i for i, x in enumerate(argv) if x.split("=")[0] in known)
        argv.insert(i, "open")
    a = ap.parse_args(argv)
    folder = a.launch_dir
    if not folder:
        last = [] if os.path.isdir("launch") or os.path.exists("GDD.md") else remember("")
        folder = last[0]["folder"] if last else "launch"
    folder = os.path.abspath(folder)
    if a.cmd == "show":
        p = Project(folder, a.today)
        load_peers(p)
        print(json.dumps(view(p), ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "step":
        p = Project(folder, a.today)
        try:
            print(add_step(p, a.stage, a.text, a.why, a.owner, a.due) if a.do == "add" else set_step(p, a.id or "", a.do == "done") or "fatto")
        except ValueError as x:
            raise SystemExit(str(x)) from None
        return 0
    if a.cmd == "export":
        page = export(Project(folder, a.today), a.audience)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(page)
        print(f"scritto {os.path.abspath(a.out)} per: {a.audience}. Resta su questo computer finché non lo mandi tu")
        return 0
    url = running(folder)
    if url:
        print(f"app già aperta: {url}")
        return webbrowser.open(url) and 0 if not a.no_browser else 0
    srv, s = serve(folder, a.port, a.today)
    url, info = f"http://127.0.0.1:{srv.server_address[1]}", user_dir("app", "server.json")
    write_json(info, dict(port=srv.server_address[1], key=s.key, pid=os.getpid()))
    try:
        os.chmod(info, 0o600)
    except OSError:
        pass
    print(f"app aperta: {url}\nSi chiude dal pulsante «Chiudi l'app» o con Ctrl+C.", flush=True)

    def watch():
        while True:
            time.sleep(60)
            if time.time() - s.touched > a.idle_hours * 3600:
                return srv.shutdown()
    threading.Thread(target=watch, daemon=True).start()
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        try:
            if load_json(info).get("pid") == os.getpid():
                os.remove(info)
        except (OSError, ValueError):
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
