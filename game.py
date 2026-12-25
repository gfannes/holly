"""Quiz rules. All time values are server milliseconds."""

from collections import Counter
import secrets
import math
from random import SystemRandom
from fractions import Fraction

rng = SystemRandom()
PLAYERS = list("01234")
ALL = PLAYERS + ["5"]
GHOST = "ghost"
NUMERIC = ("greed", "average", "closest", "exact", "x")
PREPLAY = (
    "measure",
    "greed",
    "average",
    "closest",
    "exact",
    "choice",
    "multi",
    "speaker",
)
KINDS = PREPLAY + ("slide", "manual", "pair", "x", "leader", "rank", "ghost")
CHALLENGES = ("measure", "choice", "multi", "exact", "speaker", "manual")
DEFAULT_BUDGET = 20
DEFAULT_BET_MAX = 5
DEFAULTS = dict(
    greedMax=5,
    greedMultiplier=1,
    comeback=False,
    before="normal",
    decisionTime=15,
    bonus=3,
    prompt="",
    unit="",
    showBoard=True,
    choices=["Yes", "No"],
    correct=0,
    low=1,
    high=100,
    seconds=30,
    overtime=True,
    live=True,
    points=5,
    offset=-5,
    share=3,
    steal=5,
    lose=0,
    both=0,
    samples=4,
    tolerance=5,
    solo=10,
    pickTime=15,
    image="",
    preplay=False,
    prior=None,
)


def check(ok, message="Invalid request"):
    if not ok:
        raise ValueError(message)


def question(kind, prompt, **kw):
    return {**DEFAULTS, "kind": kind, "prompt": prompt, **kw}


FAMILY = ["Lander", "Tibe", "Siem", "Moeders", "Vaders", "Tuur"]


def starter():
    return dict(
        names=FAMILY.copy(),
        betBudget=DEFAULT_BUDGET,
        betMax=DEFAULT_BET_MAX,
        reserve=30,
        questions=[
            question(
                "greed",
                "Pick 1–5. The most popular repeated number scores zero. Highest breaks a tie.",
                high=5,
                preplay=True,
            ),
            question(
                "average",
                "Pick 1–100. Aim five below the group average.",
                points=15,
                preplay=True,
            ),
            question("pair", "Steal or share with your neighbour?"),
            question(
                "choice",
                "Which country gives London its Trafalgar Square Christmas tree?",
                choices=["Denmark", "Norway", "Sweden"],
                correct=1,
            ),
            question("speaker", "“I’m only here for the dessert.” Who said it?"),
            question("manual", "Wat staat hier in godsnaam?", points=2),
            question("x", "Guess the secret upper limit X.", high=999, points=12),
            question("leader", "Who is leading the quiz?"),
            question("rank", "Where are you in the standings?"),
            question(
                "ghost", "Where does the host rank including preplay and Steal or Share?"
            ),
        ],
    )


def options(q, names):
    return {
        "predict": list(range(6)),
        "choice": q["choices"],
        "multi": q["choices"],
        "speaker": names,
        "leader": names[:5],
        "rank": list(range(1, 6)),
        "ghost": list(range(1, 7)),
        "pair": ["Share", "Steal"],
        "greed": range(1, q.get("greedMax", 5) + 1),
    }.get(q["kind"])


def in_range(q, guess):
    # Compare decimal values exactly so guesses on either boundary count.
    target = Fraction(str(q["correct"]))
    return abs(Fraction(str(guess)) - target) * 100 <= target * q["tolerance"]


def valid(q, a, names):
    if q["kind"] == "measure":
        return type(a) in (int, float) and 0 <= a <= 1e100 and math.isfinite(a)
    if q["kind"] == "manual":
        return isinstance(a, str) and 0 < len(a.strip()) <= 500
    if q["kind"] == "multi":
        return (
            isinstance(a, list)
            and bool(a)
            and all(type(i) is int and 0 <= i < len(q["choices"]) for i in a)
            and len(set(a)) == len(a)
        )
    if type(a) is not int:
        return False
    opts = options(q, names)
    if opts:
        return (
            a in opts if q["kind"] in ("rank", "ghost", "greed") else 0 <= a < len(opts)
        )
    return q["low"] <= a <= q["high"]


def validate(d):
    names = d["names"]
    check(
        len(names) == 6
        and len(set(names)) == 6
        and all(0 < len(n.strip()) <= 30 for n in names),
        "Enter six distinct names",
    )
    check(type(d["reserve"]) is int and 0 <= d["reserve"] <= 3600, "Invalid reserve")
    budget = d.get("betBudget", DEFAULT_BUDGET)
    check(
        type(budget) is int and 1 <= budget <= 1000000,
        "Set a positive whole-number Hubris budget",
    )
    cap = d.get("betMax", DEFAULT_BET_MAX)
    check(
        type(cap) is int and 1 <= cap <= 1000000,
        "Set a positive whole-number maximum bet per question",
    )
    for q in d["questions"]:
        check(type(q.get("comeback", False)) is bool, "Invalid Comeback setting")
        mode = q.get("before", "normal")
        if mode != "normal":
            check(
                mode in ("predict", "bet") and q["kind"] in CHALLENGES,
                "Invalid question mode",
            )
            check(
                type(q.get("decisionTime")) is int and 1 <= q["decisionTime"] <= 3600,
                "Check decision time",
            )
            if mode == "predict":
                check(
                    type(q.get("bonus")) is int and 0 <= q["bonus"] <= 1000000,
                    "Check prediction bonus",
                )
            else:
                check(
                    not q["preplay"],
                    "Hubris questions cannot count for host comparison",
                )
            if q["kind"] == "manual":
                check(q["points"] > 0, "Manual grading needs a positive maximum")
        check(
            q["kind"] in KINDS and q["prompt"].strip(),
            "Choose a type and enter a prompt",
        )
        for key in (
            "seconds",
            "pickTime",
            "points",
            "solo",
            "share",
            "steal",
            "lose",
            "both",
            "samples",
            "low",
            "high",
            "offset",
            "tolerance",
        ):
            check(
                type(q[key]) is int and -1000000 <= q[key] <= 1000000, f"Invalid {key}"
            )
        check(
            min(q["seconds"], q["pickTime"], q["samples"]) > 0
            and q["samples"] <= 50
            and 0 <= q["tolerance"] <= 100,
            "Check timers, sample count and tolerance",
        )
        check(
            q["points"] >= 0 and q["low"] <= q["high"], "Check points and number limits"
        )
        if q["kind"] == "measure":
            check(
                valid(q, q["correct"], names) and q["correct"] > 0,
                "Enter a positive target measurement",
            )
            check(
                isinstance(q["unit"], str) and len(q["unit"]) <= 24, "Use a short unit"
            )
        if q["kind"] == "greed":
            maximum = q.get("greedMax", 5)
            multiplier = q.get("greedMultiplier", 1)
            check(
                type(maximum) is int and 2 <= maximum <= 1000000,
                "Check the highest Greed number",
            )
            check(
                type(multiplier) is int and 1 <= multiplier <= 1000000,
                "Check the Greed multiplier",
            )
        if q["kind"] == "x":
            check(q["low"] >= 1, "X must be positive")
        if q["kind"] in ("choice", "multi"):
            check(
                len(q["choices"]) >= 2 and all(c.strip() for c in q["choices"]),
                "Enter at least two choices",
            )
        if q["kind"] == "multi":
            check(
                len(set(c.strip().casefold() for c in q["choices"]))
                == len(q["choices"]),
                "Use distinct choices",
            )
            check(valid(q, q["correct"], names), "Tick at least one correct choice")
        if q["kind"] in ("exact", "closest", "choice", "speaker"):
            check(valid(q, q["correct"], names), "Check the correct answer")
        if q["preplay"]:
            check(
                q["kind"] in PREPLAY
                and (q["prior"] is None or valid(q, q["prior"], names)),
                "Invalid preplay",
            )


def rank(scores, score):
    return 1 + sum(s > score for s in scores.values())


def blocked(answers):
    return max(
        ((count, n) for n, count in Counter(answers.values()).items() if count > 1),
        default=(0, None),
    )[1]


def split(points, count):
    return (2 * points + count) // (2 * count)


def target(q, a):
    return (
        Fraction(sum(a.values()), len(a)) + q["offset"]
        if q["kind"] == "average"
        else q["correct"]
    )


def ordinary(q, answers, snapshot):
    """The host is evaluated against the real benchmark, never in the actual pool."""
    k, prize = q["kind"], q["points"]
    prior = q["prior"] if q["preplay"] else None
    entries = dict(answers)
    if prior is not None:
        entries[GHOST] = prior
    if k == "multi":
        key = set(q["correct"])
        return {
            p: sum(1 if i in key else -1 for i in picks) for p, picks in entries.items()
        }
    if k == "greed":
        bad = blocked(answers)
        return {
            p: 0 if a == bad else a * q.get("greedMultiplier", 1)
            for p, a in entries.items()
        }
    if k in ("average", "closest"):
        if not answers:
            return {}
        t = target(q, answers)
        best = min(abs(a - t) for a in answers.values())
        winners = [p for p, a in answers.items() if abs(a - t) == best]
        result = {p: split(prize, len(winners)) for p in winners}
        if prior is not None and abs(prior - t) <= best:
            result[GHOST] = (
                prize if abs(prior - t) < best else split(prize, len(winners) + 1)
            )
        return result

    def right(p, a):
        if k == "measure":
            return in_range(q, a)
        if k == "leader":
            return snapshot["rank"][str(a)] == 1
        if k == "rank":
            return snapshot["rank"][p] == a
        if k == "ghost":
            return snapshot["ghost"] == a
        return a == q["correct"]

    return {p: prize for p, a in entries.items() if right(p, a)}


def partner(p, step):
    i = int(p)
    return str((i + (1 if i % 2 == step else -1)) % 6)


def session(deck, practice):
    names = deck["names"]
    return dict(
        deck={"betMax": DEFAULT_BET_MAX, **deck},
        practice=practice,
        tokens={},
        i=-1,
        step=0,
        phase="lobby",
        scores=dict.fromkeys(PLAYERS, 0),
        comparison=dict.fromkeys(PLAYERS + [GHOST], 0),
        reserve=dict.fromkeys(ALL, deck["reserve"] * 1000),
        pending=[],
        history=[],
        snapshot=None,
        answers={},
        active=[],
        turn=0,
        drafts={},
        names=names,
        nicknames={},
    )


def current(s):
    return s["deck"]["questions"][s["i"]]


def deciding(s):
    return s["step"] == 0 and current(s).get("before", "normal") != "normal"


def bet_limit(s, p):
    # Sessions saved before the cap was introduced retain their original rules.
    remaining = s["budget"].get(p, 0)
    return min(remaining, s["deck"].get("betMax", remaining))


def active_question(s, p=None):
    """Keep the real prompt, photograph and options private until the second turn."""
    q = current(s)
    if not deciding(s):
        return q
    mode = q["before"]
    prompt = (
        "How many of the five players will get it right, including you?"
        if mode == "predict"
        else "How much will you bet on getting it right?"
    )
    return question(
        mode,
        prompt,
        low=0,
        high=bet_limit(s, p) if mode == "bet" else 5,
        seconds=q["decisionTime"],
        points=q["bonus"] if mode == "predict" else 0,
        overtime=q["overtime"],
        comeback=q.get("comeback", False),
        live=False,
    )


def start(s, now):
    check(s["phase"] in ("lobby", "review", "between"), "Wait for the round to finish")
    if s["phase"] != "between":
        i = s["i"] + 1
        check(i < len(s["deck"]["questions"]), "No more questions")
        q = s["deck"]["questions"][i]
        ranking = q["kind"] in ("rank", "leader", "ghost")
        starts_comeback = q.get("comeback", False) and q["kind"] != "slide"
        if ranking or starts_comeback or (q["kind"] == "slide" and q["showBoard"]):
            check(not s["pending"], "Mark pending answers first")
        if starts_comeback:
            lowest = min(s["scores"].values())
            s["comebackSeats"] = [p for p in PLAYERS if s["scores"][p] == lowest]
        else:
            s["comebackSeats"] = []
        if ranking:
            scores = s["scores"]
            # Add both rounds from history so resumed sessions count them too.
            comparison = s["comparison"].copy()
            for record in s["history"]:
                if s["deck"]["questions"][record["i"]]["kind"] == "pair":
                    for seat, points in record["awards"].items():
                        comparison[GHOST if seat == "5" else seat] += points
            s["snapshot"] = dict(
                rank={p: rank(scores, v) for p, v in scores.items()},
                ghost=rank({p: comparison[p] for p in PLAYERS}, comparison[GHOST]),
            )
        else:
            s["snapshot"] = None
        s.update(i=i, step=0, previous={}, draws=[], secret=None, decisions={})
        if q.get("before") == "bet":
            s.setdefault(
                "budget",
                dict.fromkeys(PLAYERS, s["deck"].get("betBudget", DEFAULT_BUDGET)),
            )
    else:
        s["step"] += 1
    q, step = current(s), s["step"]
    if q["kind"] == "slide":
        s.update(
            phase="review",
            active=[],
            answers={},
            drafts={},
            deadline=None,
            turn=s["turn"] + 1,
        )
        return
    active, seconds = PLAYERS, active_question(s)["seconds"]
    if q["kind"] == "pair":
        active = ALL
    if q["kind"] == "x":
        solo = str(step // 2)
        if step % 2:
            active = [p for p in PLAYERS if p != solo]
        else:
            active, seconds = [solo], q["pickTime"]
            s.update(draws=[], secret=None)
    s.update(
        phase="open",
        active=active,
        deadline=now + seconds * 1000,
        answers={},
        drafts={},
        turn=s["turn"] + 1,
    )


def score_challenge(q, record, correct):
    # Keep correctness separate from awards. An incorrect guess can still earn a prediction bonus.
    record["correctSeats"] = sorted(correct)
    decisions = record["decisions"]
    awards = record["awards"]
    if q["before"] == "predict":
        for p, guess in decisions.items():
            if guess == len(correct):
                awards[p] = awards.get(p, 0) + q["bonus"]
    else:
        for p, stake in decisions.items():
            awards[p] = (stake or 0) * (1 if p in correct else -1)


def score_delta(record, seat):
    # Keep raw awards for partial grades and outcome checks.
    value = record["awards"].get(seat, 0)
    if value > 0 and seat in record.get("comebackSeats", ()):
        return 2 * value
    return value


def settle(s):
    q, step, a = current(s), s["step"], s["answers"]
    k = q["kind"]
    if deciding(s):
        s["decisions"] = a.copy()
        if q["before"] == "bet":
            for p, stake in a.items():
                s["budget"][p] -= stake or 0
        s["phase"] = "between"
        return
    result = {}
    more = False
    if k == "pair":
        for p in ALL:
            other = partner(p, step)
            if a[p] is not None and a[other] is not None:
                result[p] = q[(("share", "lose"), ("steal", "both"))[a[p]][a[other]]]
        if not step:
            s["previous"] = a
            more = True
    elif k == "x":
        solo = str(step // 2)
        if not step % 2:
            x = a[solo]
            if x is None:
                # A missing secret forfeits this duel.
                s["step"] += 1
                result = {p: split(q["points"], 4) for p in PLAYERS if p != solo}
            else:
                s.update(
                    secret=x, draws=[rng.randint(1, x) for _ in range(q["samples"])]
                )
                s["phase"] = "between"
                start(s, s["lastLock"])
                return
        else:
            x = s["secret"]
            hit = any(
                v is not None and abs(v - x) * 100 <= q["tolerance"] * x
                for v in a.values()
            )
            result = {p: split(q["points"], 4) for p in a} if hit else {solo: q["solo"]}
        more = s["step"] < 9
    elif k == "manual":
        rows = [dict(p=p, text=v) for p, v in a.items() if v is not None]
        rng.shuffle(rows)
        if rows:
            s["pending"].append(dict(i=s["i"], rows=rows))
    else:
        result = ordinary(
            q, {p: v for p, v in a.items() if v is not None}, s["snapshot"]
        )
        if q["preplay"] and q["prior"] is not None:
            for p in s["comparison"]:
                s["comparison"][p] += result.get(p, 0)
    record = dict(i=s["i"], step=s["step"], awards=result)
    if s.get("comebackSeats"):
        record["comebackSeats"] = s["comebackSeats"].copy()
    if q.get("before") in ("predict", "bet"):
        record["decisions"] = s["decisions"]
        if k != "manual" or not rows:
            if k == "multi":
                correct = {p for p, v in a.items() if v and set(v) == set(q["correct"])}
            else:
                correct = set(result).intersection(PLAYERS)
            score_challenge(q, record, correct)
    for p in PLAYERS:
        s["scores"][p] += score_delta(record, p)
    if k == "ghost":
        record["hostRank"] = s["snapshot"]["ghost"]
    s["history"].append(record)
    s["phase"] = "between" if more else "review"


def mark(s, i, grades):
    check(s["pending"] and s["pending"][0]["i"] == i, "Already marked")
    rows = s["pending"][0]["rows"]
    q = s["deck"]["questions"][i]
    maximum = 1 if q.get("before") == "bet" else q["points"]
    check(
        len(rows) == len(grades)
        and all(
            type(g) == int and 0 <= g <= maximum
            for g in grades
        )
    )
    record = next(r for r in s["history"] if r["i"] == i)
    for row, g in zip(rows, grades):
        record["awards"][row["p"]] = g
    if "decisions" in record:
        correct = {p for p, v in record["awards"].items() if v == maximum}
        score_challenge(q, record, correct)
    for p in record["awards"]:
        s["scores"][p] += score_delta(record, p)
    s["pending"].pop(0)


def allowance(s, p):
    return s["reserve"][p] if current(s)["overtime"] else 0


def submit(s, p, value, now, lock=True):
    check(
        s["phase"] == "open" and p in s["active"] and p not in s["answers"],
        "Answer closed",
    )
    check(
        value is None or valid(active_question(s, p), value, s["names"]),
        "Invalid answer",
    )
    s["drafts"][p] = value
    if lock:
        s["answers"][p] = value
        s["reserve"][p] -= min(allowance(s, p), max(0, now - s["deadline"]))
        s["lastLock"] = now
        if len(s["answers"]) == len(s["active"]):
            settle(s)


def expire(s, now):
    changed = False
    while s["phase"] == "open":
        expired = [
            (s["deadline"] + allowance(s, p), p)
            for p in s["active"]
            if p not in s["answers"]
        ]
        end, p = min(expired)
        if now < end:
            break
        submit(s, p, s["drafts"].get(p), end)
        changed = True
    return changed


def simulate(s, now):
    check(s["practice"] and s["phase"] == "open")
    q = active_question(s)
    opts = options(q, s["names"])
    for p in s["active"]:
        if p in s["answers"]:
            continue
        if q["kind"] == "bet":
            value = rng.randint(0, bet_limit(s, p))
        elif q["kind"] == "measure":
            value = min(1e100, float(f'{q["correct"]*rng.uniform(.8,1.2):.5g}'))
        elif q["kind"] == "manual":
            value = "Sample guess " + secrets.token_hex(2)
        elif q["kind"] == "multi":
            value = sorted(rng.sample(range(len(opts)), rng.randint(1, len(opts))))
        elif opts:
            value = (
                rng.choice(opts)
                if q["kind"] in ("rank", "ghost", "greed")
                else rng.randrange(len(opts))
            )
        else:
            value = rng.randint(q["low"], q["high"])
        submit(s, p, value, now)


def public_question(q):
    if q["kind"] == "slide":
        return {key: q[key] for key in ("kind", "prompt", "image", "showBoard")}
    fields = ["kind", "prompt", "image", "seconds", "overtime", "points"]
    fields += {
        "choice": ["choices"],
        "multi": ["choices"],
        "x": ["low", "high", "tolerance", "samples", "pickTime", "solo"],
        "pair": ["share", "steal", "lose", "both"],
        "average": ["low", "high", "offset"],
        "closest": ["low", "high"],
        "exact": ["low", "high"],
        "measure": ["unit", "tolerance"],
        "bet": ["low", "high"],
    }.get(q["kind"], [])
    data = {f: q[f] for f in fields}
    if q["kind"] == "greed":
        data.update(
            greedMax=q.get("greedMax", 5), greedMultiplier=q.get("greedMultiplier", 1)
        )
    if q.get("comeback"):
        data["comeback"] = True
    if q.get("before") in ("predict", "bet"):
        data.update(
            before=q["before"], decisionTime=q["decisionTime"], bonus=q.get("bonus", 0)
        )
    return data


def upcoming(s):
    """Preview the next host-controlled start without advancing the clock."""
    i, step = s["i"] + 1, 0
    if s["phase"] == "final":
        return None
    if s["i"] >= 0:
        k = current(s)["kind"]
        if deciding(s):
            i, step = s["i"], 1
        if k == "pair" and s["step"] == 0:
            i, step = s["i"], 1
        if k == "x" and s["step"] < 8:
            i, step = s["i"], (s["step"] // 2 + 1) * 2
    if i >= len(s["deck"]["questions"]):
        return None
    return dict(i=i, step=step, q=public_question(s["deck"]["questions"][i]))


def nickname(s, seat, value):
    check(isinstance(value, str), "Enter a nickname")
    name = " ".join(value.split())
    check(1 <= len(name) <= 24, "Use 1–24 characters for your nickname")
    nicknames = s.setdefault("nicknames", {})
    check(
        all(
            other == seat or n.casefold() != name.casefold()
            for other, n in nicknames.items()
        ),
        "That nickname is already taken",
    )
    nicknames[seat] = name


def outcome(q, awards, p):
    """Return one player's result without exposing their award or anyone else's."""
    k = q["kind"]
    if k == "manual":
        if p not in awards:
            return "grading"
        if 0 < awards[p] < q["points"]:
            return "partial"
        return "correct" if awards[p] > 0 else "wrong"
    if k == "pair" and p not in awards:
        return "unplayed"
    if k in ("pair", "greed"):
        return "won" if awards[p] > 0 else "lost"
    if k in ("x", "closest", "average"):
        return "won" if p in awards else "lost"
    return "correct" if p in awards else "wrong"


def view(s, p, now):
    """Only send public state and the requesting seat's own information."""
    v = {k: s[k] for k in ("names", "phase", "turn", "i", "step", "practice")}
    v["nicknames"] = s.get("nicknames", {})
    v.update(now=now, me=p, joined=list(s["tokens"]), total=len(s["deck"]["questions"]))
    if s["phase"] == "final":
        v["scores"] = s["scores"]
        if any(q["kind"] == "ghost" for q in s["deck"]["questions"]):
            v["ghostRanks"] = [r["hostRank"] for r in s["history"] if "hostRank" in r]
    if s["i"] < 0:
        return v
    q = active_question(s, p)
    k = q["kind"]
    a = {key: n for key, n in s["answers"].items() if n is not None}
    v.update(
        q=public_question(q),
        deadline=s["deadline"],
        active=s["active"],
        count=len(s["answers"]),
        locked=p in s["answers"],
    )
    if k == "x":
        v.update(draws=s["draws"], challenger=str(s["step"] // 2))
        if s["phase"] != "open" and q["live"]:
            v["secret"] = s["secret"]
            v["groupWon"] = v["challenger"] not in s["history"][-1]["awards"]
    if k == "slide" and q["showBoard"]:
        v["scores"] = s["scores"]
    if k == "bet" and p in PLAYERS:
        v["remaining"] = s["budget"][p]
        v["betsLeft"] = sum(
            f.get("before") == "bet" for f in s["deck"]["questions"][s["i"] + 1 :]
        )
    if (
        q.get("before") == "predict"
        and s["phase"] == "review"
        and "correctSeats" in s["history"][-1]
    ):
        v["actual"] = len(s["history"][-1]["correctSeats"])
    if p is None:
        return v
    v.update(bank=s["reserve"][p], value=s["drafts"].get(p))
    if deciding(s):
        return v
    challenge = q.get("before") in ("predict", "bet") and p in PLAYERS
    settled = challenge and s["phase"] != "open" and "correctSeats" in s["history"][-1]
    if challenge:
        decision = s["decisions"][p]
        if q["before"] == "bet":
            v["stake"] = decision or 0
            if settled:
                v["delta"] = score_delta(s["history"][-1], p)
        elif settled:
            v["predicted"] = decision
    if k == "x" and s["step"] % 2 and p == v["challenger"] and s["secret"] is not None:
        v.update(locked=True, value=s["secret"])
    if k == "pair":
        v["partner"] = partner(p, s["step"])
        if s["step"] or s["phase"] == "between":
            nxt = partner(p, 1)
            v.update(nextPartner=nxt, previous=s["previous"][nxt])
    if s["phase"] == "final" and p in PLAYERS:
        v["delayed"] = []
        for record in s["history"]:
            question = s["deck"]["questions"][record["i"]]
            if "decisions" in record:
                hit = p in record["correctSeats"]
                item = dict(
                    number=record["i"] + 1, outcome="correct" if hit else "wrong"
                )
                if question["before"] == "predict":
                    item.update(
                        predicted=record["decisions"][p],
                        actual=len(record["correctSeats"]),
                    )
                else:
                    item.update(
                        stake=record["decisions"][p] or 0, delta=score_delta(record, p)
                    )
                v["delayed"].append(item)
            elif question["kind"] in ("leader", "rank", "ghost") or (
                question["kind"] == "manual" and p in record["awards"]
            ):
                v["delayed"].append(
                    dict(
                        number=record["i"] + 1,
                        outcome=outcome(question, record["awards"], p),
                    )
                )
    if k == "multi" and v["locked"]:
        if v["value"] is None:
            v["outcome"] = "timeout"
        elif q["live"] or s["phase"] != "open":
            key = set(q["correct"])
            picks = set(v["value"])
            v["outcome"] = (
                "correct" if picks == key else "partial" if picks & key else "wrong"
            )
            v["pickResults"] = [i in key for i in v["value"]]
            v["missed"] = len(key - picks)
        return v
    if s["phase"] != "open" and (v["locked"] or (k == "x" and p in PLAYERS)):
        if k != "x" and v["value"] is None:
            v["outcome"] = "timeout"
        elif settled:
            v["outcome"] = (
                "correct" if p in s["history"][-1]["correctSeats"] else "wrong"
            )
        else:
            v["outcome"] = outcome(q, s["history"][-1]["awards"], p)
    elif v["locked"] and q["live"] and k in ("choice", "speaker", "exact"):
        v["outcome"] = "correct" if v["value"] == q["correct"] else "wrong"
    if s["phase"] == "review" and p in PLAYERS:
        if k == "leader":
            v["leaders"] = [
                seat for seat, place in s["snapshot"]["rank"].items() if place == 1
            ]
        elif k == "rank":
            v["place"] = s["snapshot"]["rank"][p]
        elif k == "ghost":
            v["place"] = s["snapshot"]["ghost"]
    if k == "measure" and v["locked"] and (q["live"] or s["phase"] != "open"):
        v["right"] = q["correct"]
        if v["value"] is not None:
            v["outcome"] = "correct" if in_range(q, v["value"]) else "wrong"
        return v
    if not v["locked"] or not q["live"]:
        return v
    if k == "greed":
        v.update(counts=Counter(a.values()), bad=blocked(a))
    elif k == "average" and a:
        v.update(mean=sum(a.values()) / len(a), target=float(target(q, a)))
    elif k in ("choice", "speaker", "exact", "closest"):
        if k == "speaker":
            v["speakerSeat"] = q["correct"]
        opts = options(q, s["names"])
        v["right"] = opts[q["correct"]] if opts else q["correct"]
    return v
