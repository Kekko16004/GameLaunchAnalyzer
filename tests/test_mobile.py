"""mobile.py: the game on the phone. Real counts, money declared as an estimate, dates of the stores respected, nothing sent by itself."""
import contextlib, datetime as dt, io, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "research"))
os.environ["GLS_HOME"] = tempfile.mkdtemp()
os.environ.pop("GLS_BASE", None)
import app, mobile as mo, mobile_base as mb
from common import load_json

DAY = "2026-12-22"
TODAY = dt.date.fromisoformat(DAY)
CONCEPT = dict(name="Prova", pitch="Una lanterna.", pitch_en="Light the lamp.", price=9.99, tags=["Incremental", "Automation", "Simulation", "Medieval"])
OWN = dict(dates=dict(page="2027-03-01", demo="2027-06-01"), release="2027-11-01", facts=dict(studio="Studio X", country="IT", email="a@example.com"))


def folder(mobile=None, own=OWN, raw=None):
    d = os.path.join(tempfile.mkdtemp(), "launch"); os.makedirs(os.path.join(d, "_raw"))
    for n, v in {"percorso.json": own, "_raw/concept.json": CONCEPT, "mobile.json": mobile}.items():
        if v is not None:
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                json.dump(v, f)
    if raw is not None:
        with open(os.path.join(d, "mobile.json"), "w", encoding="utf-8") as f:
            f.write(raw)
    return d


P = lambda d, day=DAY: app.Project(d, day)
class S:
    """The little the server gives to act()."""
    def __init__(self, d): self.d = d
    def project(self): return P(self.d)


V = lambda state, d=None: app.phone(P(d or folder(state)))


class Data(unittest.TestCase):
    def test_rules_and_places_are_whole_and_sourced(self):
        r, p = load_json(mo.RULES), load_json(mo.PLACES)
        g = dict(kind="port", platforms=["android"], reviews=5, on_steam=False, account="old", web=False)
        for x in r["steps"] + p["places"]:
            mo.holds(x["only"], g, [], "pagamento")                       # an unknown condition breaks here
        self.assertEqual(len({x["id"] for x in p["places"]}), len(p["places"]))
        for x in p["places"]:
            self.assertIn(x["when"], mo.WHEN); self.assertIn(x["chance"], ("alta", "media", "bassa"))
            self.assertTrue(x["source"].startswith("https://") and x["why"] and x["asks"] and x["read_on"], x["id"])
        for c in r["cases"]:
            self.assertTrue(c["source"].startswith("https://"))
        for k in ("paid_basis", "ads_basis", "unlock_basis"):
            self.assertTrue(r["money"][k])
        self.assertTrue({k.split(":")[1] for k in mo.ITALIAN} <= {x["id"] for x in p["places"]})

    def test_the_shipped_model_was_tested(self):
        m = mb.load_model()
        self.assertTrue(m["fit"]["usable"])
        self.assertGreater(m["n"], 500); self.assertGreater(len(m["ports"]), 200)
        self.assertGreater(m["fit"]["newest"]["1000"]["auc"], .6)


    def test_the_description_of_the_skill_fits_the_limit(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SKILL.md"), encoding="utf-8") as f:
            text = f.read().split("---")[1].split("description: >-", 1)[1].strip()
        self.assertLessEqual(len(text), 1024); self.assertIn("telefono", text)


    def test_the_genre_table_is_not_rosier_than_what_happened(self):
        m = mb.load_model(); rows = mo.market(m)
        seen, said = m["small"]["reach"]["1000"], sum(r["first"] * r["n"] for r in rows) / sum(r["n"] for r in rows)
        self.assertLess(abs(said - seen), .1)
        self.assertLess(max(r["first"] for r in rows), .7)


class Phone(unittest.TestCase):
    def test_nothing_is_said_before_the_choice(self):
        self.assertFalse(V(None)["ok"]); self.assertFalse(V(dict(kind="no"))["ok"])

    def test_a_game_not_yet_on_steam_waits_for_steam(self):
        v = V(dict(kind="port"))
        self.assertEqual(v["verdict"]["tone"], "wait")
        self.assertEqual(v["suggest"], "2028-01-30")
        self.assertEqual([w["id"] for w in v["ways"]], ["pagamento", "pubblicita", "acquisti"])
        for w in v["ways"]:
            self.assertLessEqual(w["downloads"]["low"], w["downloads"]["mid"]); self.assertLessEqual(w["downloads"]["mid"], w["downloads"]["high"])
            self.assertLessEqual(w["net"]["low"], w["net"]["high"]); self.assertGreaterEqual(w["n"], 25)

    def test_more_reviews_on_steam_more_downloads(self):
        mid = lambda n: V(dict(kind="port", steam_reviews=n))["ways"][0]["downloads"]["mid"]  # noqa: E731
        self.assertGreater(mid(3000), mid(30))

    def test_a_no_on_the_thumb_stops_and_wins_over_the_numbers(self):
        self.assertEqual(V(dict(kind="port", steam_reviews=5000, fit=dict(dito=False)))["verdict"]["tone"], "stop")

    def test_similar_games_look_like_the_game(self):
        tags = {r["package"]: {t.lower() for t in r["tags"]} for r in mb.load_model()["ports"]}
        rows = V(dict(kind="port"))["like"]
        self.assertGreaterEqual(sum(bool(tags[r["package"]] & {"incremental", "clicker", "idler", "automation"}) for r in rows), 6)

    def test_a_phone_game_by_a_newcomer_is_not_sold_as_a_business(self):
        v = V(dict(kind="new", category="GAME_PUZZLE"))
        self.assertEqual(v["verdict"]["tone"], "small")
        self.assertEqual(v["best"], max(v["ways"], key=lambda w: w["downloads"]["mid"])["id"])

    def test_steps_follow_the_account_and_the_date(self):
        ids = lambda **k: {s["id"]: s for s in V(dict(kind="port", release="2028-02-01", **k))["steps"]}  # noqa: E731
        old, new, unknown = ids(account="old"), ids(account="new"), ids()
        self.assertNotIn("dodici", old); self.assertIn("dodici", new)
        self.assertIn("Solo se", unknown["dodici"]["why"]); self.assertNotIn("Solo se il tuo account", new["dodici"]["why"])
        self.assertEqual(old["trader"]["due"], "2027-02-01")
        self.assertNotIn("mac", old); self.assertIn("mac", ids(platforms=["android", "ios"]))
        self.assertTrue(all(s["due"] for s in old.values()))

    def test_a_place_that_is_over_goes_away_unless_you_wrote_there(self):
        gone = next(x for x in load_json(mo.PLACES)["places"] if x["deadline"])
        g = dict(kind="port", release="2028-09-01")
        key = "mob:" + gone["id"]
        self.assertNotIn(key, {p["key"] for p in V(g)["places"]})
        d = folder(g, dict(OWN, sent={key: dict(state="mandato", on=DAY, name=gone["name"])}))
        self.assertIn(key, {p["key"] for p in V(None, d)["places"]})

    def test_messages_never_invent(self):
        v = V(dict(kind="port", release="2028-02-01", money="pagamento"))
        en = mo.message("Prova", "Light the lamp.", v["state"], "pagamento", next(p for p in v["places"] if p["kind"] == "publisher"), OWN["facts"], CONCEPT["tags"])
        self.assertIn("Studio X", en["body"]); self.assertIn("[video link]", en["blanks"]); self.assertIn("publisher", en["subject"])
        it = mo.message("Prova", None, v["state"], "pagamento", next(p for p in v["places"] if p["key"] == "mob:tuttoandroid"), {}, [])
        self.assertEqual(it["lang"], "it"); self.assertIn("[studio]", it["blanks"])


class State(unittest.TestCase):
    def test_one_answer_at_a_time_and_nothing_lost(self):
        d = folder(dict(kind="port", future="keep"))
        app.set_mobile(P(d), dict(fit=dict(dito=True))); app.set_mobile(P(d), dict(fit=dict(breve=False), price=2.99)); app.set_mobile(P(d), dict(price=None))
        s = P(d).json("mobile.json")
        self.assertEqual((s["fit"], s["future"], "price" in s), (dict(dito=True, breve=False), "keep", False))

    def test_wrong_values_are_refused(self):
        d = folder(dict(kind="port"))
        for bad in (dict(kind="boh"), dict(price=-1), dict(price=True), dict(release="domani"), dict(platforms=[]), dict(altro=1), {}, None, dict(fit=dict(dito="si"))):
            with self.assertRaises(ValueError):
                app.set_mobile(P(d), bad)
        self.assertEqual(P(d).json("mobile.json"), dict(kind="port"))

    def test_broken_files_never_break_the_page_and_are_not_overwritten(self):
        for raw in ("{rotto", "[1,2]", '{"kind":"port","price":"x","fit":3,"done":[1],"release":"boh"}'):
            v = app.view(P(folder(raw=raw)))
            self.assertIsNotNone(v["phone"])
        d = folder(raw="{rotto")
        with self.assertRaises(ValueError):
            app.set_mobile(P(d), dict(kind="new"))

    def test_the_app_keeps_phone_places_apart(self):
        d = folder(dict(kind="port", release="2028-02-01"))
        key = "mob:droid_gamers"
        key = key if key in {p["key"] for p in V(None, d)["places"]} else V(None, d)["places"][0]["key"]
        app.act(S(d), "mobile/place", dict(key=key, state="mandato"))
        self.assertEqual(next(p for p in V(None, d)["places"] if p["key"] == key)["state"], "mandato")
        self.assertNotIn(key, {r["key"] for r in app.to_send(P(d))["rows"]})
        app.act(S(d), "mobile/step", dict(id="trader", done=True))
        self.assertTrue(next(s for s in V(None, d)["steps"] if s["id"] == "trader")["done"])
        app.act(S(d), "mobile/step", dict(id="trader", done=False))
        self.assertFalse(next(s for s in V(None, d)["steps"] if s["id"] == "trader")["done"])
        with self.assertRaises(ValueError):
            app.act(S(d), "mobile/place", dict(key="mob:inventato", state="mandato"))

    def test_the_command_line(self):
        d = folder()
        def run(*a):
            with contextlib.redirect_stdout(io.StringIO()) as f:
                mo.main(["--launch-dir", d, "--today", DAY, *a])
            return f.getvalue()
        run("set", "kind=port", "price=2,99", "account=old")
        self.assertIn("## Come guadagnare", run("show")); self.assertIn("Mancano i giochi tolti", run("show"))
        self.assertIn("Simulazione", run("market"))
        with self.assertRaises(SystemExit) as e:
            run("set", "price=abc")
        self.assertIn("price", str(e.exception))
        with open(os.path.join(d, "ideas.json"), "w") as f:
            json.dump([dict(name="A", category="GAME_PUZZLE"), dict(name="B", tags=["Incremental"])], f)
        self.assertIn("| B | Simulazione", run("compare", "--ideas", os.path.join(d, "ideas.json")))


class Collect(unittest.TestCase):
    def test_only_allowed_pages_are_asked(self):
        with open(mb.__file__, encoding="utf-8") as f, open(mo.__file__, encoding="utf-8") as g:
            text = f.read() + g.read()
        for no in ("store/search?", "getreviews", "steamdb.info"):
            self.assertNotIn(no, text)

    def test_names_match_only_when_they_are_the_same_game(self):
        self.assertTrue(mb.same_game("Coin Flipper", "Coin Flipper"))
        self.assertFalse(mb.same_game("Coin Flipper", "Coin Flipper 2"))
        self.assertFalse(mb.same_game("Dungeon Warfare", "Dungeon Warfare II")); self.assertTrue(mb.same_game("Rip Them Off", "Rip Them Off: Mobile"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
