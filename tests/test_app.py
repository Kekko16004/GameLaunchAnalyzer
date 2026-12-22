"""app.py: the path read from new and old projects, writes going back to their own file, nothing lost, nothing reachable from outside."""
import http.client, json, os, re, sys, tempfile, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "research"))
os.environ["GLS_HOME"] = tempfile.mkdtemp()
os.environ.pop("GLS_BASE", None)
import app

DAY, BAD = "2026-12-22", "<img src=x onerror=alert(1)>"
CONCEPT = dict(name="Prova", pitch="Una lanterna.", pitch_en="Light the lamp", price=9.99, languages=16, multiplayer=True, tags=["Incremental", "Automation", "Co-op", "First-Person"], clips=["La prima luce"], slice=["Un tratto"], verbs=[dict(verb="tirare")],
               milestones=[dict(name="Prova del gesto", hours=40, proof="5 su 8")], steps=[dict(stage="prova", owner="dev", text="Costruire la leva", why="Subito")], short_description="Light.", open_questions=["Quale motore?"])
CAL = f"""# Calendario

## ✅ Passi in ordine
### FASE 1 — Adesso
1. [x] 👤 **Crea il modulo**: apri il file. · 📅 2026-10-20
2. [ ] 👤 **Paga Steam Direct** e aspetta {BAD}. · 📅 2026-10-22
3. [ ] 🤖 **Prepara la demo pubblica** · 📅 2027-01-10

## Piano B
- altro
"""
TODO = """# TODO
Aggiornato: 2026-11-01

## Marketing
- [ ] 👤 **Registra il trailer** — 2027-01-15 — 6 h — nessuna — 60 secondi
- [x] 🤖 **Capsula nuova** — 2026-11-01 — 2 h — nessuna — ok · fatto il 2026-11-01
- [-] 👤 **Vecchia idea** — 2026-11-01
"""


def project(**files):
    d = os.path.join(tempfile.mkdtemp(), "launch")
    os.makedirs(os.path.join(d, "_raw"))
    for n, v in files.items():
        n = n.replace("__", "/")
        n = n[:-3] + ".md" if n.endswith("_md") else n[:-4] + ".csv" if n.endswith("_csv") else n + ".json"
        with open(os.path.join(d, n.replace("raw/", "_raw/")), "w", encoding="utf-8") as f:
            f.write(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return d


read = lambda d, n: open(os.path.join(d, n), encoding="utf-8").read()
P = lambda d: app.Project(d, DAY)
V = lambda d: app.view(P(d))
state = lambda v: {s["id"]: s["state"] for s in v["stages"]}
stage = lambda v, i: next(s for s in v["stages"] if s["id"] == i)
OLD = dict(calendar_md=CAL, TODO_md=TODO, status=dict(game="Vecchio", updated="2026-11-01", product=dict(kind="beta"), verdict=dict(color="giallo", summary="Regge.", risks=["poco tempo"]), gates=dict(A=dict(state="pass"), B=dict(state="boh"))))


class New(unittest.TestCase):
    def test_empty_folder_starts_from_the_idea(self):
        d = os.path.join(tempfile.mkdtemp(), "launch")
        v = V(d)
        self.assertTrue(v["empty"]); self.assertEqual(state(v)["idea"], "now"); self.assertFalse(v["forecast"]["ok"])
        self.assertFalse(os.path.exists(d), "looking never creates files")

    def test_a_game_with_only_its_gdd(self):
        for head, name in (("# Torre di Vetro", "Torre di Vetro"), ("# GDD: Torre", "Torre"), ("# Torre - Game Design Document", "Torre"), ("# Torre (GDD)", "Torre"), ("testo", None)):
            root = tempfile.mkdtemp()
            with open(os.path.join(root, "GDD.md"), "w", encoding="utf-8") as f:
                f.write(head + "\n\nTesto.\n")
            v = V(os.path.join(root, "launch"))
            self.assertEqual((v["game"], v["empty"], v["only_gdd"]), (name or os.path.basename(root), False, True))
            self.assertEqual(os.listdir(root), ["GDD.md"])

    def test_concept_gives_path_and_forecast(self):
        v = V(project(raw__concept=CONCEPT))
        self.assertEqual([state(v)[k] for k in ("idea", "concept", "prova", "pezzo")], ["done", "done", "now", "next"])
        self.assertEqual([s["text"] for s in stage(v, "prova")["steps"]], ["Costruire la leva"])
        self.assertIn("40 ore", stage(v, "prova")["line"])
        f = v["forecast"]
        self.assertTrue(f["ok"] and 0 < f["careful"] <= f["p"] < 1 and f["basis"] == "piano")
        demo = [p["p"] for p in f["points"] if p.get("demo")]
        self.assertEqual(demo, sorted(demo), "more demo reviews never lower the forecast")
        self.assertIn("senza co-op", [p["label"] for p in f["points"]])
        self.assertEqual(v["store"][0]["value"], "Prova")

    def test_steps_and_stages_are_saved(self):
        d = project(raw__concept=CONCEPT)
        s = stage(V(d), "prova")["steps"][0]
        app.set_step(P(d), s["id"], True)
        self.assertTrue(stage(V(d), "prova")["steps"][0]["done"])
        app.set_step(P(d), s["id"], False)
        self.assertFalse(stage(V(d), "prova")["steps"][0]["done"])
        i = app.add_step(P(d), "prova", "  Chiama   Anna ")
        self.assertIn("Chiama Anna", [x["text"] for x in stage(V(d), "prova")["steps"]])
        app.set_step(P(d), i, True)
        app.set_stage(P(d), "prova", True)
        self.assertEqual(state(V(d))["pezzo"], "now")
        app.set_stage(P(d), "concept", False)
        self.assertEqual((state(V(d))["concept"], state(V(d))["prova"]), ("now", "next"))
        for bad in (("niente", "abc"), ("prova", ""), ("prova", "x" * 300)):
            self.assertRaises(ValueError, app.add_step, P(d), *bad)
        self.assertRaises(ValueError, app.set_step, P(d), "own:nope", True)

    def test_saved_data_redo_the_forecast_and_keep_history(self):
        d = project(raw__concept=CONCEPT)
        a = V(d)["forecast"]["careful"]
        app.save_plan(P(d), dict(demo_reviews=12))
        v = V(d)["forecast"]
        self.assertGreater(v["careful"], a)
        self.assertEqual([h["p"] for h in v["history"]], [a, v["careful"]])
        self.assertFalse(os.path.exists(os.path.join(d, "prelaunch.json")), "a plan is not the data of today")
        for bad in (dict(price=-1), dict(price="abc"), dict(tags=["Tag inventato"]), dict(boh=1), dict(languages=500), []):
            self.assertRaises(ValueError, app.save_plan, P(d), bad)

    def test_real_data_go_back_to_prelaunch(self):
        d = project(prelaunch=dict(name="Vero", price=9.99, tags=["Roguelike", "Deckbuilding"], languages=4, note="mia"))
        app.save_plan(P(d), dict(price=14.99))
        g = json.loads(read(d, "prelaunch.json"))
        self.assertEqual((g["price"], g["note"], g["tags"]), (14.99, "mia", ["Roguelike", "Deckbuilding"]))
        self.assertEqual(json.loads(read(d, "_raw/forecast.json"))["mode"], "model")
        self.assertTrue(V(d)["accuracy"]["own"]["rows"], "the forecast is registered before the release")
        self.assertTrue(V(d)["forecast"]["missing"])

    def test_quick_test_of_another_idea_is_kept(self):
        d = project(raw__concept=CONCEPT, raw__idea_test=dict(idea="Altra", steps=[dict(t, asked=9, yes_count=9) for t in app.il.TESTS]))
        self.assertEqual(V(d)["tests"]["other"], "Altra")
        self.assertRaises(ValueError, app.record_test, P(d), "gesto", 9, 3)
        self.assertEqual(json.loads(read(d, "_raw/idea_test.json"))["idea"], "Altra", "a refused entry changes nothing")
        app.record_test(P(d), "gesto", 5, 8)
        r = {x["key"]: x for x in V(d)["tests"]["rows"]}
        self.assertEqual((r["gesto"]["yes"], r["gesto"]["asked"], r["gesto"]["state"]), (5, 8, "passata"))
        self.assertEqual(len([n for n in os.listdir(os.path.join(d, "_raw")) if n.startswith("idea_test-")]), 1)

    def test_numbers_after_the_release(self):
        d = project(raw__concept=CONCEPT, metrics_csv="date,metric,value,note\n2026-11-20,itch_views,40,x\n")
        app.record_metric(P(d), "copies_30d", 850)
        self.assertEqual(next(a for a in V(d)["actual"] if a["key"] == "copies_30d")["value"], 850)
        self.assertIn("itch_views,40", read(d, "metrics.csv"))
        self.assertRaises(ValueError, app.record_metric, P(d), "itch_views", 3)
        self.assertRaises(ValueError, app.record_metric, P(d), "copies_30d", True)


class Old(unittest.TestCase):
    def test_old_project_is_read_as_it_is(self):
        d = project(**OLD)
        before = {n: read(d, n) for n in ("calendar.md", "TODO.md", "status.json")}
        v = V(d)
        self.assertEqual((v["game"], state(v)["pezzo"], state(v)["prova"], state(v)["pagina"]), ("Vecchio", "done", "gap", "now"))
        page = {s["text"]: s for s in stage(v, "pagina")["steps"]}
        self.assertTrue(page["Paga Steam Direct"]["late"])
        self.assertEqual(page["Registra il trailer"]["source"], "TODO.md")
        self.assertIn("Prepara la demo pubblica", [s["text"] for s in stage(v, "demo")["steps"]])
        self.assertNotIn("Vecchia idea", json.dumps(v, ensure_ascii=False))
        self.assertEqual([g["state"] for g in v["quality"]["gates"]], ["pass", "unknown"])
        self.assertEqual(before, {n: read(d, n) for n in before}, "reading writes nothing")

    def test_ticks_go_back_to_their_line(self):
        d = project(**OLD)
        app.set_step(P(d), "cal:2", True)
        self.assertIn("2. [x] 👤 **Paga Steam Direct**", read(d, "calendar.md")); self.assertIn("## Piano B\n- altro", read(d, "calendar.md"))
        s = next(x for x in stage(V(d), "pagina")["steps"] if x["text"] == "Registra il trailer")
        app.set_step(P(d), s["id"], True)
        self.assertIn("- [x] 👤 **Registra il trailer** — 2027-01-15 — 6 h — nessuna — 60 secondi · fatto il 2026-12-22", read(d, "TODO.md"))
        app.set_step(P(d), s["id"], False)
        self.assertIn("- [ ] 👤 **Registra il trailer** — 2027-01-15 — 6 h — nessuna — 60 secondi\n", read(d, "TODO.md"))

    def test_broken_files_are_notes_and_never_overwritten(self):
        d = project(**{**OLD, "prelaunch": "{rotto", "watchlist_csv": "a,b\n1,2\n", "comps_csv": "\n", "predictions": "[1", "store_kit": dict(steam="no"), "raw__idea_market": dict(rows=[])})
        v = V(d)
        self.assertTrue(any("prelaunch.json" in n for n in v["notes"]) and any("predictions.json" in n for n in v["notes"]))
        self.assertRaises(ValueError, app.save_plan, P(d), dict(price=9.99, tags=["Horror"]))
        self.assertEqual(read(d, "prelaunch.json"), "{rotto")

    def test_market_news(self):
        head = "date,appid,name,role,reviews_total,reviews_positive,pct_positive,price_cents,discount_pct,players,coming_soon,release_date\n"
        d = project(**OLD, raw__wl_plan=dict(launch="2027-03-01"), watchlist_csv=head + "2026-11-20,1,Rivale,competitor,0,0,,1499,0,,1,2027-05-05\n2026-12-20,1,Rivale,competitor,0,0,,1499,0,,1,2027-03-05\n2026-11-20,2,Cresce,comp,100,90,90,999,0,,0,2026-01-01\n2026-12-20,2,Cresce,comp,400,380,95,999,0,,0,2026-01-01\n",
                    raw__app_vicini=dict(on="2026-12-20", rows=[dict(appid=3, name="Nuovo", similarity=.4, new=True, date="2027-01-01", reviews=0, about="x")]))
        self.assertEqual(sorted(a["kind"] for a in V(d)["market"]["alerts"]), ["cambio", "cresce", "data", "nuovo"])


class Web(unittest.TestCase):
    def setUp(self):
        self.d = project(**OLD, raw__concept=CONCEPT, REPORT_md=f"# Rapporto\n\nTesto {BAD}\n")
        with open(os.path.join(self.d, ".env"), "w") as f:
            f.write("KEY=segreto")
        self.srv, self.s = app.serve(self.d, today=DAY)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close()

    def ask(self, path, body=None, key=True, host=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        if key:
            h["X-Key"] = self.s.key if key is True else key
        c.request("GET" if body is None and raw is None else "POST", path, raw if raw is not None else json.dumps(body) if body is not None else None, h)
        r = c.getresponse()
        t = r.read().decode()
        c.close()
        return r.status, t, r.headers

    def test_only_this_computer_and_only_the_page(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")
        self.assertEqual(self.ask("/", host="evil.example")[0], 403)
        self.assertEqual(self.ask("/api/view", key=False)[0], 403)
        self.assertEqual(self.ask("/api/step", dict(id="cal:2", done=True), key="x")[0], 403)
        self.assertEqual(self.ask("/api/step", dict(id="cal:2", done=True), host="evil.example")[0], 403)
        self.assertIn("2. [ ]", read(self.d, "calendar.md"))
        s, t, h = self.ask("/")
        self.assertTrue(s == 200 and self.s.key in t and "default-src 'none'" in h["Content-Security-Policy"])
        self.assertNotRegex(t + self.ask("/app.css")[1] + self.ask("/app.js")[1], r"https?://(?!www\.w3\.org|www\.reddit\.com/\"|\")")      # links a person may click; the policy above lets the page load nothing from there

    def test_only_listed_documents(self):
        v = json.loads(self.ask("/api/view")[1])
        self.assertNotIn(".env", json.dumps(v)); self.assertNotIn("segreto", json.dumps(v))
        d = next(x for x in v["docs"] if x["title"] == "Rapporto")
        t = json.loads(self.ask("/api/doc?id=" + d["id"])[1])
        self.assertNotIn("<img", t["html"]); self.assertIn("&lt;img", t["html"])
        for bad in ("/api/doc?id=../../.env", "/api/doc?id=.env", "/api/doc", "/.env", "/../app.py", "/api/boh"):
            self.assertEqual(self.ask(bad)[0], 404, bad)

    def test_changes_and_refusals(self):
        s, t, _ = self.ask("/api/step", dict(id="cal:2", done=True))
        self.assertEqual(s, 200); self.assertIn("2. [x]", read(self.d, "calendar.md"))
        w = json.loads(self.ask("/api/whatif", dict(change=dict(demo_reviews=12)))[1])
        self.assertGreater(w["careful"], json.loads(t)["forecast"]["careful"])
        for path, body in (("/api/whatif", dict(change=dict(price="x"))), ("/api/open", dict(folder="/etc")), ("/api/test", dict(key="gesto", yes=5, asked=2)), ("/api/metric", dict(key="copies_30d", value="7"))):
            self.assertEqual(self.ask(path, body)[0], 400, path)
        self.assertEqual(self.ask("/api/step", raw="[]")[0], 400); self.assertEqual(self.ask("/api/step", raw="{")[0], 400); self.assertEqual(self.ask("/api/niente", {})[0], 404)


class Send(unittest.TestCase):
    def test_what_a_reader_gets(self):
        d = project(**OLD, raw__concept=dict(CONCEPT, name="</script><b>"), REPORT_md="# R\nsegretissimo", **{"06-creators_md": "# Creator\nanna@example.com", "00-intenzioni_md": "budget 100"})
        P1 = lambda a: app.export(P(d), a)
        for a in ("private", "partner", "publisher"):
            page = P1(a)
            self.assertNotIn(os.path.dirname(d), page, a); self.assertNotRegex(page, r'(src|href)="/'); self.assertEqual(len(re.findall("</script>", page)), 2)
        self.assertIn("anna@example.com", P1("private")); self.assertNotIn("anna@example.com", P1("partner")); self.assertIn("segretissimo", P1("partner"))
        pub = P1("publisher")
        for word in ("segretissimo", "anna@", "budget 100", "Paga Steam Direct", "poco tempo", "Quale motore?"):
            self.assertNotIn(word, pub)


if __name__ == "__main__":
    unittest.main(verbosity=1, warnings="ignore")
