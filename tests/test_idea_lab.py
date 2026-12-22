#!/usr/bin/env python3
"""Idea lab: the market table on a made-up archive with a known answer, clones, the checks of ideas and concept, the quick test. No network."""
import contextlib
import io
import json
import os
import random
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
os.environ["GLS_HOME"] = os.path.join(tmp, "home")
sys.path.insert(0, os.path.join(ROOT, "scripts", "research"))
import idea_lab as il  # noqa: E402
import steam_base as sb  # noqa: E402

fails = []


def ok(what, cond):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


NAMES = {i + 1: n for i, n in enumerate(["Horror", "Puzzle", "Medieval", "Idler", "Relaxing", "Detective", "Mystery", "Cozy", "Racing", "Arcade", "Rhythm", "Space", "Robots", "Fishing", "Trains", "Dark", "Funny", "Cute", "Loot", "Hentai"])}
IDS = {v: k for k, v in NAMES.items()}
db = sb.open_db(os.path.join(tmp, "t.db"))
db.execute("insert or replace into meta values('tag_names', ?)", (json.dumps(NAMES),))
cols = [r[1] for r in db.execute("pragma table_info(games)")]
rnd, start = random.Random(3), 1735689600          # 2025-01-01


def add(appid, name, ts, tags, reviews, price=999, about="A plain game about nothing", dev=None, adult=0):
    d = dict(appid=appid, name=name, release_ts=ts, first_release_ts=ts, is_free=0, early_access=0, price_cents=price, tags=json.dumps([IDS[t] for t in tags]), categories="[]", developers=json.dumps([dev or f"d{appid}"]),
             publishers=json.dumps([dev or f"d{appid}"]), description=about, demos="[]", reviews_now=reviews, positive_now=reviews, adult=adult, seen_on="2026-12-21")
    d = {k: v for k, v in d.items() if k in cols}
    db.execute(f"insert into games({','.join(d)}) values({','.join('?' * len(d))})", list(d.values()))


plain = [n for n in NAMES.values() if n not in ("Hentai",)]
for i in range(9000):
    tags = rnd.sample(plain, 4)
    good, bad = {"Detective", "Trains"} <= set(tags), {"Racing", "Arcade"} <= set(tags)
    if i % 30 == 0:
        tags, good, bad = ["Detective", "Trains", rnd.choice(["Horror", "Cozy", "Dark"])], True, False
    win = rnd.random() < (.55 if good else .02 if bad else .15)
    add(i + 1, f"Game {i}", start + int(i / 9000 * 700 * 86400), tags, rnd.randint(100, 900) if win else rnd.randint(0, 12))
add(90001, "Tea of Terror", start + 100 * 86400, ["Horror", "Cozy"], 1200, about="Run a haunted tea shop and prepare bubble tea for ghostly customers")
add(90002, "Rail Baron", start + 100 * 86400, ["Trains"], 40, about="Lay railway tracks across the frozen north")
add(90003, "Adult thing", start + 100 * 86400, ["Hentai", "Puzzle"], 5000)
db.commit()

m = il.market(db)
ok("the planted gap comes first", set(m["rows"][0]["tags"]) >= {"Detective", "Trains"})
ok("it beats the average by a lot", m["rows"][0]["lift"] > 1.8)
ok("a poor combination is not in the table", all(not {"Racing", "Arcade"} <= set(r["tags"]) for r in m["rows"]))
ok("adult games are left out", all("Hentai" not in r["tags"] for r in m["rows"]))
ok("avoided tags disappear", all("Trains" not in r["tags"] for r in il.market(db, avoid=["Trains"])["rows"]))
ok("the fifths go from better to worse", len(m["fifths"]) == 5 and m["fifths"][0]["rate"] > m["fifths"][-1]["rate"])
text = il.market_md(m)
ok("the table shows the median game and its own test", "metà classifica" in text and "Prova" in text)

small = sb.open_db(os.path.join(tmp, "small.db"))
small.execute("insert or replace into meta values('tag_names', ?)", (json.dumps(NAMES),))
try:
    il.market(small)
    ok("an empty archive is refused", False)
except SystemExit as e:
    ok("an empty archive is refused", "steam_base.py daily" in str(e))

p = il.position(db, ["Racing", "Arcade", "Zzz"], None)
ok("unknown tags are reported", p["not_recognised"] == ["Zzz"])
a, b = il.sparks(db, 12, seed=5), il.sparks(db, 12, seed=5)
ok("sparks repeat with the same seed and change with another", a == b and a != il.sparks(db, 12, seed=6))

c = il.clones(db, "Prepare bubble tea in a haunted shop at night", ["Horror", "Cozy"], "tea of terror")
ok("the clone is found first", c["rows"][0]["appid"] == 90001)
ok("the same title is reported", c["same_name"] and c["same_name"][0]["appid"] == 90001)
ok("upcoming games are declared missing", c["upcoming_included"] is False)
db.execute("create table upcoming(appid integer primary key, name text, description text, tags text, release_ts integer, position integer, seen_on text)")
db.execute("insert into upcoming values(90010, 'Haunted Tea', 'Prepare bubble tea in a haunted shop during the night', ?, null, 12, '2026-12-21')", (json.dumps([IDS["Horror"], IDS["Cozy"]]),))
ok("a clone not yet released is found too", {"in arrivo"} & {r["state"] for r in il.clones(db, "Prepare bubble tea in a haunted shop at night", ["Horror", "Cozy"])["rows"][:2]})
try:
    il.clones(db, "un gioco", ["Horror"])
    ok("a pitch too poor is refused", False)
except SystemExit:
    ok("a pitch too poor is refused", True)


def idea(n, tags, **k):
    return dict(dict(id=f"I{n}", name=f"Idea {n}", pitch="Una frase breve", pitch_en="A short line", start="mercato", tags=tags, price=7.99, verbs=[f"verbo{n}"], loop="x", hook="x", clip="x", why_us="x", risk="x", stop_if="x", hours=[100, 200], web_search="x",
                     evidence=[dict(text="x", label="FATTO", source="s")] * 2, clones=[dict(name="a", verdict="diverso", difference="x")] * 3), **k)


sets = [["Horror", "Dark", "Mystery", "Detective", "Trains"], ["Idler", "Relaxing", "Cute", "Loot", "Space"], ["Puzzle", "Medieval", "Cozy", "Funny", "Fishing"], ["Racing", "Arcade", "Robots", "Rhythm", "Space"], ["Trains", "Relaxing", "Loot", "Puzzle", "Dark"]]
good = dict(team=dict(people=2, hours_week=10, weeks=20), ideas=[idea(i, t) for i, t in enumerate(sets)], discarded=[dict(idea="x", why="y")] * 10)
ok("complete ideas pass", il.check_ideas(good, NAMES) == [])


def broken(**k):
    d = json.loads(json.dumps(good))
    d["ideas"][0].update(k)
    return " ".join(il.check_ideas(d, NAMES))


ok("an existing equal game blocks the idea", "già un gioco uguale" in broken(clones=[dict(name="a", verdict="uguale", difference="x")] * 3))
ok("evidence without a source does not count", "prove [FATTO]" in broken(evidence=[dict(text="x", label="FATTO")] * 3))
ok("the web search is required", "web_search" in broken(web_search=""))
ok("tags Steam does not have are caught", "tag che Steam non ha" in broken(tags=["Horror", "Dark", "Mystery", "Trains", "Nope"]))
ok("two copies of one idea are caught", "stessa idea" in broken(tags=sets[1], verbs=["verbo1"]))
ok("four ideas are not five", "servono 5 idee" in " ".join(il.check_ideas(dict(good, ideas=good["ideas"][:4]), NAMES)))

small_games = [g for g in il.games(db, NAMES) if g["small"]]
gr = il.ground(small_games)
good["ideas"][3]["hours"] = [900, 1500]
rows = il.compare(good, gr, small_games)
ok("an idea too big for the team goes last", rows[-1]["id"] == "I3" and rows[-1]["fits"] == "troppo grande")
ok("money per hour is there", all(r["per_hour"] is not None for r in rows))
ok("the page says when the hours are missing", "Mancano le ore" in il.ideas_md(dict(good, team={}), il.compare(dict(good, team={}), gr, small_games)))

m = il.fc.load_model()
ok("the careful number never goes up", all(il.careful(p / 100, m) <= p / 100 for p in range(0, 101)) and il.careful(.4, m) < .4)
v = il.improve(small_games, good["ideas"][1])
ok("a stronger version never loses ground and uses at most two ingredients", v["p"] >= v["start"] and sum(x["kind"] == "ingrediente" for x in v["steps"]) <= 2)
ok("every change says what the game must become", all(x["must"] for x in v["steps"]))
ok("an avoided tag is never proposed", all(x["what"] not in ("Trains", "Detective") for x in il.improve(small_games, good["ideas"][1], team=dict(avoid=["Trains", "Detective"]))["steps"]))
ok("a target out of reach is declared", "non raggiunto" in il.improve_md(il.improve(small_games, good["ideas"][3], .99)))
q = il.peers(small_games, ["Detective", "Trains"], 9.99, 1)
ok("the real average finds the planted group and counts it right", q["tags"] == ["Detective", "Trains"] and q["rate"] > .4 and q["hits"] <= q["n"])

con = dict(name="Prova", pitch="Una frase", pitch_en="A line", intent="calma", audience="chi", difference="x", references=[dict(name="A", take="b", avoid="c")] * 2, genre="puzzle", loop_30s="x", loop_10m="x", session_end="x", verbs=[dict(verb="spingere", key="W", feel="pesante")] * 2,
           win="x", fail="x", progression="x", content={"livelli": 6}, first_hour=["m"] * 6, clips=["c"] * 5, style="lowpoly", world="city", landmark="torre", camera="first", mood="notte", palette=["#112233"] * 4, audio="vento", slice="x", price=6.99, tags=sets[0], short_description="Short",
           hours=[100, 200], milestones=[dict(name="t", hours=50, proof="p")] * 3, risks=[dict(risk="r", signal="s", answer="a")] * 3, out_of_scope=["a"] * 3, open_questions=["motore"])
ok("a complete concept passes", il.check_concept(con, NAMES, dict(people=2, hours_week=10, weeks=20)) == [])
ok("milestones must add up", any("tappe sommano" in x for x in il.check_concept(dict(con, hours=[400, 500]), NAMES)))
ok("a concept bigger than the team is refused", any("riduci il gioco" in x for x in il.check_concept(con, NAMES, dict(people=1, hours_week=2, weeks=10))))
ok("an empty concept lists every field", len(il.check_concept({}, NAMES)) == len(il.CONCEPT))
gdd = il.gdd_draft(con, {})
ok("the draft never locks and leaves the engine open", "status: draft" in gdd and "engine:" not in gdd and "Motore" in gdd)
ok("the draft keeps the engine the team stated", "engine: nucleon" in il.gdd_draft(con, dict(engine="nucleon")))


def run(*a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        il.main(["--launch-dir", os.path.join(tmp, "launch"), *a])
    return out.getvalue()


run("test", "init", "--name", "Prova")
try:
    run("test", "init", "--name", "Prova")
    ok("thresholds cannot be rewritten", False)
except SystemExit:
    ok("thresholds cannot be rewritten", True)
ok("few people are not a verdict", "Non ancora" in run("test", "record", "--key", "racconto", "--yes", "5", "--asked", "5"))
run("test", "record", "--key", "racconto", "--yes", "7", "--asked", "10")
run("test", "record", "--key", "gesto", "--yes", "6", "--asked", "8")
ok("all passed means go", "Avanti" in run("test", "record", "--key", "scelta", "--yes", "8", "--asked", "15"))
run("test", "record", "--key", "gesto", "--yes", "0", "--asked", "20")
ok("one failure means stop", "Fermati" in run("test", "verdict"))

kit = json.load(open(os.path.join(ROOT, "skillkit.json"), encoding="utf-8"))
cmd = next((c for c in kit["commands"] if c["name"] == "idea-gioco"), None)
body = open(os.path.join(ROOT, cmd["file"]), encoding="utf-8").read() if cmd else ""
ok("the command is installed for every host and recognised as ours", cmd and "onlyHosts" not in cmd and "game-launch-strategist" in body and "$ARGUMENTS" in body)
raise SystemExit(1 if fails else 0)
