# game-launch-strategist

An agent skill (Claude Code, Antigravity IDE, Kilo, Agents Hub) that builds a launch strategy for an indie video game. It reads the game project in the current directory, recognises genre and development stage, gathers real market data from Steam, YouTube and Reddit with bundled scripts, and writes a set of working documents to `launch/`: positioning, dev audit, Go/No-Go gates, Steam/Next Fest calendar, pricing and scenarios, store copy, a simulated focus group kept separate from real critiques taken from actual reviews, a pre-mortem with measurable tripwires, creator outreach, legal and tax checklist, dated TODOs and an executive debrief.

The skill itself is written in **Italian** (instructions and generated reports); store copy and outreach texts are produced in the target audience's language, usually English. Research is done in English as well.

## What it does

| Mode | Use it for |
|---|---|
| **Completa** (default) | Every phase and file, full script pipeline, 54 simulated testers. |
| **Rapida** | Verdict, 5 high-impact levers and a 14-day TODO from a reduced panel (24 testers). |
| **Mirata** | One area only, e.g. "just the store copy", "just pricing", "just creators". |
| **Ondata** | `launch/fg/` already exists: runs the next focus-group wave with the **same testers** on the current state of the game, then delta and timeline. |
| **Aggiornamento** | `launch/` already exists: re-runs the affected phases (including a new wave, with your OK) and reports what changed. |
| **Idea** (`/idea-gioco`) | There is no game yet. Reads where small studios do better than average on Steam, adds what your team knows and your raw idea, proposes 5 different ideas with evidence and a clone check, compares them with the same launch plan, gives a 5-day test with thresholds fixed first, then develops the chosen one into a full concept ready for `game-developer`. |
| **Revisione GDD** | You have a GDD or a written idea and little game yet. It first asks what makes you want to make this game (the heart no proposal may lose), then **how much you are willing to change** (1 touch-ups · 2 structure · 3 everything open) and what is untouchable, then grades the idea on 10 areas against real games (comparables, genre benchmark, real reviews, calibration, flop cases) and proposes the strongest version within that limit, up to alternative concepts, each with the GDD text ready to paste. Output: `launch/gdd-review.md`. game-developer offers it right after the GDD lock and applies what you accept. |

### Beta or full game: always asked first

The very first question, in every mode, is whether you are showing a **beta / demo / vertical slice** or a **full game**, because it changes how everything is judged. If it is a beta and you already have the TODO or plan of the full game, the skill first analyses it **as a beta** (planned content that is not there yet is a gap, not a defect), then asks questions about the full game, then runs a quick full-game analysis (gaps per pillar, scope against capacity, length and price, review risk, what to improve now). The two verdicts stay separate and the full-game one is always provisional.

A free beta is judged on one more thing: **does it make you want to pay when the full game comes out?** The panel is asked whether they would pay the planned launch price (`would_buy`), and the report names the conversion point and the levers to raise it.

### Interview first

The interview covers the build, creative choices, release decisions and practical constraints, not how much you want to earn or sell. **The dashboard proposes scenarios** from comparable releases and observed signals: ranges with a time horizon, sources, assumptions and reasons outcomes may fall outside them. A goal you volunteer stays separate from the forecast. Actual costs or available hours are optional; missing inputs mean an unknown break-even or capacity, not zero. You still decide what changes and whether to spend.

### Data, planning and monitoring tools

Beyond the phases, the skill ships tools that turn guesses into reproducible numbers and keep the plan alive:

- **Real benchmarks.** `genre_bench.py` (how the most reviewed games of your tag do, by year, price and demo, built from public data at run time), `store_bench.py` (store page and trailer of the comparables: description, GIFs, trailer duration, cuts, hook frames, and how they relate to performance), `review_corpus.py` (thousands of real reviews of the comparables **and** of the genre, and what they say about the features of your game).
- **Criticalities in order, and a Q&A.** `STATUS.html` shows the criticalities found by the focus group **wave by wave** (pick wave 1, 2, 3…), **gate by gate** and as an **evolution** (new, persistent, falling, resolved, back), together with the ones that come from the real test or the reviews; it is rebuilt from the wave files at each run. A **Questions and answers** section keeps the owner's own questions (searchable, tagged with wave and gate), answers to the frequent ones computed from today's data, and questions worth asking now.
- **Plain words, everywhere.** Every technical term (wishlist, gate, ICE, break-even, percentile…) has a one-sentence explanation in simple Italian: as a tooltip in the HTML pages (hover, focus or tap) and in a glossary at the end of each page and of `REPORT.md`. Mentions of things that have their own section or file are links (creators → the creators section, the calendar → `calendar.md`). `md_enrich.py` does this for the Markdown documents.
- **Cold start in any chat.** A new chat knows nothing, so the skill first rebuilds the context: it inventories the tools of the session (engine-editor MCP, terminal, browser, image reading), scans the project (`project_scan.py`: Unreal, Unity, Godot, Nucleon and more, with version, plugins and configured MCP servers), reads the right documents (`CLAUDE.md`, GDD, `GAME_CONTEXT.md`, `GAME_TASKS.md`, README…), reuses what other skills such as `game-developer` already produced, and writes a Context Pack (`00-contesto.md`). If an Unreal editor MCP is connected it looks at the real build (read-only); if not, it says how to connect it and goes on. It asks only what no file says.
- **Charts everywhere they help.** `status_page.py` (`STATUS.html`, the single HTML deliverable) has a chart overview (pillars, tester verdicts per wave, criticisms, genre and price benchmarks, real-review themes, economics against break-even, crowding per launch week, steps by phase, creators), and `charts_export.py` writes each chart as an SVG for the Markdown reports (`REPORT.md`). There is no `REPORT.html` any more. Light and dark, phone-friendly, every chart with a table view.
- **Launch window.** `launch_window.py` scores each week by the competitors, big releases, festivals and sales around it, lists the quietest weeks and says where your date falls.
- **Step-by-step calendar.** `calendar.md` lists the steps in order, split into phases, each marked 👤 (you) or 🤖 (Claude) with a due date; `plan_steps.py` tells you what is next and ticks what is done.
- **Copy-ready store pages.** `store_kit.json` holds the Steam and itch.io pages (fields, long description with the exact places for photos and GIFs, ordered tags, screenshots, capsules, settings, checklist); `store_kit.py` checks and exports them.
- **"If... then" plans.** `metrics_track.py` follows the numbers you record (itch views and downloads, demo, Discord...) against scenarios with thresholds, diagnosis and actions, for example "one week on itch went badly". `wl_track.py` does the same for wishlists and the pre-mortem tripwires; `watchlist.py` follows comparables and competitors and warns when one releases in your launch window.
- **Economics.** `calc_econ.py`: gross to net, break-even and three scenarios from stated assumptions; `--feature NAME=HOURS[:CASH]` prices a feature in copies (100 hours of co-op at 20/hour and 4.20 net per copy = 477 extra copies). Sales cases reported by third parties (Lummox, 2026-12-06) are labelled as such in `case_studies.json`.
- **The app.** `app.py` opens a local page in the browser (127.0.0.1 only): the eight stages from idea to after release, the steps of today with checkboxes that write back to `calendar.md` / `TODO.md`, the forecast on a scale with what-if controls and its measured accuracy, nearby games, documents, **what to make** (assets with sizes and due dates, clips, a post calendar capped at three clips a week) and **where to send it** (about 90 events, 25 outlets and creators, publishers, each with deadline, cost, odds, what is missing and a ready message; sending is always up to the person). A **phone** page answers whether the game is worth bringing to Android or iPhone without paid advertising. Old projects open as they are. `app.py export` writes a read-only copy. See `references/13-app.md`.
- **Phone games.** `mobile.py` tells whether a Steam game is worth porting (real Steam games of the same size and what their Android version got) or what a new phone game can expect (a model tested on studios it never saw), compares three ways to earn, dates the store deadlines, and lists free places to be seen. Download counts are Google's; money is an estimate with every factor in the open. See `references/14-mobile.md`.
- **Status page.** `status_page.py` builds one HTML file (verdict, decision profile, steps, charts, gates, store pages with Copy buttons, contingencies, competitors) for partners or a publisher. The skill never publishes it by itself.

Run the offline tests with `python tests/run_all.py`.

### Focus group in waves

The simulated focus group follows a conversational format (casting with mandatory diversity, independent first impressions, a lively jury debate, a structured report) and runs **early**, right after the dev audit:

1. **Wave 1** judges the current state of the game; a **problem report** goes to you in chat as soon as it ends.
2. You fix what you decide to fix and say so: only then does the skill launch the **next wave**, with the same testers and the same 10-person jury, seeing only the current state (never the old critiques or the list of fixes).
3. `fg_waves.py` computes score, delta per tester and per issue, and a **timeline** across waves, so changes over time are visible and reproducible.

Simulated testers rank problems; they never replace real playtests.

Principles: honest verdicts, every number carries a source or a label (`[FATTO]`, `[STIMA]`, `[OPINIONE]`, `[DA VERIFICARE]`), simulated and real critiques are never mixed, no deceptive tactics, nothing outside `launch/` is modified.

## Install

Requirements: [Node.js 18+](https://nodejs.org) for the installer (`install.bat` offers to install it with winget), Python ≥ 3.9 (standard library only) for the research scripts, git recommended.

```bat
install.bat                         :: interactive: detected hosts preselected (arrows, space, enter)
install.bat --yes                   :: no questions: every detected host (alias -Quiet / -All)
install.bat --hosts claude,codex    :: only these hosts
install.bat --test                  :: also run the unit tests (tests/run_all.py)
install.bat --dry-run               :: show what would change, write nothing
install.bat --dev                   :: the installed skill is a link to this folder (live edits)
update.bat                          :: git pull + reinstall with the saved choices (add --test for the tests)
node installer\install.mjs doctor [--fix]   :: check the install, repair it
node installer\install.mjs uninstall        :: remove only what the installer created
```

macOS / Linux: `./install.sh`, `./update.sh` with the same options.

How it works (the same installer as [GameDeveloperSkill](https://github.com/Kekko16004/GameDeveloperSkill) and [DesignerSkill](https://github.com/Kekko16004/DesignerSkill)):

- **One copy.** `SKILL.md`, `references/` and `scripts/` go to `~/.agents/skills/game-launch-strategist`, the folder Codex, Gemini CLI, Cursor, OpenCode, Kilo, Windsurf, Copilot and Roo already read. Claude Code (`~/.claude/skills`), Antigravity (`~/.gemini/config/skills`) and Cline get a link to it (a junction on Windows, no admin needed).
- **No duplicates.** Older copies in host folders (`~/.codex/skills`, `~/.kilo/skills`, `~/.kilocode/skills`, …) and the legacy names are moved to `~/.agents/skillkit/backup/<date>/`, never deleted. The extra slash commands the old installer wrote (Kilo, Antigravity workflows, Codex prompts) are removed.
- **Slash command.** In Claude Code, Codex, Kilo and the others the skill itself is `/game-launch-strategist`. Only Gemini CLI, which has no skill commands, gets `commands/game-launch-strategist.md` as a TOML command.
- **Checks.** Finds the real Python 3.9+ and compiles every research script without running it. `--test` also runs the offline unit tests.
- **game-developer.** The installer offers [game-developer](https://github.com/Kekko16004/GameDeveloperSkill) as an optional module, preselected when it is already installed; game-developer's installer offers this skill the same way. After the vertical slice the two skills hand work to each other through `references/dev-link.md` (contract `gdl-v4`); right after the GDD lock, game-developer offers the **idea and GDD review** of this skill.
- **Receipt.** `~/.agents/skillkit/game-launch-strategist.json` keeps hosts and choices for `update`, `doctor` and `uninstall`. Hosts installed later are added on the next update.

From inside the installed skill an agent updates with `node scripts/update.mjs`.

## Use

Open your game project and run `/game-launch-strategist`, optionally with a mode: `/game-launch-strategist Rapida`, `/game-launch-strategist Mirata solo prezzo`. Outputs go to `<project>/launch/`; start from `launch/REPORT.md` and `launch/TODO.md`.

Three different questions need different evidence:

- **“Which newly released demos will hold players' interest?”** Use [Demo cieca](references/demo-blind.md), not the commercial model's accuracy. A curator can run `python scripts/research/demo_intake.py --days 7` to enumerate *listed Steam demos* by release date (region-specific; no popularity filter). `--prepare-roster SNAPSHOT --out roster.json` converts a complete census into an editable **curator-only** roster without skipping missing demos. Capture anonymised evidence before judging; neither the census nor game identities go to the judge. Open future outcomes only after locking predictions. A good demo and a commercially successful launch are separate outcomes.
- **“Is market research actually up to date?”** [Radar](references/radar.md): `python scripts/research/radar.py check` is offline. Scheduling is opt-in and independent of chat. Look at collection coverage and graded/mature outcomes, not just the last run date. For visual grading use [versioned anchors](references/visual-grades.md).
- **“It's released. Where should we invest next?”** [Post-lancio](references/post-launch.md) uses your private aggregate exports and distinguishes lack of evidence from measured zero. A simulated panel, however large, is not a substitute for paid sales or observed player behaviour.

## Layout

```
SKILL.md                      role, rules, modes, verdict criteria, phase index (kept short on purpose)
references/
  01-discovery.md             phases 0, 1, 2, 2B   brief, genre router, comparables, positioning
  02-audit-platform-pricing.md  phases 3, 4, 5     dev audit, gates, calendar, pricing
  03-store-clips.md           phases 6, 6B         hooks, capsule, store copy, trailer
  04-focus-group.md           phases 7, 7B         simulated panel, real critiques, pre-mortem
  05-outreach-community-legal.md  phases 8, 9, 10  creators, community, real-test kit, legal/tax
  06-synthesis-output.md      phase 11             report, TODO, status, debrief, QA checklist
  playbooks.md                21 genre playbooks + default thresholds
  00-intervista.md            phase 0A: multi-round intention interview, advice, decision log
  07-contingenze.md           phase 7C: "if... then" plans, metrics, variable matrix
  11-prezzo-feature-e-percorso.md  feature priced in copies, playtest > demo > Next Fest sequence, 8-second clip test, reported sales cases
scripts/research/             research, planning and monitoring tools (see its README)
tests/                        offline tests (python tests/run_all.py)
commands/                     slash command (Gemini CLI)
installer/                    skillkit installer (Node, zero dependencies), manifest in skillkit.json
install.bat · update.bat      Windows; install.sh · update.sh for macOS / Linux
```

`SKILL.md` is loaded whenever the skill triggers; each phase file is read only when that phase runs.

## Research tools

`scripts/research/` holds stdlib-only tools with rate limiting and exponential backoff: `steam_discover.py` (find comparables), `steam_comps.py` (store data, reviews, sales estimates), `steam_reviews.py` (real negative/positive reviews with themes), `roster.py` (stable simulated testers), `fg_waves.py` (waves, deltas, timeline), `yt_research.py`, `social_verify.py`, `reddit_rules.py`, `build_creators.py`, `reach.py` (every social platform through Agent Reach, read-only), `reddit_backends.py` (Reddit through a chain of backends). Details, options and known limits are in [`scripts/research/README.md`](scripts/research/README.md).

Optional environment variables (never stored in files): `YOUTUBE_API_KEY`, `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`, `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET`, `IG_OEMBED_TOKEN`, `THREADSNOOP_API_KEY`. Without them the tools degrade gracefully and the skill records what has to be checked by hand.

## Social platforms (Agent Reach)

[Agent Reach](https://github.com/Panniantong/agent-reach) (MIT) is an **internal component** of the skill, not a separate program: the installer builds a private copy (version pinned and checked by sha256, own Python environment, own state folder) in `~/.game-launch-strategist/reach`, linked inside the skill as `tools/agent-reach`, applies the local patches (browser in your language, private state folder, no global skill or self-update) and `node installer/install.mjs update` refreshes and repairs it. Nothing is installed globally and you never run `agent-reach` yourself. Credits and licence: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Through `scripts/research/reach.py` the skill reads X, TikTok (experimental), Instagram, Facebook, Reddit, YouTube (with subtitles), Bilibili, XiaoHongShu, GitHub, V2EX, LinkedIn and any web page or RSS feed. It is **read-only**: the skill never posts, comments, likes or sends messages, and never logs in for you.

- `python scripts/research/reach.py doctor` shows which channels are ready; `--live` re-checks them on the network.
- Platforms that need an account are unlocked by you, once, in Agent Reach's own browser window: `python scripts/research/reach.py login twitter`, `... login instagram`, `... login reddit` (the dedicated browser opens in your language; `reach.py setup` prints the exact commands, also `add`, `logout`, `configure`, `browser stop`; a secondary account is recommended). Logins and cookies stay in `~/.game-launch-strategist/reach/home/` and never pass through the chat. An older global install (`~/.agent-reach`) is copied in once, never moved.
- A channel that is not ready gives `[DA VERIFICARE]` and a dated manual search in `launch/ricerche-manuali.md`; numbers read from a ready channel are `[FATTO]` with URL and date.
- Reddit works even without a login: `reddit_backends.py` falls back to OAuth (with keys), the public JSON, the Arctic Shift archive, RSS, ThreadSnoop (with key) and the public page, and says which one answered.

## Scope and limits

- Simulated testers are opinions with heuristic rigour, not market data: they rank problems, they do not predict sales.
- Sales estimates (Boxleiter, SteamSpy, Gamalytic) are ranges from third parties and rules of thumb.
- Platform rules, fees, festival dates and tax rules change; the skill must verify them with a consultation date every time.
- Legal and tax sections are checklists, not advice. The fiscal part is parameterised by country (Italy is the worked example).
