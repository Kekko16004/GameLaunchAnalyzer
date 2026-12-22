#!/usr/bin/env python3
"""The historical base: every paid and free game released on Steam in a period, with outcomes counted on exact dates and
signals that existed BEFORE the release. One SQLite file, resumable, stdlib only, no key needed.

  steam_base.py update  --from 2025-07-01 [--to 2026-11-20]   releases in the period: list, store data, demos
  steam_base.py measure [--max-requests 4000]                 outcomes (D30/D90/D365) and dated signals still missing
  steam_base.py ranks                                         today's order of the most wishlisted upcoming games
  steam_base.py daily                                         ranks + the last 45 days of releases + a slice of measures (radar.py)
  steam_base.py status                                        what is there, what is missing, how old it is
  steam_base.py export -o rows.csv                            one row per game, as the model reads it

Where each number comes from (public Steam endpoints, read-only):
  IStoreQueryService/Query, IStoreBrowseService/GetItems      list of games, price, tags, languages, demo and its release date
  store ajaxappreviews with start_date/end_date               exact number of reviews written inside a window
  ISteamNews/GetNewsForApp                                    announcements with their date
  store search, filter=popularwishlist                        order of the most wishlisted upcoming games (a position, never a count)

What it cannot know, and says so: units sold and wishlists of other people's games are private; games removed from the store are
missing; price, tags and languages are the ones on the page the day they were read (`seen_on`), not the day of release.
A value that was not read stays NULL. NULL is never zero.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import html
import json
import os
import re
import sqlite3
import urllib.parse

import common
from common import Throttle, get_json, log, user_dir

API = "https://api.steampowered.com/"
CTX = {"language": "english", "country_code": "US"}
WANT = {"include_release": True, "include_reviews": True, "include_tag_count": 20, "include_basic_info": True, "include_platforms": True,
        "include_supported_languages": True, "include_trailers": True, "include_screenshots": True, "include_all_purchase_options": False}
REVIEWS = ("https://store.steampowered.com/ajaxappreviews/{appid}?json=1&num_per_page=0&language=all&purchase_type=all&filter=recent"
           "&start_date={a}&end_date={b}&date_range_type=include")
NEWS = API + "ISteamNews/GetNewsForApp/v2/?appid={appid}&count=200&maxlength=1"
WISHED = "https://store.steampowered.com/search/results/?query&start={start}&count=100&filter=popularwishlist&infinite=1"
DAY = 86400
HORIZONS = (30, 90, 365)
SMALL = 10            # under this many reviews in total, the outcome is the total itself (an upper bound): no request is spent
STORE, WEB = Throttle(0.22), Throttle(0.12)

SCHEMA = """
create table if not exists games(appid integer primary key, name text, release_ts integer, first_release_ts integer, is_free int, early_access int,
  price_cents int, tags text, categories text, n_languages int, n_audio int, n_trailers int, n_screenshots int, developers text, publishers text,
  description text, demos text, reviews_now int, positive_now int, adult int, seen_on text);
create table if not exists demos(appid integer primary key, parent int, release_ts int, reviews_now int, seen_on text);
create table if not exists windows(appid int, kind text, total int, positive int, read_on text, primary key(appid, kind));
create table if not exists news(appid integer primary key, items text, read_on text);
create table if not exists ranks(day text, appid int, position int, name text, primary key(day, appid));
create table if not exists meta(key text primary key, value text);
create index if not exists g_rel on games(release_ts);
"""


def ts(d: str) -> int:
    return int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp())


def day(t: int | None) -> str | None:
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat() if t else None


def open_db(path: str | None = None) -> sqlite3.Connection:
    path = path or user_dir("base", "steam.db")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    db = sqlite3.connect(path, timeout=60)
    db.row_factory = sqlite3.Row
    db.execute("pragma journal_mode=wal")
    db.executescript(SCHEMA)
    return db


def service(name: str, payload: dict) -> dict:
    return get_json(API + name + "/v1/?" + urllib.parse.urlencode({"input_json": json.dumps(payload)}), throttle=WEB, timeout=60).get("response") or {}


def flat(i: dict, seen: str) -> dict:
    """One GetItems record -> one row of `games`."""
    rel, info = i.get("release") or {}, i.get("basic_info") or {}
    rv = (i.get("reviews") or {}).get("summary_filtered") or {}
    po = i.get("best_purchase_option") or {}
    langs = i.get("supported_languages") or []
    cats = i.get("categories") or {}
    shots = i.get("screenshots") or {}
    demos = [d["appid"] for d in (i.get("related_items") or {}).get("demos") or [] if d.get("appid")] or list((i.get("related_items") or {}).get("demo_appid") or [])
    cents = po.get("original_price_in_cents") or po.get("final_price_in_cents")
    n = int(rv.get("review_count") or 0)
    return dict(appid=i["appid"], name=i.get("name"), release_ts=rel.get("steam_release_date"), first_release_ts=rel.get("original_steam_release_date") or rel.get("original_release_date"),
                is_free=int(bool(i.get("is_free"))), early_access=int(bool(i.get("is_early_access") or rel.get("is_early_access"))), price_cents=int(cents) if cents else None,
                tags=json.dumps(i.get("tagids") or []), categories=json.dumps(sorted(x for v in cats.values() if isinstance(v, list) for x in v)),
                n_languages=sum(bool(x.get("supported")) for x in langs) or None, n_audio=sum(bool(x.get("full_audio")) for x in langs),
                n_trailers=sum(len(v) for v in (i.get("trailers") or {}).values() if isinstance(v, list)),
                n_screenshots=len(shots.get("all_ages_screenshots") or []) + len(shots.get("mature_content_screenshots") or []),
                developers=json.dumps([x.get("name") for x in info.get("developers") or []]), publishers=json.dumps([x.get("name") for x in info.get("publishers") or []]),
                description=info.get("short_description"), demos=json.dumps(demos), reviews_now=n, positive_now=round(n * (rv.get("percent_positive") or 0) / 100),
                adult=int(3 in (i.get("content_descriptorids") or [])), seen_on=seen)


def put(db, table: str, row: dict):
    db.execute(f"insert or replace into {table}({','.join(row)}) values({','.join('?' * len(row))})", list(row.values()))


def items(appids: list[int]) -> list[dict]:
    out = []
    for k in range(0, len(appids), 200):
        r = service("IStoreBrowseService/GetItems", {"ids": [{"appid": a} for a in appids[k:k + 200]], "context": CTX, "data_request": WANT})
        out += [i for i in r.get("store_items") or [] if i.get("success") == 1 and i.get("appid")]
    return out


def update(db, d0: str, d1: str, today: str) -> int:
    """All games released between d0 and d1 (inclusive), newest first, plus their demos."""
    lo, hi, start, n = ts(d0), ts(d1) + DAY, 0, 0
    while True:
        r = service("IStoreQueryService/Query", {"query": {"start": start, "count": 1000, "sort": 40, "filters": {"released_only": True, "type_filters": {"include_games": True}}},
                                                 "context": CTX, "data_request": {"include_release": True}})
        got = r.get("store_items") or []
        dates = {i["appid"]: (i.get("release") or {}).get("steam_release_date") or 0 for i in got if i.get("appid")}
        want = [a for a, t in dates.items() if lo <= t < hi]
        for i in items(want):
            put(db, "games", flat(i, today))
            n += 1
        db.commit()
        known = [t for t in dates.values() if t]
        log(f"{start + len(got)} letti, {n} nel periodo, arrivato al {day(min(known)) if known else '?'}")
        if not got or (known and max(known) < lo) or start > 200000:
            break
        start += 1000
    want = {d: g["appid"] for g in db.execute("select appid, demos from games where demos != '[]' and release_ts >= ? and release_ts < ?", (lo, hi)) for d in json.loads(g["demos"])}
    for i in items(sorted(want)):
        put(db, "demos", dict(appid=i["appid"], parent=want.get(i["appid"]), release_ts=(i.get("release") or {}).get("steam_release_date"),
                               reviews_now=int(((i.get("reviews") or {}).get("summary_filtered") or {}).get("review_count") or 0), seen_on=today))
    prev = db.execute("select value from meta where key='from'").fetchone()
    db.execute("insert or replace into meta values('from', ?)", (min(d0, prev["value"]) if prev else d0,))
    db.execute("insert or replace into meta values('updated_on', ?)", (today,))
    db.commit()
    return n


def count_reviews(appid: int, a: int, b: int) -> tuple[int, int] | None:
    """Reviews written in [a, b): (total, positive). None when Steam did not answer with a total."""
    try:
        d = get_json(REVIEWS.format(appid=appid, a=a, b=b), throttle=STORE)     # common.get_json asks again on Steam's own timeouts
    except Exception as e:  # noqa: BLE001 - one game must not stop the run; the hole stays declared
        log(f"non letto, recensioni {appid}: {e.__class__.__name__}")
        return None
    s = d.get("query_summary") or {}
    return None if d.get("success") != 1 or s.get("total_reviews") is None else (int(s["total_reviews"]), int(s.get("total_positive") or 0))


def mix(appid: int) -> int:
    """A fixed shuffle: a run stopped halfway leaves a random sample of the games, not the newest or the oldest ones."""
    return appid * 2654435761 % 2 ** 32


def todo(db, now: int, since: int = 0, kinds: list[str] | None = None) -> list[tuple]:
    """Requests still to make: (priority, kind, appid, start, end or known total). Outcomes only when their horizon has fully passed.
    Games released before `since` count only as the past of a studio: their first 90 days, when the studio released again later."""
    done = {(r["appid"], r["kind"]) for r in db.execute("select appid, kind from windows")}
    out = []
    games = db.execute("select appid, release_ts, reviews_now, developers from games where release_ts > 0 and release_ts < ? order by release_ts desc", (now,)).fetchall()
    by, past = {}, set()
    for g in reversed(games):                                    # oldest first
        for m in {x for x in json.loads(g["developers"]) if x}:
            old = by.setdefault(m, [])
            if g["release_ts"] >= since:                         # its two most reviewed earlier games are enough to know the studio's best
                past.update(x["appid"] for x in sorted((x for x in old if x["release_ts"] + 90 * DAY < g["release_ts"]), key=lambda x: -(x["reviews_now"] or 0))[:2])
            old.append(g)
    for g in games:
        r, a = g["release_ts"], g["appid"]
        big = (g["reviews_now"] or 0) >= SMALL
        again = a in past
        for prio, h in ((0, 30), (3, 90), (4, 365)):
            if r < since and not (h == 90 and again):
                continue
            if r + h * DAY <= now - 2 * DAY and (a, f"d{h}") not in done:
                out.append((2 if r < since else prio, f"d{h}", a, r - DAY, r + h * DAY) if big else (-1, f"d{h}", a, None, g["reviews_now"] or 0))
    rel = {g["appid"]: g["release_ts"] for g in games}
    for d in db.execute("select appid, parent, release_ts, reviews_now from demos"):
        r = rel.get(d["parent"])
        if r and r >= since and d["release_ts"] and d["release_ts"] < r - DAY and (d["appid"], "demo_pre") not in done:
            few = (d["reviews_now"] or 0) < 3
            out.append((-1, "demo_pre", d["appid"], None, d["reviews_now"] or 0) if few else (0, "demo_pre", d["appid"], 1, r - DAY, d["parent"]))
    return sorted((x for x in out if not kinds or x[0] == -1 or x[1] in kinds), key=lambda x: (x[0], mix(x[-1] if len(x) == 6 else x[2])))


def measure(db, today: str, budget: int = 4000, workers: int = 10, since: int = 0, kinds: list[str] | None = None) -> dict:
    now, n, holes = ts(today), 0, 0
    jobs = [] if kinds == ["news"] else todo(db, now, since, kinds)
    for _, kind, a, _s, total in [j[:5] for j in jobs if j[0] == -1]:                       # few reviews ever: no request needed
        db.execute("insert or replace into windows values(?,?,?,?,?)", (a, kind, total, None, today))
    db.commit()
    miss = sorted((r["appid"] for r in db.execute("select appid from games where release_ts >= ? and release_ts < ? and appid not in (select appid from news)", (since, now))), key=mix) if not kinds or "news" in kinds else []
    jobs = [j[:5] for j in jobs if j[0] != -1]
    # announcements and outcomes advance together through the same shuffle: a game is useful only when both are read
    share = max(budget * 3 // 5, budget - len(jobs))
    miss = miss[:share]
    jobs = jobs[:budget - len(miss)]
    with cf.ThreadPoolExecutor(workers) as ex:
        for k in range(0, len(jobs), 480):
            part = jobs[k:k + 480]
            res = list(ex.map(lambda j: count_reviews(j[2], j[3], j[4]), part))
            for (_, kind, a, _s, _e), v in zip(part, res):
                if v is None:
                    holes += 1
                    continue
                db.execute("insert or replace into windows values(?,?,?,?,?)", (a, kind, v[0], v[1], today))
                n += 1
            db.commit()
            if all(v is None for v in res):
                log("Steam non risponde: mi fermo, si riprende da qui al prossimo giro")
                break
            if k % 4800 == 0:
                log(f"misure {k + len(part)}/{len(jobs)}")
    for k in range(0, len(miss), 200):
        with cf.ThreadPoolExecutor(workers) as ex:
            res = list(ex.map(read_news, miss[k:k + 200]))
        for a, v in zip(miss[k:k + 200], res):
            if v is None:
                holes += 1
            else:
                db.execute("insert or replace into news values(?,?,?)", (a, json.dumps(v), today))
        db.commit()
        if all(v is None for v in res):
            break
    return dict(measured=n, holes=holes, news=len(miss), left=len(todo(db, now, since, kinds)))


KINDS = {"demo": r"\bdemo\b", "fest": r"next ?fest", "playtest": r"play-?test", "date": r"release date|launch(es|ing)? on|coming (on )?(january|february|march|april|may|june|july|august|september|october|november|december)"}


def read_news(appid: int) -> list | None:
    """[timestamp, kinds] of each official announcement; [] = read, none found; None = not read."""
    try:
        n = get_json(NEWS.format(appid=appid), throttle=WEB).get("appnews") or {}
    except Exception:  # noqa: BLE001 - a refusal is a hole, never "no announcements"
        return None
    return [[x["date"], [k for k, rx in KINDS.items() if re.search(rx, x.get("title") or "", re.I)]] for x in n.get("newsitems") or [] if x.get("date") and x.get("feedname") == "steam_community_announcements"]


def ranks(db, today: str, pages: int = 60) -> int:
    """Position of every upcoming game in Steam's own 'top wishlisted' order. A missed day cannot be recovered."""
    n = 0
    for k in range(pages):
        d = common.safe_json(WISHED.format(start=k * 100), throttle=STORE)
        found = re.findall(r'data-ds-appid="(\d+)".*?class="title">([^<]*)', d.get("results_html") or "", re.S)
        if not found:
            break
        for a, name in found:
            n += 1
            db.execute("insert or ignore into ranks values(?,?,?,?)", (today, int(a), n, html.unescape(name)))
        db.commit()
        if n >= int(d.get("total_count") or 0):
            break
    return n


HISTORY = 540          # days of releases a new archive starts from
RECENT = 45


def daily(db, today: str, budget: int = 2500) -> dict:
    """What a day needs. The first run also loads the last 18 months of releases (a few minutes); the outcomes of those games then
    arrive a slice per day, in random order, until the past is complete. Only the wishlist order cannot be recovered if a day is missed."""
    problems = []
    got = ranks(db, today)
    if not got:
        problems.append("ordine dei più desiderati non letto")
    back = lambda n: (dt.date.fromisoformat(today) - dt.timedelta(days=n)).isoformat()  # noqa: E731
    first = db.execute("select value from meta where key='from'").fetchone()
    last = db.execute("select value from meta where key='updated_on'").fetchone()
    gap = (dt.date.fromisoformat(today) - dt.date.fromisoformat(last["value"])).days if last else 0
    n = update(db, back(max(RECENT, gap + 7)) if first else back(HISTORY), today, today)
    if not n:
        problems.append("nessuna uscita letta")
    r = measure(db, today, budget, since=ts(back(HISTORY)))      # older games are read only as the past of a studio
    if r["holes"] > max(5, 0.05 * (r["measured"] + r["news"])):
        problems.append(f"{r['holes']} letture senza risposta: si riprovano al prossimo giro")
    return dict(ranks=got, games=n, **r, problems=problems)


def rows(db, until: int | None = None) -> list[dict]:
    """One row per game with outcome and signals; every signal is dated before the release or marked as read later (page_*)."""
    win = {(r["appid"], r["kind"]): r for r in db.execute("select * from windows")}
    demo = {}
    for d in db.execute("select * from demos"):
        demo.setdefault(d["parent"], []).append(d)
    news = {r["appid"]: json.loads(r["items"]) for r in db.execute("select * from news")}
    games = [dict(g) for g in db.execute("select * from games where release_ts is not null order by release_ts")]
    past: dict[str, list] = {}
    out = []
    for g in games:
        a, r = g["appid"], g["release_ts"]
        w = lambda k, aid=a: win.get((aid, k))  # noqa: E731
        ds = [d for d in demo.get(a, []) if d["release_ts"] and d["release_ts"] < r - DAY]
        dv = [w("demo_pre", d["appid"]) for d in ds]
        nw = news.get(a)
        pre = [x for x in nw or [] if x[0] < r - DAY]
        makers = {x for x in json.loads(g["developers"]) if x}
        pubs = {x for x in json.loads(g["publishers"]) if x}
        # earlier games: their reviews in the first 90 days, and only if those 90 days had ended before this release
        mine = {x["appid"]: x for m in makers for x in past.get("d:" + m, [])}.values()
        theirs = {x["appid"]: x for m in pubs for x in past.get("p:" + m, [])}.values()
        ok = lambda v: [x["d90"] for x in v if x["d90"] is not None and x["r"] + 90 * DAY < r]  # noqa: E731
        d30, d90, d365 = w("d30"), w("d90"), w("d365")
        o = dict(appid=a, name=g["name"], developers=sorted(makers), release=day(r), is_free=g["is_free"], early_access=g["early_access"], price=(g["price_cents"] or 0) / 100 if g["price_cents"] is not None else None,
                 tags=json.loads(g["tags"]), categories=json.loads(g["categories"]), adult=g["adult"],
                 page_languages=g["n_languages"], page_audio=g["n_audio"], page_screenshots=g["n_screenshots"], page_trailers=g["n_trailers"], description=g["description"],
                 d30=d30["total"] if d30 else None, d90=d90["total"] if d90 else None, d365=d365["total"] if d365 else None,
                 d30_positive=d30["positive"] if d30 else None, new_game=int(not g["first_release_ts"] or g["first_release_ts"] > r - 30 * DAY),
                 demo_days=round((r - min(d["release_ts"] for d in ds)) / DAY) if ds else 0, demo_reviews=None if any(x is None for x in dv) else sum(x["total"] for x in dv),
                 demo_positive=None if any(x is None for x in dv) else sum(x["positive"] or 0 for x in dv),
                 news_read=nw is not None, news_n=len(pre), news_days=round((r - min(x[0] for x in pre)) / DAY) if pre else 0, news_60=sum(x[0] > r - 60 * DAY for x in pre),
                 news_fest=sum("fest" in x[1] for x in pre), news_demo=sum("demo" in x[1] for x in pre), news_playtest=sum("playtest" in x[1] for x in pre),
                 dev_games=len(mine), dev_best=max(ok(mine), default=0), pub_games=len(theirs), pub_best=max(ok(theirs), default=0), self_published=int(bool(makers & pubs) or not pubs))
        out.append(o)
        rec = dict(appid=a, r=r, d90=o["d90"])
        for m in makers:
            past.setdefault("d:" + m, []).append(rec)
        for m in pubs:
            past.setdefault("p:" + m, []).append(rec)
    return out if until is None else [o for o in out if ts(o["release"]) < until]


def status(db, today: str) -> dict:
    one = lambda s, *a: db.execute(s, a).fetchone()[0]  # noqa: E731
    meta = {r["key"]: r["value"] for r in db.execute("select * from meta")}
    since = ts(today) - HISTORY * DAY
    left = [j for j in todo(db, ts(today), since) if j[0] != -1]
    return dict(updated_on=meta.get("updated_on"), covers_from=meta.get("from"), games=one("select count(*) from games"), oldest=day(one("select min(release_ts) from games")), newest=day(one("select max(release_ts) from games")),
                outcomes={k: one("select count(*) from windows where kind=?", k) for k in ("d30", "d90", "d365")}, demos=one("select count(*) from demos"), news=one("select count(*) from news"),
                missing_measures=len(left), missing_news=one("select count(*) from games where release_ts >= ? and appid not in (select appid from news)", since),
                rank_days=one("select count(distinct day) from ranks"), last_rank_day=one("select max(day) from ranks"),
                never_available=["copie vendute degli altri", "wishlist degli altri", "giochi tolti dallo store"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db"); ap.add_argument("--today", default=dt.date.today().isoformat())
    s = ap.add_subparsers(dest="cmd", required=True)
    u = s.add_parser("update"); u.add_argument("--from", dest="d0", required=True); u.add_argument("--to", dest="d1")
    m = s.add_parser("measure"); m.add_argument("--max-requests", type=int, default=4000); m.add_argument("--from", dest="d0"); m.add_argument("--kinds", nargs="*", help="d30 d90 d365 demo_pre news (default: all)")
    s.add_parser("ranks"); s.add_parser("status")
    d = s.add_parser("daily"); d.add_argument("--max-requests", type=int, default=2500)
    e = s.add_parser("export"); e.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    db = open_db(a.db)
    if a.cmd == "update":
        print(update(db, a.d0, a.d1 or a.today, a.today), "giochi")
    elif a.cmd == "measure":
        print(json.dumps(measure(db, a.today, a.max_requests, since=ts(a.d0) if a.d0 else 0, kinds=a.kinds)))
    elif a.cmd == "ranks":
        print(ranks(db, a.today), "posizioni")
    elif a.cmd == "daily":
        r = daily(db, a.today, a.max_requests)
        print(json.dumps(r))
        if r["problems"]:
            log("WARN " + "; ".join(r["problems"]))
            return 2
    elif a.cmd == "status":
        print(json.dumps(status(db, a.today), ensure_ascii=False, indent=1))
    else:
        rs = rows(db)
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0])); w.writeheader()
            w.writerows({k: json.dumps(v) if isinstance(v, list) else v for k, v in r.items()} for r in rs)
        print(len(rs), "righe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
