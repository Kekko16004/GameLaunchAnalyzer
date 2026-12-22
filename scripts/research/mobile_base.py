#!/usr/bin/env python3
"""What really happens to phone games: a random sample of both stores and the Steam games that also exist on a phone.

  mobile_base.py android --files 60 --minutes 10     random pages of Google Play, from Google's own sitemaps
  mobile_base.py iphone --minutes 10                 random apps of the App Store, from Apple's own sitemaps
  mobile_base.py ports --minutes 10                  Steam games (from steam_base.py) with a phone version by the same studio
  mobile_base.py train [-o model.json]               tables and model read by mobile.py, tested on developers never seen
  mobile_base.py status

The skill ships a trained file: collecting again is needed only to refresh it, a few times a year.

Where each number comes from (public pages, read-only, slow on purpose; it stops when a store answers 403 or 429):
  Google Play app page          downloads counted by Google, exact release date, price, ads, purchases, votes (allowed by its robots.txt;
                                the store search is not allowed there and is never used)
  Apple lookup                  votes in the US store, price, languages, release date (official service, 20 calls a minute)

What it cannot know, and says so: money and advertising spend of other people's games are private; games removed from the stores are
missing, so the real average is worse than the one measured here; downloads of paid games include sales, Play Pass and free days;
price, ads and languages are the ones on the page today. Phone versions are found through the App Store, then looked up on Google Play
with the same package name: Android-only versions are missing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import math
import os
import random
import re
import sqlite3
import time
import unicodedata
import urllib.error

import forecast as fc
from common import Throttle, http_get, load_json, log, user_dir

HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(HERE, "data", "mobile_model.json")
PLAY, APPLE, LOOKUP = Throttle(0.25), Throttle(0.25), Throttle(3.1)
PLAY_MAPS = ("https://play.google.com/sitemaps/sitemaps-index-0.xml", "https://play.google.com/sitemaps/sitemaps-index-1.xml")
APPLE_MAPS = ("https://apps.apple.com/sitemaps_apps_index_app_1.xml", "https://apps.apple.com/sitemaps_apps_index_new-app_1.xml")
DAY = 86400
WINDOW = (180, 900)            # age in days of the games that count: old enough to have had their chance, recent enough to be today's market
CUTS = (100, 1000, 10000, 100000)
KEYS = ("age", "paid", "purchases", "ads", "dev", "genre", "shots")
SCHEMA = """
create table if not exists droid_ids(id text primary key);
create table if not exists droid(id text primary key, game int, j text, read_on text);
create table if not exists devs(url text primary key, n int);
create table if not exists ios_ids(id integer primary key);
create table if not exists ios(id integer primary key, game int, j text, read_on text);
create table if not exists ports(ios integer primary key, appid int, j text);
"""


class Refused(RuntimeError):
    """The store asked to stop."""


def base_path() -> str:
    return os.environ.get("GLS_MOBILE") or user_dir("base", "mobile.db")


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or base_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    db = sqlite3.connect(path, timeout=60)
    db.executescript(SCHEMA)
    return db


def fetch(url: str, th: Throttle) -> bytes | None:
    """The page, or None when it does not exist."""
    try:
        r = http_get(url, throttle=th, headers={"User-Agent": "Mozilla/5.0"}, retries=1, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Refused(f"lo store ha chiesto di fermarsi ({e.code}): riprova domani") from e
        if e.code == 404:
            return None
        raise
    return gzip.decompress(r) if r[:2] == b"\x1f\x8b" else r


def at(d, *path):
    """A value deep in the lists of a Google Play page, or None."""
    for k in path:
        try:
            d = d[k]
        except (IndexError, KeyError, TypeError):
            return None
    return d


def read_play(page: str) -> dict | None:
    """One Google Play app page -> facts. None when the page has another shape."""
    m = re.search(r"key: 'ds:5'.*?data:(.*?), sideChannel", page, re.S)
    try:
        a = json.loads(m.group(1))[1][2] if m else None
    except (ValueError, IndexError, TypeError):
        a = None
    cat = at(a, 79, 0, 0, 2)
    if not a or not cat:
        return None
    return dict(name=at(a, 0, 0), released=at(a, 10, 1, 0), downloads=at(a, 13, 2), votes=at(a, 51, 2, 1), score=at(a, 51, 0, 1), category=cat, purchases=at(a, 19, 0), ads=bool(at(a, 48)),
                price=(at(a, 57, 0, 0, 0, 0, 1, 0, 0) or 0) / 1e6, dev=at(a, 68, 0), dev_url=at(a, 68, 1, 4, 2), shots=len(at(a, 78, 0) or []), video=bool(at(a, 100, 0)))


def play_app(package: str) -> dict | None:
    r = fetch(f"https://play.google.com/store/apps/details?id={package}&hl=en&gl=US", PLAY)
    return read_play(r.decode("utf-8", "replace")) if r else None


def lookup(ids: list[int]) -> list[dict]:
    r = fetch("https://itunes.apple.com/lookup?country=us&id=" + ",".join(map(str, ids)), LOOKUP)
    return [x for x in json.loads(r or b"{}").get("results", []) if x.get("wrapperType") == "software"]


def is_game(x: dict) -> bool:
    return "6014" in (x.get("genreIds") or [])


def ios_facts(x: dict) -> dict:
    return dict(name=x.get("trackName"), artist=x.get("artistId"), dev=x.get("artistName"), seller=x.get("sellerName"), released=x.get("releaseDate"), price=x.get("price"), votes=x.get("userRatingCount") or 0, score=x.get("averageUserRating"),
                genres=[g for g in x.get("genres") or [] if g not in ("Games", "Entertainment")], languages=len(x.get("languageCodesISO2A") or []), package=x.get("bundleId"), size=int(x.get("fileSizeBytes") or 0), shots=len(x.get("screenshotUrls") or []))


def ts(iso: str | None) -> float | None:
    try:
        return dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


# ---------------------------------------------------------------- collection
def android(db, files: int, minutes: float, today: str) -> int:
    rnd, end = random.Random(today), time.time() + 60 * minutes
    if files:
        maps = [u for m in PLAY_MAPS for u in re.findall(r"<loc>([^<]*)", (fetch(m, PLAY) or b"").decode())]
        for u in rnd.sample(maps, min(files, len(maps))):
            db.executemany("insert or ignore into droid_ids values(?)", [(x.decode(),) for x in set(re.findall(rb"store/apps/details\?id=([\w.]+)", fetch(u, PLAY) or b""))])
        db.commit()
    todo = [r[0] for r in db.execute("select id from droid_ids where id not in (select id from droid)")]
    rnd.shuffle(todo)
    n = 0
    for i in todo:
        if time.time() > end:
            break
        o = play_app(i)
        db.execute("insert or replace into droid values(?,?,?,?)", (i, int(bool(o and o["category"].startswith("GAME"))) if o else -1, json.dumps(o, ensure_ascii=False), today))
        n += 1
        if n % 100 == 0:
            db.commit()
            log(f"[android] {n} pagine")
    known = {r[0] for r in db.execute("select url from devs")}
    for o in games(db, today):                                             # how many apps the studio has: it weighs more than most things
        if o["dev_url"] and o["dev_url"] not in known and WINDOW[0] <= o["age"] < WINDOW[1] and time.time() < end + 300:
            r = fetch("https://play.google.com" + o["dev_url"].replace("&amp;", "&") + "&hl=en&gl=US", PLAY)
            known.add(o["dev_url"])
            db.execute("insert or replace into devs values(?,?)", (o["dev_url"], len(set(re.findall(rb'href="/store/apps/details\?id=([\w.]+)"', r or b""))) or None))
    db.commit()
    return n


def iphone(db, minutes: float, today: str, files: int = 40) -> int:
    rnd, end = random.Random(today), time.time() + 60 * minutes
    maps = [u for m in APPLE_MAPS for u in re.findall(r"<loc>([^<]*)", (fetch(m, APPLE) or b"").decode())]
    for u in rnd.sample(maps, min(files, len(maps))):
        db.executemany("insert or ignore into ios_ids values(?)", [(int(x),) for x in set(re.findall(rb"/id(\d+)", fetch(u, APPLE) or b""))])
    db.commit()
    todo = [r[0] for r in db.execute("select id from ios_ids where id>=6444000000 and id not in (select id from ios)")]     # apps from the end of 2022 on
    rnd.shuffle(todo)
    n = 0
    for k in range(0, len(todo), 200):
        if time.time() > end:
            break
        part = todo[k:k + 200]
        got = {x["trackId"]: x for x in lookup(part)}
        db.executemany("insert or replace into ios values(?,?,?,?)", [(i, int(is_game(got[i])) if i in got else -1, json.dumps(ios_facts(got[i]), ensure_ascii=False) if i in got and is_game(got[i]) else None, today) for i in part])
        db.commit()
        n += len(part)
        log(f"[iphone] {n} app")
    return n


def slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", re.sub("[™®'’]", "", t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


COMMON = {"games", "game", "studio", "studios", "interactive", "entertainment", "inc", "llc", "ltd", "limited", "gmbh", "srl", "the", "co", "software", "digital", "productions", "team", "dev", "media", "company", "sp", "ab", "oy", "bv", "sas", "pty", "corp", "and", "publishing", "mobile"}


def studio_words(*names) -> set[str]:
    return {w for t in names for w in re.findall(r"[^\W_]+", str(t or "").lower()) if w not in COMMON and len(w) > 1}


def same_game(steam: str, phone: str) -> bool:
    """The same words at the start; a number that is only in one of the two names is a sequel, not the same game."""
    a, b = slug(steam), slug(phone)
    count = lambda t: {x for x in t.split("-") if re.fullmatch(r"\d+|i{2,3}|iv|vi{0,3}", x)}  # noqa: E731
    return bool(a and b) and count(a) == count(b) and (a == b or b.startswith(a) and len(a) > 5 or a.startswith(b) and len(b) > 8)


def ports(db, steam_db: str, minutes: float) -> int:
    """Name of the page in Apple's sitemaps = name on Steam, then the same studio: only then it is the same game."""
    st, names, end = sqlite3.connect(f"file:{steam_db}?mode=ro", uri=True), {}, time.time() + 60 * minutes
    for r in st.execute("select appid,name,developers,publishers,release_ts,price_cents,reviews_now,tags from games where reviews_now>=10 and name is not null"):
        s = slug(r[1])
        if len(s) >= 6:
            names.setdefault(s, []).append(r)
    known, found = {r[0] for r in db.execute("select ios from ports")}, {}
    for u in re.findall(r"<loc>([^<]*)", (fetch(APPLE_MAPS[0], APPLE) or b"").decode()):
        if time.time() > end:
            break
        for s, i in set(re.findall(rb"apple\.com/us/app/([^/\"<]+)/id(\d+)", fetch(u, APPLE) or b"")):
            parts = s.decode("ascii", "ignore").split("-")
            hit = next((names[p] for c in range(len(parts), 0, -1) if (p := "-".join(parts[:c])) in names and (c == len(parts) or len(p) >= 9)), None)
            if hit and int(i) not in known:
                found[int(i)] = hit
    n, ids = 0, list(found)
    for k in range(0, len(ids), 200):
        for x in lookup(ids[k:k + 200]):
            mine = studio_words(x.get("artistName"), x.get("sellerName"))
            g = next((g for g in found.get(x["trackId"], ()) if is_game(x) and mine & studio_words(g[2], g[3]) and same_game(g[1], x["trackName"])), None)
            if g:
                o = ios_facts(x)
                db.execute("insert or replace into ports values(?,?,?)", (x["trackId"], g[0], json.dumps(dict(ios=o, droid=play_app(o["package"]) if o["package"] else None, steam=dict(name=g[1], released=g[4], price=(g[5] or 0) / 100, reviews=g[6], tags=json.loads(g[7] or "[]")[:12])), ensure_ascii=False)))
                n += 1
        db.commit()
    return n


# ---------------------------------------------------------------- reading
def games(db, today: str) -> list[dict]:
    now, dev, out = ts(today + "T00:00:00+00:00"), dict(db.execute("select url, n from devs")), []
    for i, j in db.execute("select id, j from droid where game=1"):
        o = json.loads(j)
        if o and o.get("released") and o.get("downloads") is not None:
            out.append(dict(o, id=i, age=(now - o["released"]) / DAY, dev_n=dev.get(o["dev_url"])))
    return out


def model_of(o: dict) -> str:
    return "pagamento" if o["price"] > 0 else "acquisti" if o["purchases"] else "pubblicita" if o["ads"] else "niente"


def window(rs: list[dict]) -> list[dict]:
    return [o for o in rs if WINDOW[0] <= o["age"] < WINDOW[1]]


def share(xs: list[float], cuts=CUTS) -> dict:
    s = sorted(xs)
    q = lambda p: s[min(len(s) - 1, int(len(s) * p))]  # noqa: E731
    return dict(n=len(s), low=q(.1), q1=q(.25), mid=q(.5), q3=q(.75), high=q(.9), reach={str(c): round(sum(x >= c for x in s) / len(s), 4) for c in cuts}) if s else dict(n=0)


def grouped(rs: list[dict], key, value, least: int) -> dict:
    g: dict = {}
    for o in rs:
        for k in (key(o) if isinstance(key(o), list) else [key(o)]):
            if k is not None:
                g.setdefault(str(k), []).append(value(o))
    return {k: share(v) for k, v in sorted(g.items()) if len(v) >= least}


def size_of(n) -> str | None:
    return None if not n else "1" if n == 1 else "2-4" if n < 5 else "5-9" if n < 10 else "10+"


# ---------------------------------------------------------------- model
def genre_table(rs: list[dict], prior: float = 40.0) -> dict:
    """How far a genre is from the average, on the scale of the logarithm of downloads, pulled towards zero when the games are few."""
    m = sum(math.log10(1 + o["downloads"]) for o in rs) / len(rs)
    g: dict = {}
    for o in rs:
        g.setdefault(o["category"], []).append(math.log10(1 + o["downloads"]) - m)
    return {k: round(sum(v) / (len(v) + prior), 4) for k, v in g.items()}


def signals(o: dict, genres: dict) -> dict:
    return dict(age=math.log(max(30, o.get("age") or 365)), paid=float((o.get("price") or 0) > 0), purchases=float(bool(o.get("purchases"))), ads=float(bool(o.get("ads"))),
                dev=math.log(o["dev_n"]) if o.get("dev_n") else None, genre=genres.get(o.get("category"), 0.0), shots=min(8, o["shots"]) if o.get("shots") is not None else None)


def fit(rs: list[dict], cuts=CUTS) -> dict:
    genres = genre_table(rs)
    xs = [signals(o, genres) for o in rs]
    mean, sd = {}, {}
    for k in KEYS:
        v = [x[k] for x in xs if x[k] is not None] or [0.0]
        mean[k] = sum(v) / len(v)
        sd[k] = math.sqrt(sum((a - mean[k]) ** 2 for a in v) / len(v)) or 1.0
    X = [[1.0] + [(x[k] - mean[k]) / sd[k] if x[k] is not None else 0.0 for k in KEYS] for x in xs]
    w, start = {}, None
    for c in cuts:
        y = [int(o["downloads"] >= c) for o in rs]
        if min(sum(y), len(y) - sum(y)) < 25:
            continue
        start = fc.logit(X, y, start, l2=6.0)
        w[str(c)] = [round(v, 4) for v in start]
    return dict(weights=w, mean={k: round(v, 4) for k, v in mean.items()}, sd={k: round(v, 4) for k, v in sd.items()}, genres=genres)


def chances(m: dict, o: dict) -> dict[str, float]:
    """{downloads: probability of at least that many}, never increasing."""
    x, out, top = signals(o, m["genres"]), {}, 1.0
    z = [1.0] + [(x[k] - m["mean"][k]) / m["sd"][k] if x[k] is not None else 0.0 for k in KEYS]
    for c, w in sorted(m["weights"].items(), key=lambda r: int(r[0])):
        top = min(top, fc.sigmoid(sum(a * b for a, b in zip(w, z))))
        out[c] = round(top, 4)
    return out


def trial(rs: list[dict], parts: int = 5) -> dict:
    """Every studio is judged by a model that never saw any of its games; then the newest half by the oldest. It must beat the average and the genre."""
    of = lambda o: sum(ord(c) * (i + 7) for i, c in enumerate(str(o["dev"]))) % parts  # noqa: E731

    def run(pairs):
        seen: dict = {str(c): [] for c in CUTS}
        for train, test in pairs:
            m = fit(train)
            avg = {c: sum(o["downloads"] >= int(c) for o in train) / len(train) for c in seen}
            gen: dict = {}
            for o in train:
                gen.setdefault(o["category"], []).append(o["downloads"])
            for o in test:
                p = chances(m, o)
                for c in seen:
                    if c in p:
                        g = gen.get(o["category"], [])
                        seen[c].append((p[c], avg[c], (sum(d >= int(c) for d in g) + 20 * avg[c]) / (len(g) + 20), int(o["downloads"] >= int(c))))
        out = {}
        for c, v in seen.items():
            if v:
                y = [r[3] for r in v]
                out[c] = dict(n=len(v), seen=round(sum(y) / len(y), 4), auc=round(fc.auc([r[0] for r in v], y) or 0, 3), model=round(fc.brier([r[0] for r in v], y), 4), average=round(fc.brier([r[1] for r in v], y), 4), genre=round(fc.brier([r[2] for r in v], y), 4))
        return out
    order = sorted(rs, key=lambda o: -o["age"])
    a = run([([o for o in rs if of(o) != k], [o for o in rs if of(o) == k]) for k in range(parts)])
    b = run([(order[:len(order) // 2], order[len(order) // 2:])])
    good = lambda t: all(r["model"] < min(r["average"], r["genre"]) for c, r in t.items() if c in ("1000", "10000")) and {"1000", "10000"} <= set(t)  # noqa: E731
    return dict(studios=a, newest=b, usable=good(a) and good(b))


def port_rows(db, names: dict[int, str]) -> list[dict]:
    """One row per Steam game: its Android version when there is one."""
    best: dict = {}
    for appid, j in db.execute("select appid, j from ports"):
        r = json.loads(j)
        d, s = r["droid"], r["steam"]
        if not d or not d.get("released") or d.get("downloads") is None or not s["released"] or not s["price"] or not same_game(s["name"], r["ios"]["name"]):
            continue
        row = dict(name=s["name"], appid=appid, reviews=s["reviews"], steam_price=s["price"], downloads=d["downloads"], price=round(d["price"], 2), free=not d["price"], released=dt.datetime.fromtimestamp(d["released"], dt.timezone.utc).strftime("%Y-%m-%d"), gap=round((d["released"] - s["released"]) / DAY), package=r["ios"]["package"], tags=[names[t] for t in s["tags"] if t in names][:8])
        if row["gap"] < -30 or row["released"] < "2018":                  # born on the phone, or another age of the stores: never compared
            continue
        if appid not in best or row["downloads"] > best[appid]["downloads"]:
            best[appid] = row
    return sorted(best.values(), key=lambda r: r["name"].lower())


def train(db, today: str) -> dict:
    rs = window(games(db, today))
    if len(rs) < 300:
        raise SystemExit(f"servono almeno 300 giochi usciti da {WINDOW[0]}-{WINDOW[1]} giorni: ce ne sono {len(rs)}")
    names = {v: k for k, v in fc.load_model().get("tag_names", {}).items()} if os.path.exists(fc.SHIPPED) else {}
    names = names if names and all(isinstance(k, int) for k in names) else {int(k): v for k, v in fc.load_model().get("tag_names", {}).items() if str(k).isdigit()}
    now, ios = ts(today + "T00:00:00+00:00"), []
    for j, in db.execute("select j from ios where game=1"):
        o = json.loads(j)
        t = ts(o.get("released"))
        if t and WINDOW[0] <= (now - t) / DAY < WINDOW[1]:
            ios.append(o)
    value = lambda o: o["downloads"]  # noqa: E731
    return dict(trained_on=today, window=WINDOW, n=len(rs), pages=db.execute("select count(*) from droid").fetchone()[0], all=share([o["downloads"] for o in rs]),
                money=grouped(rs, model_of, value, 20), genre=grouped(rs, lambda o: o["category"], value, 25), dev=grouped(rs, lambda o: size_of(o["dev_n"]), value, 25),
                small=share([o["downloads"] for o in rs if o["dev_n"] and o["dev_n"] <= 4]), small_money=grouped([o for o in rs if o["dev_n"] and o["dev_n"] <= 4], model_of, value, 15),
                fit=dict(fit(rs), **trial(rs)),
                iphone=dict(n=len(ios), languages={k: v for k, v in grouped(ios, lambda o: "1-2" if o["languages"] < 3 else "3-5" if o["languages"] < 6 else "6+", lambda o: o["votes"], 25).items()}, all=share([o["votes"] for o in ios], (1, 10, 100, 1000))),
                ports=port_rows(db, names))


PORT = ("name", "reviews", "downloads", "price", "free", "released", "package", "steam_price", "gap", "tags")


def save(m: dict, path: str):
    """One Steam game per line, tags by number: a small file that can be read and compared."""
    tags = sorted({t for r in m["ports"] for t in r["tags"]})
    rows = [[[tags.index(t) for t in r["tags"]] if k == "tags" else r[k] for k in PORT] for r in m["ports"]]
    line = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    text = "{\n" + "".join(f"{line(k)}: {line(v)},\n" for k, v in m.items() if k != "ports") + f'"port_tags": {line(tags)},\n"ports": [\n' + ",\n".join(map(line, rows)) + "\n]\n}\n"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def read_model(path: str) -> dict:
    m = load_json(path)
    m["ports"] = [dict(zip(PORT, r), tags=[m["port_tags"][n] for n in r[-1]]) for r in m["ports"]]
    return m


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", help="default: base/mobile.db nella cartella dei dati (o GLS_MOBILE)")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("android")
    x.add_argument("--files", type=int, default=60)
    x.add_argument("--minutes", type=float, default=10)
    x = s.add_parser("iphone")
    x.add_argument("--minutes", type=float, default=10)
    x = s.add_parser("ports")
    x.add_argument("--minutes", type=float, default=10)
    x.add_argument("--steam", help="la base di steam_base.py")
    x = s.add_parser("train")
    x.add_argument("-o", "--out", default=None)
    s.add_parser("status")
    a = ap.parse_args(argv)
    db = connect(a.db)
    try:
        if a.cmd == "android":
            print(f"{android(db, a.files, a.minutes, a.today)} pagine lette")
        elif a.cmd == "iphone":
            print(f"{iphone(db, a.minutes, a.today)} app lette")
        elif a.cmd == "ports":
            print(f"{ports(db, a.steam or user_dir('base', 'steam.db'), a.minutes)} versioni per telefono trovate")
        elif a.cmd == "train":
            m = train(db, a.today)
            save(m, a.out or user_dir("base", "mobile_model.json"))
            print(f"{m['n']} giochi, {len(m['ports'])} versioni da Steam, modello {'usabile' if m['fit']['usable'] else 'non abbastanza buono: si mostrano solo le frequenze'}")
        else:
            c = lambda q: db.execute(q).fetchone()[0]  # noqa: E731
            print(f"Google Play: {c('select count(*) from droid')} pagine, {c('select count(*) from droid where game=1')} giochi · App Store: {c('select count(*) from ios where game=1')} giochi · versioni da Steam: {c('select count(*) from ports')}")
    except Refused as e:
        db.commit()
        raise SystemExit(str(e)) from e


def load_model() -> dict:
    """The newest between the shipped file and the one trained here."""
    own, m = user_dir("base", "mobile_model.json"), read_model(SHIPPED)
    if os.path.exists(own):
        try:
            mine = read_model(own)
            return mine if mine["trained_on"] > m["trained_on"] else m
        except (ValueError, KeyError, OSError, TypeError, IndexError):
            pass
    return m


if __name__ == "__main__":
    main()
