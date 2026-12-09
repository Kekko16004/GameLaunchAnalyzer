# Changelog

## 2026-12-09: price a feature in copies, the playtest > demo > Next Fest sequence, reported sales cases (Lummox article)

Source: Lummox, "From Claude Code to Steam: How I'd Build a Small Indie Game", X article of 2026-12-06 (https://x.com/Lummox_eth/status/2129540587586007484), read on 2026-12-09 through api.fxtwitter.com. The article's prompts and code are image blocks the API does not return, so only the surrounding text was used.

### Added
- **`calc_econ.py --feature NAME=HOURS[:CASH]`** (repeatable, with `--feature-hourly` and `--net-per-copy`): extra copies a feature must sell to pay for itself, `ceil((hours x rate + cash) / net per copy)`, also at net -30% / +30%. The net comes from the price chain or from a stated planning input; a missing rate or net gives n/d, never zero. New section "Quanto costa una feature, in copie" in the Markdown and `features` in `econ.json`. Worked example from the article: 100 h of co-op at 20/h and 4.20 net per copy = 477 copies. It is the price of a choice, not a sales target (rule 15).
- **`references/11-prezzo-feature-e-percorso.md`**: the feature calculator and how to read it (three questions to the owner, net per copy as an assumption until real receipts, count all the assistant's work, units are not receipts); the sequence persona > clean machine > Steam Playtest > public demo > Next Fest with the test ticket (build ID in every report) and what each step proves; the 8-second clip test; the prompt workflow of the article as a table; four sales cases with what each teaches and its limit.
- **`data/case_studies.json`**: 5 records `lummox-*` (Only Way is Down launch and Next Fest, The Biggleboss Incident, Crypt Robbery, Little Ghosties), all `self_reported`, labelled "[DA VERIFICARE] riferiti da terzi" with source URL, source date 2026-12-06 and check date 2026-12-09. They have no wishlists before/after, so they never enter the Next Fest medians of `bench`.
- Pointers in `SKILL.md` (reference table, Mirata rows, `calc_econ.py` row), `02-audit-platform-pricing.md` (3d-bis, break-even), `05-outreach-community-legal.md` (Phase 9, step before Gate B), `08-trailer.md` (section G), both READMEs.
- Tests: feature copies in `tests/test_roster_waves_econ_wl.py`; the lummox records and the sort fix in `tests/test_publisher_social_cases.py`.

### Changed
- `case_studies.py stage_table`: records with no wishlist number now sort last instead of first (an unknown was counted as zero).

## 2026-11-07 (2): Revisione GDD — cuore del gioco, metà sviluppo, scope, flop simili, ancore vere, previsioni

### Added
- **The heart of the game.** The review opens with one free question, "cosa ti fa venire voglia di fare questo gioco?". The owner's answer is stored in `dial.heart`, and `check` requires it. Every level-3 proposal (concept change) must say in `keeps_heart` how it keeps that heart; `check` reports an error if it is missing.
- **Mid-development review** (`--stage sviluppo`).
  - It judges what the game really does today, from `basis`. `init` auto-detects the basis: design-review maps, `GAME_TASKS.md`, gates, the latest wave map.
  - Proposals carry `kind`: `taglio` / `rinforzo` / `cambio`.
- **Second review after the slice** (`--stage slice` + `gdd_review.py compare --before --after`).
  - The new review lists `promises` (si vede / in parte / non si vede, each with evidence).
  - `compare` writes the page "promesse contro realtà": the scorecard before and after, accepted proposals kept or not, promised strengths seen or not.
- **Scorecard before/after.**
  - Proposals may carry `score_delta {area: ±n}` [STIMA].
  - The page gains the column "Dopo le accettate" (capped 1-5).
  - `STATUS.html` (Gioco tab) gains the chart "Pagella dell'idea": paired bars, original vs with the accepted proposals. This adds `charts.paired` and `report_charts.idea_review`.
- **Blind pitch panel with real anchors** (`gdd_review.py panel-score`).
  - Inputs: 2+ successes and 1 weak game from the comps, with their band from real reviews.
  - Same arithmetic as `fg_waves.py`: anchor drift, judgement direction, raw and anchor-normalized score for each version. Exit 3 on drift.
  - `check` warns when there are no anchors, or not enough.
- **Flop look-alikes** (`gdd_review.py flop-risk`).
  - Inputs: the game's `risk_factors` (factor codes of `social_patterns.json`) and its `genres`.
  - Output: the 63 flop cases of `data/case_studies.json` ranked by the share of their blamed factors this game shows, with the post link.
  - `check` warns if the top look-alike is close and `rischio_flop` is still above 3.
- **`scripts/research/scope_calc.py`** with `data/scope_rates.json` ([OPINIONE] hours per unit, overridable with `--rates`).
  - Compares the hours the GDD's content needs with people × hours × weeks.
  - Adds the real playtime of the comparables, from the review caches already downloaded, and price per hour.
  - Warns at a needed/available ratio of 1.5 and 3, and suggests the `scope` score.
- **`scripts/research/genre_patterns.py`.**
  - `build` merges every review corpus (`launch/_raw/corpus*.json`) into `~/.game-launch-strategist/genre_patterns.json`, with runs, n and dates. The same run is never counted twice.
  - `suggest --genre X` prints proposal candidates with their evidence already written.
- **Predictions** (`gdd_review.py predictions`). Each scorecard vote becomes a [STIMA] prediction in `launch/predictions.json` (id `gdd-<date>-<area>`, idempotent, right if within one point). It is closed after release with `metrics_track.py add --metric idea_<area>_real`.
- Tests: `tests/test_gdd_review.py` extended, plus new `tests/test_scope_genre.py`.

### Changed
- `references/10-revisione-gdd.md`: heart question first; new data rows for scope, genre memory and flop look-alikes; real anchors in the panel; predictions; new §10 (mid-development) and §11 (after the slice). `SKILL.md` and `README.md` updated.
- The `dev-link.md` contract is unchanged (still gdl-v4).

## 2026-11-07: Revisione GDD — valutare l'idea, non solo ritoccarla

### Added
- New mode **Revisione GDD** (`references/10-revisione-gdd.md`): for a GDD or a written idea with little game yet, typically right after game-developer locks the GDD. One question turn first: **how much the owner is willing to change the GDD** (1 ritocchi · 2 struttura · 3 tutto in discussione), what is untouchable (the engine always), whether the GDD describes the slice or the full game, the goal. Then the data with the existing scripts (comparables, genre benchmark, calibration, review corpus against the GDD's features, Reddit flop cases, store benchmark, case studies, the 2B positioning tests), a **scorecard of the idea on 10 fixed areas**, a verdict (forte / promettente / fragile / da ripensare) with the move that matters most, and proposals `P-GDD-n` up to the chosen level: touch-ups, structural changes and, at level 3, alternative concepts. Each proposal carries the GDD text ready to paste, evidence, impact, hours, risk and what is lost. Optional quick simulated panel (12 testers) comparing the original pitch with the strongest alternatives.
- `scripts/research/gdd_review.py`: `init` (skeleton with the GDD's sections, never overwrites), `check` (dial and untouchables enforced, complete scorecard with labels and sources, ambition matching the level: >= 3 proposals, >= 2 structural at level 2+, >= 2 alternative concepts at level 3), `render` (`launch/gdd-review.md`), `decide` (accepted / refused with date; never above the dial), `pending` (accepted proposals not yet cited in `DECISIONI.md`, read only, used by game-developer). `tests/test_gdd_review.py`.

### Changed
- Contract with game-developer **gdl-v4** (`references/dev-link.md`, identical to its `launch-link.md`): §10 is now the idea and GDD review (offered once after the lock; the developer applies the accepted proposals to `GDD.md` with a recap and a new lock, one `DECISIONI.md` row each with `fonte: launch/gdd-review.md P-GDD-n`); §3 lists `gdd-review.*` and the trailer `recording-brief.*`; the developer may run `gdd_review.py pending` (read only).

## 2026-11-03 (5): copy the login from the owner's normal browser (X blocks the dedicated one)

### Added
- `reach.py login <channel|tutti> --dal-mio-browser [--profilo ID]`: maps to Agent Reach's `login <ch> --import-existing` (cookies of that site only, read from the owner's Chrome/Edge through the OpenCLI Browser Bridge extension), then checks the channel. `tutti` = every channel with a browser login (twitter, instagram, reddit, facebook, xiaohongshu, linkedin, boss, xueqiu) plus tiktok.com (own import in the private Python, same code path); one Italian line each: copiato / nessun login trovato / errore. bilibili is explained (it reuses the login by itself). Never prints cookie values.
- The source profile is always chosen by the owner: it refuses to run (exit 5) without `browser use ID` or `--profilo ID`, even with a single connected profile; it prints the profile before copying and fails if that profile is not connected now.
- `reach.py browser profiles|use ID` (Italian output, `<== SCELTO` mark; the bridge only knows an id, shown in the extension popup) and `reach.py collega-browser` (steps: extension from the Web Store or unpacked from `~/.game-launch-strategist/reach/home/browser/extension`, only in the chosen profile; the folder is only replaced by an explicit extension upgrade, then press "Ricarica" in chrome://extensions). The bridge daemon only runs while the dedicated browser is open: the commands start it invisibly when it is off.
- `doctor`: rows have an `alt` field and the table adds `--dal-mio-browser` for every login channel that is not ready; `NEED_LOGIN` / `NOT_READY` hints and `setup` mention it.
- `tests/test_reach_browser.py`.

## 2026-11-03 (4): Agent Reach becomes an internal component of the skill

### Changed
- Agent Reach is no longer a global program (`uv tool install`, `agent-reach` on PATH). The installer builds a **private copy** with `scripts/research/reach_runtime.py`: release 1.6.1 pinned and checked by sha256, own Python environment (uv venv, or `python -m venv` without uv) in `~/.game-launch-strategist/reach/venv`, own state folder `.../reach/home` (browser profile and logins, sessions, config, OpenCLI, CloakBrowser), linked inside the skill as `tools/agent-reach` (gitignored, never committed). `install.mjs update` refreshes and repairs it; `install.mjs doctor` checks version, patches and link.
- `reach.py` runs only that copy (lookup: env `GLS_REACH_HOME` → `~/.game-launch-strategist/config.json` `reach.path` → `<skill>/tools/agent-reach` → default), never an `agent-reach` found on PATH. Every owner command is now a `reach.py` command: `install`, `login`, `logout`, `add`, `configure` (hidden input), `browser status|stop`, `doctor --live`, `setup`.
- Local patches applied by the installer to the installed copy, idempotent (`GLS-PATCH:<id>`): `home` (state folder from `AGENT_REACH_HOME`), `locale` (browser language from `REACH_BROWSER_LOCALE` or the system language, never a fixed zh-CN), `subs` (YouTube subtitles English first, then Italian), `embedded` (no global skill or links in other AIs, no self-update / self-uninstall).
- `fix-lang` no longer edits files: the language fix is in the installed copy; it checks the patch and sets the browser profile languages (kept for compatibility).
- Messages Agent Reach prints in Chinese are replaced by Italian ones (by error code) before they reach the owner.
- Migration: an existing `~/.agent-reach` is COPIED once into the private folder (profile, logins, state, OpenCLI, Chromium; caches and locks skipped; absolute paths rewritten; global skill links dropped; pip tools reinstalled privately). The old folder is never moved by the skill.

### Added
- `THIRD_PARTY_NOTICES.md` (Agent Reach: repository, version, sha256, licence, modifications).
- `tests/test_reach_runtime.py`: lookup order, never a global agent-reach, private environment, patches on LF/CRLF sources, sha256-checked install, migration by copy.

## 2026-11-03 (3): social login through the skill, Agent Reach browser in your language

### Added
- `reach.py login <channel>` (twitter, instagram, reddit, tiktok, ...): runs `fix-lang`, then Agent Reach's own `login`, then checks that channel (`--check` = only the check, `--lang`, `--no-wait`). tiktok = the X window, then open tiktok.com/login in the same window. The owner still types user and password himself.
- `reach.py fix-lang [--lang it-IT] [--stop]`: Agent Reach opens its dedicated browser with `locale="zh-CN"` written in `browser_watcher.py`. The value now comes from the env `REACH_BROWSER_LOCALE` (default: the system language, else en-US); backup `browser_watcher.py.orig`; idempotent. It also sets the browser profile languages (`Preferences`, backup `Preferences.gls-backup`) but only when the browser is not running; `--stop` closes it with `agent-reach browser stop`.
- The installer runs `fix-lang` after every install/update (`agent-reach update` puts the Chinese value back).

### Changed
- `reach.py setup`, the `next` column of `doctor`, error hints, SKILL.md, README, bootstrap and the installer footer now show `! python <installed path>/reach.py login <channel>` instead of `! agent-reach login ...`.

## 2026-11-03 (2): status colours, Reels and X in the plan, "why games flop" with reasons

### Changed
- One palette for the whole page: **to do = neutral grey, in progress = orange, done = green, red only for overdue and problems** (`status_page.py`, `marketing_glance.py`, `criticita.py`, `calendar_view.py`). The "Da fare" icon, the open-count badge on the tabs, the criticality owner statuses (aperto / da verificare / da decidere) and the channel pills are grey; owner chips (me / Claude / together) moved off orange and green to violet / blue / teal so they never read as a status.
- `social_content.py moments --from-registry launch/clips.json`: one moment per clip with its own hooks, caption and platforms. `plan` uses only a clip's own hooks when it has two or more, drops hashtags on X, and puts a clip only where it is made for. Reels and X are in the plan and in the Canali card (no longer "non usare").
- `social_content.py flopcheck`: an answer can be `true` / `false` or `{"status": "ok|fail|na", "why": one line, "proof": file, "action": what to do}`. `na` = not applicable yet (e.g. no trailer): left out of the risk, shown as "Non applicabile ancora". New `--launch launch/` reads store text, languages and release timing from the launch folder; the default `--page` (comparables) is no longer taken for the game's own page.
- STATUS.html "Perche' i giochi floppano": reason, proof and action per item; the saved result is recomputed when the answers file is newer; the social plan (all platforms, A/B hooks) is shown week by week.
- `top_moves.py`: failed flop items enter heaviest first, with the custom action; `na` never.

## 2026-11-03: STATUS.html, a clearer Marketing e social tab

### Changed
- The tab is now **Marketing e social**. At the top, at a glance (`scripts/research/marketing_glance.py`):
  - what to do now: the 3 moves with deadline and owner (👤/🤖), taken from `top_moves.json` and the matching step;
  - channels: ready / to connect / not used, with the case reference "wishlist per 1,000 views";
  - our numbers against the real cases (above / below / to measure), with a "Come si legge" line under the meters;
  - the "why games flop" check as a traffic light, one action per item; some items are filled from the plan (store text, languages, timing, wishlists).
- Everything else is folded (details): store pages, recipe, weekly kit, clips, social, creators, plus new folds: social plan week by week, hooks, subreddit rules, evidence and sources, linked real cases.
- Whole page: one token set (2 accents, 3 status colours with one meaning: green done/ok, orange in progress, red to do/problem), one type scale, flat cards, theme button that remembers the choice, print opens every fold, phone header and section index fixed.
- Plain words in the tab: no file names or commands on screen.
- Test: `tests/test_marketing_glance.py`.

## 2026-11-03: social platforms through Agent Reach, Reddit that works

### Added
- `scripts/research/reach.py`: adapter for [Agent Reach](https://github.com/Panniantong/agent-reach) 1.6 (MIT, read-only CLI).
  - `doctor`: channel by channel, ready or not, with the command that unlocks it; `--live` re-checks on the network.
  - `setup`: the `!` commands the owner runs himself (logins happen in his own browser window).
  - `search`, `read`, `comments`, `profile`, `posts`, `transcript`, `rss` and `run` on X, TikTok, Instagram, Facebook, Reddit, YouTube (subtitles and transcription), Bilibili, XiaoHongShu, GitHub, V2EX, LinkedIn, BOSS, Xueqiu, Xiaoyuzhou, the web and RSS.
  - TikTok is experimental: OpenCLI's read-only commands run in Agent Reach's browser; otherwise tiktok.com is searched through the public web.
  - Results are cached in `launch/_raw/reach/`.
  - Each channel has its own interval between calls and exponential backoff. After `RATE_LIMITED` or `PLATFORM_BLOCKED` the channel pauses.
  - Block and login pages are never taken as content.
  - A channel that is not ready gives `[DA VERIFICARE]` and a dated manual step.
- `scripts/research/reddit_backends.py`: Reddit through a chain of backends. The first one that answers wins, and the result names it.
  - The order: Agent Reach with the owner's login, OAuth, public JSON, the Arctic Shift archive, RSS, ThreadSnoop (with `THREADSNOOP_API_KEY`), the public page text.
  - `thread` (post with comments), `rules` (the archive's sidebar when there are no rules), `listing` (top/new), `search` and `doctor`.
  - Scores are labelled `real`, `archive` or `none`; a hidden score is unknown, never 1.
- Tests: `tests/test_reach.py` and `tests/test_reddit_backends.py`, both offline, with fixtures `reach_fake.json` and `reach_feed.xml`.

### Changed
- `social_verify.py`: real followers and post numbers for TikTok, Instagram and X when the channel is ready, marked `[FATTO]` with source and date. X URLs are recognised.
- `market_tracker.py`: X, TikTok and Instagram (search, the official accounts from the store page, their posts with numbers) now go into the dated marketing timeline. Reddit falls back along the chain.
- `social_content.py`: `track fetch` and `learn --fetch` read views, likes, comments and shares from the posts. Wishlists are never fetched.
- `reddit_trends.py`: a "reach" mode with real upvotes. When RSS is blocked it falls back to the chain (Arctic Shift).
- `reddit_rules.py`: when the anonymous JSON is blocked it uses the chain and writes `backend` and `completeness` in the row.
- `yt_research.py`: `reach` backend (yt-dlp, exact dates, no quota) and `transcript` (subtitles; `--whisper` with the owner's key).
- `case_studies.py fetch`: reads a post-mortem with its comments into a draft, which is never merged on its own.
- `entity_match.py`: `filter_reach` for social results.
- `SKILL.md`, rule 24: TikTok, Instagram and X can be read when `reach.py doctor` says they are ready, always as `[FATTO]` with URL and date. SteamDB is still never scraped.
- `references/00a-bootstrap.md`: the inventory now includes `reach.py doctor` and `reddit_backends.py doctor`.
- Installer:
  - Agent Reach is an optional dependency. It is installed with `uv` from the GitHub release, never from PyPI, followed by `agent-reach setup`.
  - `install.mjs update` refreshes it with `agent-reach update`.
  - `doctor` shows its version and which channels are ready.
  - `uv` is offered as an optional requirement.
  - `--skip agent-reach` leaves it out.
- `tests/run_all.py` runs with `GLS_REACH=off`, so the offline tests never call the Agent Reach installed on the machine.
