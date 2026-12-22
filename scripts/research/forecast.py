#!/usr/bin/env python3
"""The forecast: how many reviews, copies and net receipts a paid Steam game is likely to make, from what is known BEFORE release.

  forecast.py train   [-o model.json]          fit on the historical base (steam_base.py) and test on later weeks never used to fit
  forecast.py predict --game launch/prelaunch.json [--set price=9.99 demo=1 ...] [-o launch/_raw/forecast.json]
  forecast.py appid 1234560                    the same for a game with a public "coming soon" page
  forecast.py report                           how often the model was right, against the trivial rules (Markdown)

How it is kept honest
  * Train and test are split in time. A test month is judged by a model that saw only games whose first 30 days had already ended.
  * Three trivial rivals are always scored on the same games: "always the average", "same price band", "demo or fest announced".
    When the model does not beat the best of them in every test month, `usable` is false and predict() gives the base rate only.
  * Signals are dated before the release (demo reviews, announcements, earlier games of the studio). The few read from today's store page
    (price, languages, tags) are listed in `read_later`.
  * The outcome is a count of reviews. Copies are derived from it with the ratio measured on games whose authors published both numbers
    (RATIO): an estimate on top of a fact, always shown as an interval.
  * What the levers do is an association seen in past games, not a promise.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os

import common
import steam_base as sb
from common import load_json, user_dir, write_json

VERSION = "forecast-v1"
CUTS = (10, 30, 100, 300, 1000, 3000)          # reviews in the first 30 days: the model gives P(at least this many)
MAIN = 30
SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "forecast_model.json")
N_TAGS = 8


# ---------------------------------------------------------------- signals
def lg(x) -> float:
    return math.log1p(max(0.0, float(x or 0)))


# key, plain-Italian label, whether the owner can act on it before release
SIGNALS = [
    ("demo", "C'è una demo pubblica", True), ("demo_reviews", "Recensioni della demo", True), ("demo_love", "Quanto piace la demo", True), ("demo_time", "Da quanto è fuori la demo", True),
    ("news", "Annunci ufficiali su Steam", True), ("news_recent", "Annunci negli ultimi 60 giorni", True), ("page_time", "Da quanto la pagina è attiva", True), ("fest", "Next Fest annunciato", True),
    ("playtest", "Playtest annunciato", True), ("dev_best", "Miglior gioco precedente dello studio", False), ("dev_first", "Primo gioco dello studio", False),
    ("pub_best", "Miglior gioco precedente del publisher", False), ("has_publisher", "Publisher diverso dallo studio", True), ("pub_volume", "Publisher con molti giochi", False),
    ("price", "Prezzo", True), ("languages", "Lingue", True), ("early_access", "Uscita in accesso anticipato", True), ("tags", "Genere e tag", False), ("multiplayer", "Multigiocatore o co-op", False),
]
KEYS = [s[0] for s in SIGNALS]
READ_LATER = ["price", "languages", "tags", "multiplayer"]


def signals(o: dict, tag_mean: dict | None = None) -> dict:
    """One steam_base row (or a prelaunch.json turned into one) -> the numbers the model reads."""
    dr, dp = o.get("demo_reviews") or 0, o.get("demo_positive") or 0
    tags = [str(t) for t in (o.get("tags") or [])[:N_TAGS]]
    known = [tag_mean[t] for t in tags if t in tag_mean] if tag_mean else []
    return dict(demo=float(bool(o.get("demo_days"))), demo_reviews=lg(dr), demo_love=(dp + 8) / (dr + 10) - 0.8 if dr else 0.0, demo_time=lg(o.get("demo_days")),
                news=lg(o.get("news_n")), news_recent=lg(o.get("news_60")), page_time=lg(o.get("news_days")), fest=float(bool(o.get("news_fest"))), playtest=float(bool(o.get("news_playtest"))),
                dev_best=lg(o.get("dev_best")), dev_first=float(not o.get("dev_games")), pub_best=0.0 if o.get("self_published") else lg(o.get("pub_best")),
                has_publisher=float(not o.get("self_published")), pub_volume=0.0 if o.get("self_published") else lg(o.get("pub_games")),
                price=lg(o.get("price")), languages=lg(o.get("page_languages")), early_access=float(bool(o.get("early_access"))), tags=sum(known) / len(known) if known else 0.0,
                multiplayer=float(bool({1, 9, 38, 36, 49, 24, 37, 39} & set(o.get("categories") or []))))


def population(rs: list[dict]) -> list[dict]:
    """What the model is about: new paid games, adult-only excluded, outcome and dated signals actually read."""
    return [o for o in rs if not o["is_free"] and (o["price"] or 0) > 0 and o["new_game"] and not o["adult"] and o["d30"] is not None and o["news_read"] and o["demo_reviews"] is not None]


def tag_table(train: list[dict], prior: float = 40.0) -> dict:
    """Tag -> how much better or worse than the average its games do (log scale), pulled towards zero when the games are few."""
    base = sum(lg(o["d30"]) for o in train) / len(train)
    acc: dict[str, list] = {}
    for o in train:
        for t in (o["tags"] or [])[:N_TAGS]:
            a = acc.setdefault(str(t), [0, 0.0])
            a[0] += 1
            a[1] += lg(o["d30"]) - base
    return {t: round(s / (n + prior), 4) for t, (n, s) in acc.items() if n >= 10}


# ---------------------------------------------------------------- the model: one logistic curve per threshold, stdlib only
def solve(A: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    M = [r[:] + [b[i]] for i, r in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        M[i], M[p] = M[p], M[i]
        for k in range(i + 1, n):
            f = M[k][i] / M[i][i]
            if f:
                for j in range(i, n + 1):
                    M[k][j] -= f * M[i][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))


def logit(X: list[list[float]], y: list[int], start: list[float] | None = None, l2: float = 3.0, steps: int = 12) -> list[float]:
    """Ridge logistic regression by Newton steps; the first column is the constant and is not shrunk."""
    d = len(X[0])
    w = list(start) if start else [0.0] * d
    for _ in range(steps):
        g, H = [0.0] * d, [[0.0] * d for _ in range(d)]
        for x, t in zip(X, y):
            p = sigmoid(sum(a * b for a, b in zip(w, x)))
            e, v = t - p, max(p * (1 - p), 1e-6)
            for i, xi in enumerate(x):
                if xi:
                    g[i] += e * xi
                    vx, Hi = v * xi, H[i]
                    for j in range(i + 1):
                        Hi[j] += vx * x[j]
        for i in range(d):
            for j in range(i):
                H[j][i] = H[i][j]
            if i:
                g[i] -= l2 * w[i]
                H[i][i] += l2
            H[i][i] += 1e-9
        step = solve(H, g)
        w = [a + max(-3.0, min(3.0, s)) for a, s in zip(w, step)]
        if max(map(abs, step)) < 1e-4:
            break
    return w


def auc(p: list[float], y: list[int]) -> float | None:
    pos = sum(y)
    if not pos or pos == len(y):
        return None
    order, ranks, i = sorted(range(len(p)), key=lambda k: p[k]), [0.0] * len(p), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and p[order[j + 1]] == p[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return (sum(r for r, t in zip(ranks, y) if t) - pos * (pos + 1) / 2) / (pos * (len(y) - pos))


def brier(p: list[float], y: list[int]) -> float:
    return sum((a - b) ** 2 for a, b in zip(p, y)) / len(y)


# ---------------------------------------------------------------- fit
def design(rs: list[dict], tags: dict, mean=None, sd=None):
    s = [signals(o, tags) for o in rs]
    if mean is None:
        n = len(s)
        mean = {k: sum(x[k] for x in s) / n for k in KEYS}
        sd = {k: math.sqrt(sum((x[k] - mean[k]) ** 2 for x in s) / n) or 1.0 for k in KEYS}
    return [[1.0] + [(x[k] - mean[k]) / sd[k] for k in KEYS] for x in s], mean, sd


def fit(train: list[dict], cuts=CUTS, drop=()) -> dict:
    """The tag table used for a game never contains that game (5 parts), otherwise the tags would look better than they are."""
    parts = [sb.mix(o["appid"]) % 5 for o in train]
    tmp: list = [None] * len(train)
    for k in range(5):
        tt = tag_table([o for o, p in zip(train, parts) if p != k])
        for i, p in enumerate(parts):
            if p == k:
                tmp[i] = {k: 0.0 if k in drop else v for k, v in signals(train[i], tt).items()}
    n = len(train)
    mean = {k: sum(x[k] for x in tmp) / n for k in KEYS}
    sd = {k: math.sqrt(sum((x[k] - mean[k]) ** 2 for x in tmp) / n) or 1.0 for k in KEYS}
    X = [[1.0] + [(x[k] - mean[k]) / sd[k] for k in KEYS] for x in tmp]
    w, start = {}, None
    for c in cuts:
        y = [int(o["d30"] >= c) for o in train]
        if sum(y) < 25:                      # too few games that high: the curve is extended from the one below
            break
        start = logit(X, y, start)
        w[str(c)] = [round(v, 5) for v in start]
    return dict(weights=w, mean={k: round(v, 5) for k, v in mean.items()}, sd={k: round(v, 5) for k, v in sd.items()}, tags=tag_table(train), n=n)


def curve(m: dict, x: dict) -> list[tuple[int, float]]:
    """[(reviews, probability of at least that many in 30 days)], never increasing."""
    z = [1.0] + [(x[k] - m["mean"][k]) / m["sd"][k] if x.get(k) is not None else 0.0 for k in KEYS]     # unknown = the average game
    shift, slope = m.get("correction") or (0.0, 1.0)
    out, top = [], 1.0
    for c, w in m["weights"].items():
        top = min(top, sigmoid(shift + slope * sum(a * b for a, b in zip(w, z))))
        out.append((int(c), top))
    return out


def reviews_at(cv: list[tuple[int, float]], q: float) -> float:
    """The number of reviews reached with probability q (interpolated on the log scale; above the last cut a Pareto tail)."""
    pts = [(0, 1.0)] + cv
    for (a, pa), (b, pb) in zip(pts, pts[1:]):
        if pb <= q <= pa:
            t = (pa - q) / (pa - pb) if pa > pb else 0
            return math.expm1(lg(a) + t * (lg(b) - lg(a)))
    c, p = pts[-1]
    return c * min(200.0, (p / max(q, 1e-6)) ** 1.0)


def prob_at(cv, n: float) -> float:
    lo, hi = 1e-5, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if reviews_at(cv, mid) >= n else (lo, mid)
    return lo


# ---------------------------------------------------------------- the test on time
def rule_strict(o) -> int:
    """The best rule of the November 2026 test: a demo or a Next Fest announced, and official posts."""
    return int(bool(o["news_demo"] or o["news_fest"]) and o["news_n"] >= 2)


PRICES = [(0, 5), (5, 10), (10, 15), (15, 20), (20, 10 ** 6)]


def band(p) -> int:
    return next(i for i, (a, b) in enumerate(PRICES) if a < (p or 0.01) <= b)


def cells(train, key) -> dict:
    acc: dict = {}
    for o in train:
        a = acc.setdefault(key(o), [0, 0])
        a[0] += 1
        a[1] += o["d30"] >= MAIN
    base = sum(o["d30"] >= MAIN for o in train) / len(train)
    return {k: (s + 20 * base) / (n + 20) for k, (n, s) in acc.items()} | {None: base}


def month_after(m: str) -> str:
    y, k = int(m[:4]), int(m[5:7])
    return f"{y + (k == 12)}-{k % 12 + 1:02d}"


def correct(seen: list[tuple]) -> list[float]:
    """What the model got wrong lately: [shift, slope] on the logit, learnt only from past forecasts whose result was already known."""
    if len(seen) < 400 or sum(y for _, y in seen) < 40:
        return [0.0, 1.0]
    z = [math.log(p / (1 - p)) for p, _ in ((min(max(p, 1e-4), 1 - 1e-4), y) for p, y in seen)]
    a, b = logit([[1.0, v] for v in z], [y for _, y in seen], start=[0.0, 1.0], l2=0.0)
    return [round(a, 4), round(min(1.3, max(0.6, b)), 4)]


def backtest(P: list[dict], months: int = 6, warmup: int = 3) -> dict:
    """The last `months` months are scored; the `warmup` before them only teach the correction. A correction for month m uses forecasts
    up to month m-2: those of m-1 had not finished their 30 days yet."""
    all_months = sorted({o["release"][:7] for o in P})[-(months + warmup):]
    folds, pool, raw = [], [], {}
    for m in all_months:
        lim = (dt.date.fromisoformat(m + "-01") - dt.timedelta(days=31)).isoformat()
        tr, te = [o for o in P if o["release"] < lim], [o for o in P if o["release"][:7] == m]
        if len(tr) < 1000 or len(te) < 60:
            continue
        score = m in all_months[-months:]
        mod = fit(tr, CUTS if score else (MAIN,))
        raw[m] = [(dict(curve(mod, signals(o, mod["tags"])))[MAIN], int(o["d30"] >= MAIN)) for o in te]
        if not score:
            continue
        ready = [k for k in raw if k < all_months[all_months.index(m) - 1]]
        mod["correction"] = correct([x for k in sorted(ready)[-4:] for x in raw[k]])
        cv = [curve(mod, signals(o, mod["tags"])) for o in te]
        p, y = [dict(c)[MAIN] for c in cv], [int(o["d30"] >= MAIN) for o in te]
        old = fit(tr, (MAIN,), drop=READ_LATER)
        dated = [dict(curve(old, {k: None if k in READ_LATER else v for k, v in signals(o).items()}))[MAIN] for o in te]
        rivals = dict(media=[sum(o["d30"] >= MAIN for o in tr) / len(tr)] * len(te))
        for name, key in (("prezzo", lambda o: band(o["price"])), ("regola_demo_fest", rule_strict)):
            c = cells(tr, key)
            rivals[name] = [c.get(key(o), c[None]) for o in te]
        inside = [reviews_at(c, 0.9) - 0.5 <= o["d30"] <= reviews_at(c, 0.1) + 0.5 for c, o in zip(cv, te)]
        serious = [i for i, o in enumerate(te) if o["demo_days"] or o["news_n"] >= 3]
        folds.append(dict(month=m, trained_on=len(tr), n=len(te), over=sum(y), brier=round(brier(p, y), 4), auc=round(auc(p, y) or 0, 3), dated=dict(brier=round(brier(dated, y), 4), auc=round(auc(dated, y) or 0, 3)), rivals={k: round(brier(v, y), 4) for k, v in rivals.items()},
                          interval_80=round(sum(inside) / len(inside), 3), auc_serious=round(auc([p[i] for i in serious], [y[i] for i in serious]) or 0, 3), n_serious=len(serious)))
        pool += [(a, b, {k: v[i] for k, v in rivals.items()}, te[i], dated[i]) for i, (a, b) in enumerate(zip(p, y))]
    now = correct([x for k in sorted(raw)[-4:] for x in raw[k]])
    if not folds:
        return dict(usable=False, reason="servono almeno 1.000 giochi per costruire il modello e 60 per provarlo", folds=[])
    p, y = [a[0] for a in pool], [a[1] for a in pool]
    riv = {k: brier([a[2][k] for a in pool], y) for k in pool[0][2]}
    best = min(riv, key=riv.get)
    acc = lambda f: sum(int(f(a)) == a[1] for a in pool) / len(pool)  # noqa: E731
    wins = sum(f["brier"] < min(f["rivals"].values()) for f in folds)
    order, table = sorted(pool, key=lambda a: a[0]), []
    edges = [0, .05, .1, .2, .3, .5, .7, 1.01]
    for a, b in zip(edges, edges[1:]):
        g = [x for x in order if a <= x[0] < b]
        if g:
            table.append(dict(said=round(sum(x[0] for x in g) / len(g), 3), happened=round(sum(x[1] for x in g) / len(g), 3), n=len(g)))
    yes = [a for a in pool if a[0] >= .5]
    d = [a[4] for a in pool]
    return dict(usable=wins == len(folds) and len(folds) >= 3 and brier(d, y) < riv[best], dated=dict(auc=round(auc(d, y), 3), brier=round(brier(d, y), 4), error_cut=round(1 - brier(d, y) / riv[best], 3)), months_won=wins, months=len(folds), n=len(pool), over=sum(y), auc=round(auc(p, y), 3), brier=round(brier(p, y), 4),
                rivals={k: round(v, 4) for k, v in riv.items()}, best_rival=best, error_cut=round(1 - brier(p, y) / riv[best], 3),
                accuracy=dict(model=round(acc(lambda a: a[0] >= .5), 4), always_no=round(1 - sum(y) / len(y), 4), old_rule=round(acc(lambda a: rule_strict(a[3])), 4)),
                yes=dict(n=len(yes), right=sum(a[1] for a in yes), found_of=sum(y)), interval_80=round(sum(f["interval_80"] * f["n"] for f in folds) / len(pool), 3), calibration=table, folds=folds, correction=now)


def complete_part(rs: list[dict]) -> list[dict]:
    """While the past is still being collected, games with few reviews are known at once and the others are not: using all of them would
    make success look rarer than it is. Keep only the part of the fixed shuffle where (nearly) everything has been read."""
    rs = sorted((o for o in rs if not o["is_free"] and (o["price"] or 0) > 0 and o["new_game"] and not o["adult"]), key=lambda o: sb.mix(o["appid"]))
    hole = [o["d30"] is None or not o["news_read"] or o["demo_reviews"] is None for o in rs]
    k = 0
    while k < len(rs) and sum(hole[k:k + 200]) <= 0.08 * len(hole[k:k + 200]):
        k += 200
    return rs[:k]


def train(db, today: str, months: int = 6) -> dict:
    mature = (dt.date.fromisoformat(today) - dt.timedelta(days=33)).isoformat()
    start = db.execute("select value from meta where key='study_from'").fetchone()
    start = start["value"] if start else (dt.date.fromisoformat(today) - dt.timedelta(days=sb.HISTORY)).isoformat()
    P = population(complete_part([o for o in sb.rows(db) if start <= o["release"] <= mature]))
    if len(P) < 1000:
        return dict(version=VERSION, usable=False, reason=f"solo {len(P)} giochi completi: ne servono almeno 1.000", n=len(P))
    P.sort(key=lambda o: o["release"])
    bt = backtest(P, months)
    m = dict(fit(P), correction=bt.get("correction") or [0.0, 1.0])
    names = tag_names()
    won = [o for o in P if o["d30"] >= MAIN]
    def med(k, only_demo=False):
        v = sorted(o[k] or 0 for o in won if o["demo_days"] or not only_demo)
        return v[len(v) // 2] if v else 0
    growth = {k: sorted(round(o["d365"] / o["d30"], 2) for o in P if o["d365"] is not None and lo <= o["d30"] < hi) for k, lo, hi in (("small", 10, 50), ("big", 50, 10 ** 9))}
    groups = {}
    for i, (a, b) in enumerate(PRICES):
        for d in (0, 1):
            g = [o for o in P if band(o["price"]) == i and bool(o["demo_days"]) == bool(d)]
            if g:
                groups[f"{i}:{d}"] = dict(n=len(g), over=sum(o["d30"] >= MAIN for o in g), median=sorted(o["d30"] for o in g)[len(g) // 2])
    return dict(version=VERSION, usable=bt["usable"], reason=bt.get("reason"), trained_on=today, data_from=P[0]["release"], data_to=P[-1]["release"], **m,
                typical_winner=dict(demo_days=med("demo_days", True), demo_reviews=med("demo_reviews", True), news_n=med("news_n"), news_60=med("news_60"),
                                    news_days=med("news_days"), demo_reviews_all=sorted(o["demo_reviews"] for o in P if o["demo_days"])[sum(bool(o["demo_days"]) for o in P) // 2] if any(o["demo_days"] for o in P) else 0, page_languages=med("page_languages"), demo_share=round(sum(bool(o["demo_days"]) for o in won) / len(won), 3)),
                growth={k: [v[round(q * (len(v) - 1))] for q in [i / 20 for i in range(21)]] if len(v) >= 40 else None for k, v in growth.items()}, growth_n={k: len(v) for k, v in growth.items()},
                groups=groups, base=round(len(won) / len(P), 4), tag_names={names[int(t)]: int(t) for t in m["tags"] if int(t) in names}, read_later=READ_LATER, backtest=bt)


def tag_names() -> dict[int, str]:
    got = common.safe_json("https://store.steampowered.com/tagdata/populartags/english", default=[])
    return {int(t["tagid"]): t["name"] for t in got or []}


# ---------------------------------------------------------------- from reviews to copies and money
# Copies / reviews on the same date, from games whose authors published their sales (ids in data/case_studies.json; reviews counted on
# Steam up to that date on 2026-12-21). Self-reported and few: hence the wide interval. Games with under 3 reviews are left out.
RATIO = dict(small=[5.4, 6.1, 9.4, 13.3, 18.7, 20.3, 25.1, 34.2, 37.9, 53.3], big=[11.0, 22.2, 38.6, 45.4, 47.8, 62.9])


def spread(cv, ratio=True, growth=None, grid: int = 60) -> list[float]:
    """Sorted equally likely outcomes: reviews, or copies when `ratio`, or copies after a year when `growth` is given."""
    out = []
    for i in range(grid):
        r = reviews_at(cv, 1 - (i + 0.5) / grid)
        size = "small" if r < 50 else "big"
        gs = ((growth or {}).get(size) or [1.0] * 21)[1:-1:2] if growth else [1.0]      # without the extreme 5% on each side: one lucky game is not a trend
        cs = RATIO[size] if ratio else [1.0]
        out += [(r * gg * c, 1 / len(gs) / len(cs)) for gg in gs for c in cs]
    out.sort()
    tot, acc, qs = sum(w for _, w in out), 0.0, []
    want = [(k + 0.5) / 200 for k in range(200)]
    for v, w in out:
        acc += w / tot
        while want and acc >= want[0]:
            qs.append(v)
            want.pop(0)
    return qs + [out[-1][0]] * len(want)


def three(v: list[float]) -> dict:
    return dict(low=nice(v[20]), mid=nice(v[100]), high=nice(v[180]))


def nice(x: float) -> int:
    """Two significant digits: more would pretend a precision the estimate does not have."""
    if x < 10:
        return round(x)
    k = 10 ** (len(str(int(x))) - 2)
    return int(round(x / k) * k)


def net_per_copy(price: float | None) -> float | None:
    if not price:
        return None
    from calc_econ import DEFAULTS, compute
    return compute(dict(DEFAULTS, price=price)).get("net_per_copy")


# ---------------------------------------------------------------- the owner's game
FIELDS = {   # prelaunch.json key -> what it is, for the "missing" list
    "price": "prezzo in dollari", "demo_days": "da quanti giorni è pubblica la demo (0 = nessuna demo)", "demo_reviews": "recensioni della demo", "demo_positive": "recensioni positive della demo",
    "news_n": "annunci pubblicati su Steam", "news_60": "annunci negli ultimi 60 giorni", "news_days": "da quanti giorni è attiva la pagina Steam", "next_fest": "partecipazione al Next Fest",
    "playtest": "playtest pubblico", "dev_games": "giochi già pubblicati su Steam", "dev_best": "recensioni a 90 giorni del miglior gioco precedente", "publisher": "publisher",
    "languages": "numero di lingue", "early_access": "accesso anticipato", "tags": "tag Steam (in inglese, i più importanti prima)", "multiplayer": "multigiocatore o co-op"}
NEEDS = dict(demo=["demo_days"], demo_reviews=["demo_days", "demo_reviews"], demo_love=["demo_days", "demo_reviews"], demo_time=["demo_days"], news=["news_n"], news_recent=["news_60"], page_time=["news_days"], fest=["next_fest"],
             playtest=["playtest"], dev_best=["dev_games"], dev_first=["dev_games"], pub_best=["publisher"], has_publisher=["publisher"], pub_volume=["publisher"], price=["price"], languages=["languages"],
             early_access=["early_access"], tags=["tags"], multiplayer=["multiplayer"])
OLD_KEYS = dict(n_languages="languages", next_fest_before="next_fest", playtest_before="playtest", news_before="news_n", coming_soon_days="news_days")


def from_owner(g: dict, m: dict) -> tuple[dict, list[str], list[str]]:
    """prelaunch.json -> model signals, missing fields, tags not recognised. A missing field stays unknown, it does not become zero."""
    g = {OLD_KEYS.get(k, k): v for k, v in g.items() if v is not None}
    if g.get("demo_before") is False and "demo_days" not in g:
        g["demo_days"] = 0
    if g.get("demo_days") == 0:
        g.setdefault("demo_reviews", 0)
    ids = {k.lower(): v for k, v in (m.get("tag_names") or {}).items()}
    tags = [t if isinstance(t, int) else ids.get(str(t).lower()) for t in g.get("tags") or g.get("genres") or []]
    strange = [str(t) for t, i in zip(g.get("tags") or g.get("genres") or [], tags) if i is None]
    if any(t is not None for t in tags):
        g["tags"] = [t for t in tags if t is not None]
    else:
        g.pop("tags", None)
    pub = g.get("publisher")
    row = dict(g, page_languages=g.get("languages"), news_fest=g.get("next_fest"), news_playtest=g.get("playtest"), self_published=not pub, pub_best=g.get("publisher_best"), pub_games=g.get("publisher_games"),
               categories=[9] if g.get("multiplayer") else [], demo_positive=g.get("demo_positive", 0.8 * (g.get("demo_reviews") or 0)))
    x = signals(row, m["tags"])
    known = {k: x[k] if all(n in g for n in NEEDS[k]) else None for k in KEYS}
    return known, [f"{k}: {v}" for k, v in FIELDS.items() if k not in g and k != "demo_positive"], strange


def levers(m: dict, g: dict, now: float) -> list[dict]:
    """One change at a time, towards what games over the threshold typically had. Only moves that are still possible."""
    t, out = m["typical_winner"], []
    has = lambda k: g.get(k) or 0  # noqa: E731
    tries = []
    if not has("demo_days"):
        tries.append(("demo", f"Demo pubblica almeno {min(t['demo_days'], 90)} giorni prima (contando {t['demo_reviews_all']} recensioni, quelle della demo media)",
                      dict(demo_days=min(t["demo_days"], 90), demo_reviews=t["demo_reviews_all"])))
    if not has("next_fest"):
        tries.append(("fest", "Partecipare a uno Steam Next Fest con la demo", dict(next_fest=True)))
    if has("news_n") < t["news_n"] or has("news_60") < t["news_60"]:
        tries.append(("news", f"Annunci regolari su Steam: ~{t['news_n']} in totale, ~{t['news_60']} negli ultimi 60 giorni", dict(news_n=max(has("news_n"), t["news_n"]), news_60=max(has("news_60"), t["news_60"]))))
    if has("news_days") < t["news_days"]:
        tries.append(("page", f"Pagina Steam attiva da ~{t['news_days']} giorni all'uscita", dict(news_days=t["news_days"])))
    if has("languages") < t["page_languages"]:
        tries.append(("languages", f"Tradurre in ~{t['page_languages']} lingue", dict(languages=t["page_languages"])))
    for key, label, change in tries:
        p = dict(curve(m, from_owner({**g, **change}, m)[0]))[MAIN]
        out.append(dict(key=key, label=label, change=change, p_after=round(p, 4), gain=round(p - now, 4)))
    return sorted((x for x in out if x["gain"] > 0.002), key=lambda x: -x["gain"])


def demo_gate(m: dict, g: dict) -> dict | None:
    """The quick test: demo reviews are a result, not a move. What the forecast becomes when the demo is loved, and when nobody cares."""
    n = m["typical_winner"]["demo_reviews"]
    if (g.get("demo_reviews") or 0) >= n or not n:
        return None
    d = dict(g, demo_days=max(g.get("demo_days") or 0, 60))
    f = lambda k: round(dict(curve(m, from_owner(dict(d, demo_reviews=k, demo_positive=round(.88 * k)), m)[0]))[MAIN], 4)  # noqa: E731
    return dict(reviews=n, p_if_reached=f(n), p_if_none=f(0))


def similar(m: dict, g: dict) -> dict | None:
    c = m["groups"].get(f"{band(g.get('price'))}:{int(bool(g.get('demo_days')))}") if g.get("price") else None
    if not c or c["n"] < 60:
        return dict(n=m["n"], share=m["base"], what="giochi a pagamento usciti nel periodo")
    a, b = PRICES[band(g["price"])]
    return dict(n=c["n"], share=round(c["over"] / c["n"], 4), what=f"giochi {'da ' + str(a) + ' a ' + str(b) + ' $' if b < 1000 else 'oltre ' + str(a) + ' $'}, {'con' if g.get('demo_days') else 'senza'} demo")


def verdict(p: float, best: float, sim: float, money: dict | None, costs) -> dict:
    """Continue, change or stop. The thresholds are a choice of this skill [OPINIONE]; with the costs, breaking even decides."""
    if costs and money and money.get("p_breakeven") is not None:
        b = money["p_breakeven"]
        if b >= .5:
            return dict(call="continua", why=f"rientrare dei costi è più probabile che no ({pct(b)})")
        if money.get("p_breakeven_after") is not None and money["p_breakeven_after"] >= .35:
            return dict(call="cambia", why=f"oggi rientri dei costi {pct(b)} delle volte; con le mosse qui sotto si arriva a {pct(money['p_breakeven_after'])}")
        return dict(call="fermati e ripensa", why=f"rientri dei costi {pct(b)} delle volte, e le mosse note non bastano: riduci i costi o cambia idea")
    if p >= .4 and p >= 1.5 * sim:
        return dict(call="continua", why=f"{pct(p)} contro {pct(sim)} dei giochi simili")
    if (p + best) / 2 >= .3:            # the moves are associations: only half of their gain is trusted
        return dict(call="cambia", why=f"oggi {pct(p)}, ma con tutte le mosse qui sotto si arriva al massimo a {pct(best)}")
    return dict(call="fermati e ripensa", why=f"{pct(p)} oggi e al massimo {pct(best)} con tutte le mosse note, che non sono garantite: serve un'idea o una presentazione più forte")


def pct(x: float) -> str:
    return "meno dell'1%" if x < .01 else "oltre il 99%" if x > .99 else f"{round(100 * x)}%"


def predict(m: dict, g: dict, today: str) -> dict:
    x, missing, strange = from_owner(g, m)
    out = dict(version=VERSION, name=g.get("name") or "il gioco", as_of=today, model=dict(trained_on=m.get("trained_on"), n=m.get("n"), data_to=m.get("data_to"), usable=m.get("usable")), missing=missing, tags_not_recognised=strange)
    if g.get("is_free") or g.get("price") == 0:
        return dict(out, mode="not_applicable", why="il modello conosce solo i giochi a pagamento")
    sim = similar(m, g)
    out["similar"] = sim
    if not m.get("usable"):
        return dict(out, mode="base_rate", why="il modello non batte le regole semplici in tutti i mesi di prova: si mostra solo quanto spesso ce la fanno i giochi simili")
    cv = curve(m, x)
    p = dict(cv)[MAIN]
    lv = levers(m, g, p)
    every: dict = {}
    for v in lv:
        every.update(v["change"])
    after = curve(m, from_owner({**g, **every}, m)[0]) if every else cv
    month, year = spread(cv), spread(cv, growth=m.get("growth")) if any((m.get("growth") or {}).values()) else None
    share = lambda v, n: round(sum(c >= n for c in v) / len(v), 3)  # noqa: E731
    out.update(mode="model", p_30_reviews=round(p, 4), reviews_30d=three(spread(cv, ratio=False)), copies_30d=three(month), copies_1y=three(year) if year else None,
               p_copies_30d={str(n): share(month, n) for n in (100, 1000, 10000)}, p_copies_1y={str(n): share(year, n) for n in (100, 1000, 10000)} if year else None, levers=lv, demo_gate=demo_gate(m, g), p_with_all_levers=round(dict(after)[MAIN], 4))
    net, money = net_per_copy(g.get("price")), None
    if net:
        money = dict(net_per_copy=net, currency="USD", month={k: nice(v * net) for k, v in out["copies_30d"].items()}, year={k: nice(v * net) for k, v in out["copies_1y"].items()} if year else None,
                     note="al netto di sconti, IVA, rimborsi e quota Steam secondo calc_econ.py; prima delle tue imposte")
        if g.get("costs") and year:
            need = g["costs"] / net
            y2 = spread(after, growth=m["growth"])
            money.update(costs=g["costs"], breakeven_copies=math.ceil(need), p_breakeven=share(year, need), p_breakeven_after=share(y2, need))
    out["money"] = money
    if g.get("wishlists"):
        w = g["wishlists"]
        out["from_wishlists"] = dict(wishlists=w, copies_30d=dict(low=nice(.10 * w), mid=nice(.20 * w), high=nice(.30 * w)), note="controllo a parte con le conversioni di calc_econ.py (10, 20 e 30%): se è lontano dal modello, "
                                     "credi di più alle tue wishlist vere")
    out["verdict"] = verdict(p, out["p_with_all_levers"], sim["share"], money, g.get("costs"))
    if g.get("wishlist_position"):
        out["wishlist_position"] = g["wishlist_position"]
    bt = m["backtest"]
    out["trust"] = dict(auc=bt["auc"], n=bt["n"], months=bt["months"], error_cut=bt["error_cut"], error_cut_dated=bt["dated"]["error_cut"], interval_80=bt["interval_80"])
    return out


def fmt(n) -> str:
    return f"{n:,}".replace(",", ".")


def rng(d: dict | None, unit: str = "") -> str:
    return "n/d" if not d else f"da {fmt(d['low'])} a {fmt(d['high'])}{unit}, al centro {fmt(d['mid'])}"


def to_md(o: dict) -> str:
    L = [f"# Previsione per {o['name']}", ""]
    sim = o.get("similar")
    if o["mode"] != "model":
        L += [f"**Nessuna previsione individuale:** {o['why']}."]
        return "\n".join(L + ([f"Giochi simili ({sim['what']}, n={fmt(sim['n'])}): {pct(sim['share'])} supera le 30 recensioni nel primo mese [FATTO]."] if sim else [])) + "\n"
    v, t = o["verdict"], o["trust"]
    L += [f"**{v['call'].capitalize()}**: {v['why']}. [OPINIONE sulle soglie, [STIMA] sui numeri]", "", "| | Primo mese | Primo anno |", "|---|---|---|",
          f"| Copie [STIMA] | {rng(o['copies_30d'])} | {rng(o['copies_1y'])} |"]
    if o["money"]:
        L.append(f"| Netto in dollari [STIMA] | {rng(o['money']['month'])} | {rng(o['money']['year'])} |")
    L += [f"| Almeno 1.000 copie | {pct(o['p_copies_30d']['1000'])} | {pct(o['p_copies_1y']['1000']) if o['p_copies_1y'] else 'n/d'} |", "",
          "L'intervallo lascia fuori 1 caso su 10 per parte: il risultato può cadere fuori.",
          f"Almeno 30 recensioni nel primo mese: **{pct(o['p_30_reviews'])}**, contro {pct(sim['share'])} dei {sim['what']} (n={fmt(sim['n'])}) [FATTO].", "", "## Cosa sposta il risultato", ""]
    if o["levers"]:
        L += ["| Mossa | Da | A |", "|---|---|---|"] + [f"| {x['label']} | {pct(o['p_30_reviews'])} | {pct(x['p_after'])} |" for x in o["levers"]]
        L += ["", "Sono differenze viste tra giochi già usciti, non un effetto garantito: chi fa una demo spesso ha anche un gioco più curato."]
    else:
        L.append("Nessuna mossa misurabile rimasta tra quelle che il modello conosce: ora contano il gioco e la presentazione.")
    if o.get("demo_gate"):
        d = o["demo_gate"]
        L += ["", f"**Prova rapida: la demo.** Metà dei giochi con demo che ce la fanno ha almeno {d['reviews']} recensioni della demo prima dell'uscita. Se dopo 60 giorni ci arrivi, la previsione sale a {pct(d['p_if_reached'])}; "
              f"se resta a zero è {pct(d['p_if_none'])}. È un risultato da misurare, non una mossa: usalo come soglia per andare avanti o fermarti."]
    if o.get("from_wishlists"):
        w = o["from_wishlists"]
        L += ["", f"Dalle tue {fmt(w['wishlists'])} wishlist: {rng(w['copies_30d'])} copie nel primo mese [STIMA]. {w['note'].capitalize()}."]
    if o.get("wishlist_position"):
        w = o["wishlist_position"]
        L += ["", f"Posizione tra i più desiderati di Steam il {w['day']}: {fmt(w['position'])}° [FATTO]. Il modello non la usa ancora: serve qualche mese di posizioni raccolte per misurarne il peso."]
    if o["missing"]:
        L += ["", "## Cosa manca per stringere la previsione", ""] + [f"- {x}" for x in o["missing"]] + ["", "Dove manca un dato il modello usa il gioco medio, non zero."]
    if o["tags_not_recognised"]:
        L += ["", "Tag non riconosciuti: " + ", ".join(o["tags_not_recognised"]) + "."]
    L += ["", f"Modello del {o['model']['trained_on']}, {fmt(o['model']['n'])} giochi usciti fino al {o['model']['data_to']}. Provato su {fmt(t['n'])} giochi di {t['months']} mesi mai visti: "
          f"errore ridotto del {pct(t['error_cut'])} rispetto alla migliore regola semplice (almeno del {pct(t['error_cut_dated'])} usando solo dati con data certa); il risultato vero cadeva nell'intervallo delle recensioni nel {pct(t['interval_80'])} dei casi (atteso 80%). "
          "Le copie vengono dalle recensioni con un rapporto misurato su soli 16 giochi: è la parte più incerta."]
    return "\n".join(L) + "\n"


def report_md(m: dict) -> str:
    b = m["backtest"]
    if not b.get("folds"):
        return f"Modello non provato: {b.get('reason')}\n"
    a, y = b["accuracy"], b["yes"]
    names = dict(media="Frequenza media", prezzo="Stessa fascia di prezzo", regola_demo_fest="Demo o Next Fest annunciati (regola di novembre)")
    L = ["# Quanto ci prende la previsione", "", f"Domanda: il gioco supera le 30 recensioni nei primi 30 giorni? {fmt(b['n'])} giochi a pagamento di {b['months']} mesi, ognuno giudicato da un modello che aveva visto solo il passato. "
         f"Ce l'hanno fatta in {fmt(b['over'])}.", "", "| | Errore (Brier, più basso è meglio) | Risposte giuste |", "|---|---|---|", f"| **Nuovo modello** | **{b['brier']}** | **{100 * a['model']:.1f}%** |"]
    L += [f"| {names[k]} | {v} | {format(100 * a['old_rule'], '.1f') + '%' if k == 'regola_demo_fest' else format(100 * a['always_no'], '.1f') + '% (sempre no)' if k == 'media' else ''} |" for k, v in b["rivals"].items()]
    L.insert(-len(b["rivals"]), f"| Lo stesso, solo con dati datati prima dell'uscita | {b['dated']['brier']} | |")
    L += ["", "Prezzo, lingue e tag sono letti dalla pagina di oggi, e i giocatori possono aggiungere tag dopo l'uscita: il valore vero sta tra le prime due righe. Lo diranno le previsioni bloccate prima dell'uscita.",
          "", f"Quando dice sì ({fmt(y['n'])} volte) ha ragione nel {pct(y['right'] / max(1, y['n']))} dei casi, e trova {fmt(y['right'])} dei {fmt(y['found_of'])} successi.", "", "## Mese per mese", "",
          "| Mese | Giochi | AUC | AUC tra i soli giochi curati | Errore | Miglior regola semplice |", "|---|---|---|---|---|---|"]
    L += [f"| {f['month']} | {f['n']} | {f['auc']} | {f['auc_serious']} (n={f['n_serious']}) | {f['brier']} | {min(f['rivals'].values())} |" for f in b["folds"]]
    L += ["", "«Curati» = con una demo o almeno 3 annunci prima dell'uscita: è il confronto che conta per un gioco serio.", "", "## Quando dice X%, succede davvero?", "", "| Diceva | È successo | Giochi |", "|---|---|---|"]
    L += [f"| {pct(c['said'])} | {pct(c['happened'])} | {fmt(c['n'])} |" for c in b["calibration"]]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- CLI
def load_model(path: str | None = None) -> dict:
    """The owner's own model when it is usable and rests on at least as many games as the one shipped with the skill."""
    if path:
        return load_json(path)
    ms = [load_json(p) for p in (user_dir("forecast_model.json"), SHIPPED) if os.path.exists(p)]
    ms = [m for m in ms if m.get("version") == VERSION and m.get("weights")]
    if not ms:
        raise SystemExit("nessun modello: lancia `steam_base.py daily` e poi `forecast.py train`")
    return max(ms, key=lambda m: (bool(m.get("usable")), m.get("n", 0), m.get("trained_on") or ""))


def from_steam(appid: int, today: str, db=None) -> dict:
    """The public page of a game not yet released -> the same fields as prelaunch.json, as they are today."""
    got = sb.items([appid])
    if not got:
        raise SystemExit(f"pagina Steam di {appid} non letta")
    f, now = sb.flat(got[0], today), sb.ts(today)
    if f["release_ts"] and f["release_ts"] < now and not (got[0].get("release") or {}).get("is_coming_soon"):
        raise SystemExit("gioco già uscito: la previsione serve prima dell'uscita")
    demos = [sb.flat(i, today) for i in sb.items(json.loads(f["demos"]))] if f["demos"] != "[]" else []
    counts = [sb.count_reviews(d["appid"], 1, now) for d in demos]
    news = sb.read_news(appid)
    g = dict(name=f["name"], price=f["price_cents"] / 100 if f["price_cents"] else None, is_free=bool(f["is_free"]), languages=f["n_languages"], tags=json.loads(f["tags"]), early_access=bool(f["early_access"]),
             multiplayer=bool({1, 9, 38, 36, 49, 24, 37, 39} & set(json.loads(f["categories"]))), demo_days=max([round((now - d["release_ts"]) / sb.DAY) for d in demos if d["release_ts"]], default=0))
    if all(c is not None for c in counts):
        g.update(demo_reviews=sum(c[0] for c in counts), demo_positive=sum(c[1] for c in counts))
    if news is not None:
        g.update(news_n=len(news), news_60=sum(x[0] > now - 60 * sb.DAY for x in news), news_days=round((now - min(x[0] for x in news)) / sb.DAY) if news else 0, next_fest=any("fest" in x[1] for x in news), playtest=any("playtest" in x[1] for x in news))
    makers, pubs = set(json.loads(f["developers"])), set(json.loads(f["publishers"]))
    g["publisher"] = sorted(pubs)[0] if pubs and not makers & pubs else ""
    if db is not None and makers:                                   # the studio's past, when the local base goes back far enough
        old = [o for o in sb.rows(db) if makers & set(o["developers"]) and sb.ts(o["release"]) < now]
        if old or (db.execute("select value from meta where key='from'").fetchone() or {"value": "9"})["value"] <= "2020":
            g.update(dev_games=len(old), dev_best=max((o["d90"] or 0 for o in old), default=0))
        spot = db.execute("select day, position from ranks where appid=? order by day desc limit 1", (appid,)).fetchone()
        if spot:
            g["wishlist_position"] = dict(day=spot["day"], position=spot["position"])
    return g


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--today", default=dt.date.today().isoformat()); ap.add_argument("--db"); ap.add_argument("--model")
    s = ap.add_subparsers(dest="cmd", required=True)
    t = s.add_parser("train"); t.add_argument("-o", "--out"); t.add_argument("--today", default=argparse.SUPPRESS)
    p = s.add_parser("predict"); p.add_argument("--game", required=True)
    q = s.add_parser("appid"); q.add_argument("appid", type=int)
    r = s.add_parser("report"); r.add_argument("--md")
    for x in (p, q):
        x.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE", help="try a change, e.g. price=9.99 demo_days=60 next_fest=true"); x.add_argument("-o", "--out"); x.add_argument("--md")
    a = ap.parse_args(argv)
    if a.cmd == "train":
        m = train(sb.open_db(a.db), a.today)
        if not m.get("weights"):
            print(m["reason"] + ". Resta in uso il modello fornito con la skill.")
            return 0
        path = a.out or user_dir("forecast_model.json")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, separators=(",", ":"))
        print(report_md(m))
        return 0
    m = load_model(a.model)
    if a.cmd == "report":
        text = report_md(m)
    else:
        g = load_json(a.game) if a.cmd == "predict" else from_steam(a.appid, a.today, sb.open_db(a.db))
        for kv in a.set:
            k, _, v = kv.partition("=")
            try:
                g[k] = json.loads(v.lower() if v.lower() in ("true", "false", "null") else v)
            except ValueError:
                g[k] = v
        o = predict(m, g, a.today)
        if a.out:
            write_json(dict(o, inputs=g), a.out)
        text = to_md(o)
    if getattr(a, "md", None):
        with open(a.md, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
