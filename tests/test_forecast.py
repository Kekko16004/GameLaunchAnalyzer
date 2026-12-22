"""Offline tests of the historical base (steam_base.py) and of the forecast (forecast.py): no network."""
import json, os, random, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "research"))
os.environ["GLS_HOME"] = tempfile.mkdtemp()
import common, forecast as fc, honest_odds, predictions, steam_base as sb, top_moves  # noqa: E402
import datetime as dt  # noqa: E402

TODAY = "2026-12-21"


def game(db, appid, release, reviews=0, dev="A", pub=None, demos=(), price=999, **kw):
    r = dict(appid=appid, name=f"G{appid}", release_ts=sb.ts(release), first_release_ts=None, is_free=0, early_access=0, price_cents=price, tags="[1]", categories="[]", n_languages=2, n_audio=0,
             n_trailers=1, n_screenshots=5, developers=json.dumps([dev]), publishers=json.dumps([pub or dev]), description="", demos=json.dumps(list(demos)), reviews_now=reviews, positive_now=0, adult=0, seen_on=TODAY)
    sb.put(db, "games", dict(r, **kw))


class Reviews(unittest.TestCase):
    def test_steam_timeout_is_never_zero(self):
        """success 16 is Steam's own timeout: ask again, then say it was not read."""
        with mock.patch.object(sb, "get_json", side_effect=TimeoutError("16")):
            self.assertIsNone(sb.count_reviews(1, 1, 2))
        with mock.patch.object(sb, "get_json", return_value={"success": 1, "query_summary": {"total_reviews": 0, "total_positive": 0}}):
            self.assertEqual(sb.count_reviews(1, 1, 2), (0, 0))
        with mock.patch.object(sb, "get_json", return_value={"success": 1, "query_summary": {}}):
            self.assertIsNone(sb.count_reviews(1, 1, 2))

    def test_news_refused_is_a_hole(self):
        with mock.patch.object(sb, "get_json", side_effect=OSError("403")):
            self.assertIsNone(sb.read_news(1))
        with mock.patch.object(sb, "get_json", return_value={"appnews": {"newsitems": []}}):
            self.assertEqual(sb.read_news(1), [])


class Endpoint(unittest.TestCase):
    def test_get_json_moves_to_the_live_address_and_retries(self):
        asked, answers = [], [b'{"success":16}', b'{"success":1,"query_summary":{"total_reviews":0}}']
        def reply(url, *a, **k):
            asked.append(url)
            return answers.pop(0)
        with mock.patch.object(common, "http_get", side_effect=reply), mock.patch.object(common.time, "sleep"):
            d = common.get_json("https://store.steampowered.com/appreviews/10?json=1")
        self.assertEqual(d["success"], 1); self.assertEqual(len(asked), 2)
        self.assertIn("/ajaxappreviews/10", asked[0])


class Base(unittest.TestCase):
    def setUp(self):
        self.db = sb.open_db(os.path.join(tempfile.mkdtemp(), "b.db"))

    def test_outcome_waits_for_its_horizon(self):
        game(self.db, 1, "2026-12-01", 500); game(self.db, 2, "2026-10-01", 500); game(self.db, 3, "2026-10-01", 4)
        jobs = {(j[2], j[1]): j for j in sb.todo(self.db, sb.ts(TODAY))}
        self.assertNotIn((1, "d30"), jobs)
        self.assertIn((2, "d30"), jobs)
        self.assertNotIn((2, "d90"), jobs)
        self.assertEqual(jobs[(3, "d30")][0], -1)           # under 10 reviews: known without a request

    def test_signals_never_look_past_the_release(self):
        """A studio's earlier game counts only if its 90 days had ended; later news and demos do not count at all."""
        game(self.db, 1, "2026-01-10", 900); game(self.db, 2, "2026-07-01", 900); game(self.db, 3, "2026-08-01", 50, demos=[30, 31])
        for a, n in ((1, 700), (2, 800), (3, 40)):
            self.db.execute("insert into windows values(?,?,?,?,?)", (a, "d90", n, 1, TODAY))
        for a, d in ((30, "2026-06-01"), (31, "2026-09-01")):
            sb.put(self.db, "demos", dict(appid=a, parent=3, release_ts=sb.ts(d), reviews_now=99, seen_on=TODAY))
        self.db.execute("insert into windows values(30,'demo_pre',12,11,?)", (TODAY,))
        self.db.execute("insert into news values(3,?,?)", (json.dumps([[sb.ts("2026-07-20"), ["fest"]], [sb.ts("2026-08-20"), ["demo"]]]), TODAY))
        o = {r["appid"]: r for r in sb.rows(self.db)}[3]
        self.assertEqual((o["dev_games"], o["dev_best"]), (2, 700))
        self.assertEqual((o["demo_days"], o["demo_reviews"]), (61, 12))
        self.assertEqual((o["news_n"], o["news_fest"], o["news_demo"]), (1, 1, 0))

    def test_budget_reads_news_and_outcomes_together(self):
        for a in range(1, 41):
            game(self.db, a, "2026-10-01", 100)
        with mock.patch.object(sb, "count_reviews", return_value=(50, 40)) as c, mock.patch.object(sb, "read_news", return_value=[]) as n:
            sb.measure(self.db, TODAY, budget=20, workers=1)
        self.assertEqual((c.call_count, n.call_count), (8, 12))


def market(n=2600, signal=True, seed=3):
    """Synthetic games over 14 months; with `signal`, demo reviews and price move the outcome."""
    rnd, out = random.Random(seed), []
    for k in range(n):
        d = dt.date(2025, 9, 1) + dt.timedelta(days=k * 420 // n)
        demo = rnd.random() < .3
        dr = int(rnd.expovariate(1 / 12)) if demo else 0
        price = rnd.choice([3, 7, 12, 18])
        z = rnd.gauss(0, 1.1) + ((1.0 * fc.lg(dr) + .12 * price) if signal else 1.8)
        out.append(dict(appid=1000 + k * 7, name="g", release=d.isoformat(), is_free=0, price=price, new_game=1, adult=0, d30=int(max(0, 2.718 ** z - 1)), d90=None, d365=int(3 * max(0, 2.718 ** z - 1)), news_read=True,
                        demo_reviews=dr, demo_positive=int(.85 * dr), demo_days=60 if demo else 0, news_n=rnd.randint(0, 5), news_60=1, news_days=90, news_fest=0, news_playtest=0, news_demo=int(demo), dev_best=0,
                        dev_games=0, pub_best=0, pub_games=0, self_published=1, page_languages=rnd.randint(1, 9), early_access=0, tags=[rnd.randint(1, 5)], categories=[]))
    return out


class Forecast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.object(fc.sb, "rows", return_value=market()), mock.patch.object(fc, "tag_names", return_value={1: "Horror", 2: "Puzzle"}):
            cls.m = fc.train(sb.open_db(os.path.join(tempfile.mkdtemp(), "x.db")), "2026-12-10", months=3)
        cls.g = dict(name="Prova", price=12, demo_days=0, news_n=0, news_60=0, news_days=0, next_fest=False, playtest=False, dev_games=0, publisher="", languages=2, early_access=False, tags=["Horror"], multiplayer=False)

    def test_finds_a_real_signal_and_rejects_noise(self):
        self.assertTrue(self.m["usable"], self.m["backtest"]["folds"])
        P = market(signal=False)
        self.assertFalse(fc.backtest(P, 3)["usable"])

    def test_fold_training_ends_before_the_month(self):
        seen, real = [], fc.fit
        with mock.patch.object(fc, "fit", side_effect=lambda tr, *a, **k: seen.append(max(o["release"] for o in tr)) or real(tr, *a, **k)):
            bt = fc.backtest(market(), 2, warmup=0)
        for i, f in enumerate(bt["folds"]):
            self.assertLess(seen[2 * i], (dt.date.fromisoformat(f["month"] + "-01") - dt.timedelta(days=30)).isoformat())

    def test_curve_and_intervals_are_ordered(self):
        o = fc.predict(self.m, self.g, TODAY)
        cv = fc.curve(self.m, fc.from_owner(self.g, self.m)[0])
        self.assertEqual([p for _, p in cv], sorted((p for _, p in cv), reverse=True))
        for k in ("reviews_30d", "copies_30d", "copies_1y"):
            self.assertLessEqual(o[k]["low"], o[k]["mid"]); self.assertLessEqual(o[k]["mid"], o[k]["high"])
        self.assertGreaterEqual(o["p_copies_1y"]["1000"], o["p_copies_30d"]["1000"])

    def test_missing_is_unknown_not_zero(self):
        x, missing, strange = fc.from_owner(dict(price=12, tags=["Horror", "Boh"]), self.m)
        self.assertIsNone(x["demo"]); self.assertIsNone(x["languages"])
        self.assertTrue(any(k.startswith("demo_days") for k in missing))
        self.assertEqual(strange, ["Boh"])
        self.assertEqual(fc.from_owner(dict(n_languages=4, demo_before=False), self.m)[0]["demo"], 0.0)

    def test_demo_reviews_are_a_gate_not_a_move(self):
        o = fc.predict(self.m, self.g, TODAY)
        lv = next(x for x in o["levers"] if x["key"] == "demo")
        self.assertEqual(lv["change"]["demo_reviews"], self.m["typical_winner"]["demo_reviews_all"])
        self.assertGreater(o["demo_gate"]["p_if_reached"], o["demo_gate"]["p_if_none"])
        self.assertIn("fermarti", fc.to_md(o))

    def test_no_individual_number_without_a_tested_model(self):
        o = fc.predict(dict(self.m, usable=False), self.g, TODAY)
        self.assertEqual(o["mode"], "base_rate"); self.assertNotIn("copies_30d", o)
        self.assertIn("Nessuna previsione individuale", fc.to_md(o))
        self.assertEqual(fc.predict(self.m, dict(self.g, price=0), TODAY)["mode"], "not_applicable")

    def test_costs_decide_the_verdict(self):
        cheap, dear = (fc.predict(self.m, dict(self.g, costs=c), TODAY) for c in (1, 10 ** 8))
        self.assertEqual(cheap["verdict"]["call"], "continua")
        self.assertEqual(dear["verdict"]["call"], "fermati e ripensa")

    def test_consumers_read_it(self):
        root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, "_raw"))
        o = fc.predict(self.m, self.g, TODAY)
        common.write_json(o, os.path.join(root, "_raw", "forecast.json"))
        c = [x for x in honest_odds.cards(root, dt.date.fromisoformat(TODAY)) if x["key"] == "copies_1k"]
        self.assertEqual(len(c), 1); self.assertIn("mai visti", c[0]["basis"])
        day = dt.date.fromisoformat(TODAY)
        self.assertEqual((predictions.sync(root, day, only="forecast"), predictions.sync(root, day)), (3, 0))      # locked once, never twice
        got = json.loads(Path(root, "predictions.json").read_text(encoding="utf-8"))["items"]
        self.assertEqual({x["metric"] for x in got if x["id"].startswith("forecast-")}, {"reviews_30d", "copies_30d", "copies_year1"})

    def test_shipped_model_answers(self):
        if not os.path.exists(fc.SHIPPED):
            self.skipTest("modello non ancora incluso")
        o = fc.predict(fc.load_model(fc.SHIPPED), dict(self.g, tags=["Horror"]), TODAY)
        self.assertEqual(o["mode"], "model"); self.assertFalse(o["tags_not_recognised"])
        self.assertTrue(0 < o["p_30_reviews"] < 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
