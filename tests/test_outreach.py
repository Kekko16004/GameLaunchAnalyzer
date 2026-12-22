"""outreach.py: what to make and where to send it. Honest dates, one calendar a small team can keep, nothing sent by itself, nothing lost."""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "research"))
os.environ["GLS_HOME"] = tempfile.mkdtemp()
os.environ.pop("GLS_BASE", None)
import app, outreach as o, promo_events as pe

DAY = "2026-12-22"
DATES = dict(dates=dict(page="2027-03-01", demo="2027-06-01"), release="2027-11-01", facts=dict(studio="Studio X", team=2, country="IT"))
CLIPS = dict(clips=[dict(id="C01", title="La lanterna", hooks=["One lamp.", "I made this."], caption="A lamp.", reddit_title="I made a lamp game", status="todo"), dict(id="C02", title="Il gatto", hooks=["He only moves if he sees it."], caption="Cat.", status="todo")])
CONCEPT = dict(name="Prova", pitch="Una lanterna.", pitch_en="Light the lamp.", price=9.99, multiplayer=True, tags=["Incremental", "Automation", "Co-op", "Simulation", "Medieval"], clips=["La prima luce"])


def folder(own=DATES, clips=CLIPS, **raw):
    d = os.path.join(tempfile.mkdtemp(), "launch"); os.makedirs(os.path.join(d, "_raw"))
    for n, v in {"percorso.json": own, "clips.json": clips, "_raw/concept.json": CONCEPT, **{f"_raw/{k}.json": v for k, v in raw.items()}}.items():
        if v is not None:
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                json.dump(v, f)
    return d


P = lambda d, day=DAY: app.Project(d, day)
def read(*n):
    with open(os.path.join(*n), encoding="utf-8") as f:
        return f.read()


S = lambda d, day=DAY: app.to_send(P(d, day))
row = lambda v, k: next((r for r in v["rows"] if r["key"].split(":")[0] == k), None)


class Data(unittest.TestCase):
    def test_every_file_is_well_formed_and_about_no_game_of_ours(self):
        events, out = pe.load_fallback(), json.loads(read(o.OUTLETS))
        self.assertEqual(pe.validate(events) + pe.validate(out), [])
        keys = [e["key"] for e in events["events"] + out["events"]]
        self.assertEqual(len(keys), len(set(keys)))
        text = json.dumps([{k: v for k, v in e.items() if k in ("odds_why", "why_us", "next_step", "wants")} for e in events["events"] + out["events"]], ensure_ascii=False).lower()
        for word in ("torre", "cameriere", "caotic", "noi ", "nostr", "bocciato"):
            self.assertNotIn(word, text)
        for e in out["events"]:
            self.assertTrue(e["url"].startswith("https://") and e["source"].startswith("https://") and e["odds_why"], e["key"])

    def test_contents_have_a_moment_and_sources(self):
        c = json.loads(read(o.CONTENTS))
        self.assertEqual(len({i["id"] for i in c["items"]}), len(c["items"]))
        self.assertGreaterEqual(len(c["evidence"]), 6)
        self.assertTrue(all(x["source"].startswith("https://") and x["kind"] in ("fatto", "sondaggio") for x in c["evidence"]))


class Contents(unittest.TestCase):
    def test_due_dates_follow_the_dates_of_the_game(self):
        v = app.to_make(P(folder()))
        page = [i for i in v["items"] if i["due"] and i["due"] <= "2027-03-01"]
        self.assertGreaterEqual(len(page), 7)
        self.assertTrue(all(i["due"] for i in v["items"]))
        none = app.to_make(P(folder(dict())))
        self.assertTrue(all(not i["due"] for i in none["items"]))

    def test_the_pace_stays_human(self):
        self.assertEqual([o.rhythm(h)["clips"] for h in (3, 40)], [2, 3])
        self.assertTrue(o.rhythm(.5)["every_two_weeks"])

    def test_calendar_starts_with_the_page_and_uses_the_texts_of_the_game(self):
        d = folder(); p = P(d)
        o.make_calendar(p, dt.date(2027, 11, 1), CONCEPT["tags"])
        posts = json.loads(read(d, "_raw", "social_plan.json"))["posts"]
        self.assertGreaterEqual(min(x["date"] for x in posts), "2027-03-01")
        self.assertTrue({x["hook_a"] for x in posts if x["platform"] == "tiktok"} <= {"One lamp.", "I made this.", "He only moves if he sees it."})
        tiktok = [x["date"] for x in posts if x["platform"] == "tiktok"]
        self.assertLessEqual(len(tiktok), 16)
        self.assertLessEqual(sum(x["platform"] == "reddit" for x in posts), 4)

    def test_no_page_date_no_calendar(self):
        with self.assertRaisesRegex(ValueError, "pagina Steam"):
            o.make_calendar(P(folder(dict())), None, CONCEPT["tags"])

    def test_a_plan_written_by_hand_is_kept(self):
        d = folder(social_plan=dict(start="2026-12-01", posts=[dict(date="2026-12-01", platform="tiktok", moment="x", hook_a="mio")]))
        o.make_calendar(P(d), dt.date(2027, 11, 1), CONCEPT["tags"])
        self.assertIn("mio", read(d, "_raw", f"social_plan-{DAY}.json"))

    def test_numbers_of_a_post_are_saved_once(self):
        d = folder(); o.make_calendar(P(d), dt.date(2027, 11, 1), CONCEPT["tags"])
        late = "2027-03-10"; pid = o.post_list(P(d, late))[0]["id"]
        o.log_post(P(d, late), pid, None)
        for n in (100, 250):
            o.log_post(P(d, late), pid, dict(tiktok=dict(views=n, wishlists=3)))
        x = o.post_list(P(d, late))[0]
        self.assertTrue(x["done"]); self.assertEqual(next(q["views"] for q in x["platforms"] if q["id"] == "tiktok"), 250)


class Places(unittest.TestCase):
    def test_what_is_missing_decides_what_can_be_done_now(self):
        v = S(folder())
        abg = row(v, "alpha_beta_gamer")
        self.assertFalse(abg["now"]); self.assertEqual(abg["frm"], "2027-06-01"); self.assertIn("build da provare", abg["missing"])
        self.assertTrue(row(S(folder(), "2027-06-02"), "alpha_beta_gamer")["now"])
        self.assertTrue(all(not r["missing"] for r in v["rows"] if r["now"]))
        self.assertFalse(any(r["now"] and r["estimated"] and not r["frm"] for r in v["rows"]), "a call nobody published is not open")

    def test_the_cancelled_next_fest_is_never_offered(self):
        v = S(folder(dict(DATES, dates=dict(page="2027-01-01", demo="2027-01-15"))))
        fests = [r["key"] for r in v["rows"] if r["group"] == "steam" and "next" in r["key"].lower()]
        self.assertFalse([k for k in fests if "feb" in k]); self.assertTrue([k for k in fests if "june" in k])

    def test_one_row_per_event_and_reasons_in_plain_words(self):
        v = S(folder())
        fgs = [r for r in v["rows"] if r["key"].startswith("future_games_show")]
        self.assertEqual(len(fgs), 1); self.assertEqual(len(fgs[0]["then"]), 2)
        for x in v["left"]:
            self.assertNotRegex(x["why"], r"--|'none'|nostri"); self.assertTrue(x["why"].endswith("."))

    def test_reserved_events_enter_only_if_the_person_says_so(self):
        d = folder()
        self.assertIsNone(row(S(d), "debut_festival")); o.set_eligible(P(d), "debut_festival", True)
        self.assertIsNotNone(row(S(d), "debut_festival"))
        with self.assertRaises(ValueError):
            o.set_eligible(P(d), "big_winter", True)

    def test_a_cozy_game_sees_its_shows_and_dead_ones_are_explained(self):
        d = folder(concept=dict(CONCEPT, tags=["Cozy", "Cute", "Casual", "Relaxing"])); v = S(d)
        self.assertIsNotNone(row(v, "wholesome_direct")); self.assertIsNotNone(row(v, "wholesome_newsletter"))
        for k in ("cozy_quest", "wishlisted", "lurkit"):
            self.assertIsNone(row(v, k))
        self.assertTrue(any("Lurkit" in x["name"] and "$" in x["why"] for x in v["left"]))

    def test_italy_needs_the_country(self):
        self.assertIsNotNone(row(S(folder()), "multiplayer_it"))
        self.assertIsNone(row(S(folder(dict(DATES, facts={}))), "multiplayer_it"))

    def test_what_was_sent_stays_when_the_call_is_over(self):
        d = folder(); p = P(d); known = {r["key"]: r for r in app.to_send(p)["rows"]}
        k = next(x for x in known if x.startswith("ign_fan_fest"))
        o.set_place(p, k, "mandato", "scritto a Marco", known)
        r = next(r for r in S(d, "2027-05-01")["rows"] if r["key"] == k)
        self.assertEqual((r["state"], r["on"], r["said"]), ("mandato", DAY, "scritto a Marco")); self.assertIn("IGN", r["name"])
        with self.assertRaises(ValueError):
            o.set_place(p, "inventato", "mandato", "", known)

    def test_messages_use_only_known_facts(self):
        d = folder(); p = P(d); v = app.to_send(p); tags = CONCEPT["tags"]; rel = dt.date(2027, 11, 1)
        for r in v["rows"]:
            m = o.message(p, r, rel, tags, 9.99, True)
            text = m["subject"] + m["body"]
            self.assertTrue(m["subject"] and m["body"], r["key"]); self.assertNotIn("None", text)
            for b in m["blanks"]:
                self.assertIn(b, text)
        en = o.message(p, row(v, "ign_fan_fest"), rel, tags); self.assertNotIn("febbraio", en["subject"] + en["body"])
        self.assertIn("Buongiorno", o.message(p, row(v, "multiplayer_it"), rel, tags)["body"])

    def test_own_places_and_bad_input(self):
        d = folder(); o.add_place(P(d), "Fiera vicina", "https://example.org/x", "2027-02-01")
        self.assertTrue(any(r["name"] == "Fiera vicina" for r in S(d)["rows"]))
        for bad in (("x", "", None), ("Fiera", "javascript:alert(1)", None), ("Fiera", "", "domani")):
            with self.assertRaises(ValueError):
                o.add_place(P(d), *bad)
        for bad in (dict(email="no"), dict(country="Italia"), dict(steam="http"), dict(boh="1")):
            with self.assertRaises(ValueError):
                o.set_facts(P(d), bad)

    def test_broken_files_never_stop_the_page(self):
        junk = (None, "x", 7, ["x", 3, None], dict(a=1), dict(clips="x"))
        keys = ("dates", "made", "facts", "sent", "clips", "places", "eligible", "hours", "release", "stages")
        for bad in junk:
            v = app.view(P(folder({k: bad for k in keys}, dict(clips=bad, reddit=bad), social_plan=dict(posts=bad), concept=dict(clips=bad, tags=bad), store_kit=dict(steam=bad))))
            self.assertIn("contents", v)
            app.view(P(folder(dict(DATES, sent=dict(a=bad), places=[bad]), dict(clips=[dict(id=bad, hooks=bad, shots=bad, record=bad)]))))


if __name__ == "__main__":
    unittest.main(verbosity=0)
