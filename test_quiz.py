import concurrent.futures
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game as g
import quiz


class Rules(unittest.TestCase):
    def begin(self, kind, **options):
        s = g.session(
            dict(
                names=g.starter()["names"],
                reserve=30,
                questions=[g.question(kind, "Test", **options)],
            ),
            False,
        )
        g.start(s, 0)
        return s

    def test_personal_result_waits_for_group(self):
        for kind, values in [
            ("greed", [5, 4, 3, 2, 5]),
            ("average", [50, 35, 25, 40, 50]),
        ]:
            s = self.begin(kind)
            g.submit(s, "0", values[0], 1)
            self.assertNotIn("outcome", g.view(s, "0", 1))
            for p, n in zip(g.PLAYERS[1:], values[1:]):
                g.submit(s, p, n, 2)
            self.assertEqual(g.view(s, "0", 2)["outcome"], "lost")
            self.assertEqual(g.view(s, "1", 2)["outcome"], "won")
            self.assertNotIn("outcome", g.view(s, None, 2))

    def test_personal_grades_and_rank_feedback(self):
        s = self.begin("manual", points=2)
        for p in g.PLAYERS:
            g.submit(s, p, "test", 1)
        self.assertEqual(g.view(s, "0", 1)["outcome"], "grading")
        g.mark(s, 0, [1] * 5)
        self.assertEqual(g.view(s, "0", 2)["outcome"], "partial")
        s = self.begin("rank")
        for p in g.PLAYERS:
            g.submit(s, p, 1, 1)
        self.assertEqual(g.view(s, "0", 1)["outcome"], "correct")
        self.assertEqual(g.view(s, "0", 1)["place"], 1)
        self.assertNotIn("delayed", g.view(s, "0", 1))
        s["phase"] = "final"
        self.assertEqual(g.view(s, "0", 2)["delayed"][0]["outcome"], "correct")

    def test_multi_scoring_and_feedback(self):
        s = self.begin(
            "multi",
            choices=["A", "B", "C", "D"],
            correct=[0, 2],
            preplay=True,
            prior=[2, 3],
        )
        g.validate(s["deck"])
        for p, a in zip(g.PLAYERS, [[2, 0], [1, 3], [0, 1, 2], [0], [0, 3]]):
            g.submit(s, p, a, 1)
        self.assertEqual(list(s["scores"].values()), [2, -2, 1, 1, 0])
        self.assertEqual(s["comparison"]["ghost"], 0)
        self.assertEqual(g.view(s, "0", 2)["outcome"], "correct")
        self.assertEqual(g.view(s, "1", 2)["outcome"], "wrong")
        self.assertEqual(g.view(s, "2", 2)["pickResults"], [True, False, True])
        self.assertEqual(g.view(s, "3", 2)["missed"], 1)
        self.assertNotIn("correct", g.view(s, None, 2)["q"])
        self.assertNotIn("pickResults", g.view(s, None, 2))

    def test_multi_drafts_and_validation(self):
        s = self.begin("multi", choices=["A", "B", "C"], correct=[0, 1], live=False)
        for invalid in [0, [], [1, 1], [-1], [3], [False], ["1"]]:
            with self.assertRaises(ValueError):
                g.submit(s, "0", invalid, 1)
        g.submit(s, "0", [0, 2], 1, False)
        g.submit(s, "0", [2], 2, False)
        self.assertEqual(g.view(s, "0", 3)["value"], [2])
        g.submit(s, "1", [1], 3)
        self.assertNotIn("pickResults", g.view(s, "1", 4))
        with self.assertRaises(ValueError):
            g.submit(s, "1", [0, 1], 5)
        g.expire(s, 60000)
        self.assertEqual(list(s["scores"].values()), [-1, 1, 0, 0, 0])
        self.assertEqual(g.view(s, "1", 60001)["outcome"], "partial")
        self.assertEqual(g.view(s, "2", 60001)["outcome"], "timeout")
        for invalid in [[], [0, 0], [3]]:
            g.current(s)["correct"] = invalid
            with self.assertRaises(ValueError):
                g.validate(s["deck"])

    def test_prediction(self):
        s = self.begin(
            "choice",
            before="predict",
            bonus=4,
            correct=0,
            preplay=True,
            prior=0,
            image="/images/private",
        )
        g.validate(s["deck"])
        self.assertEqual(g.upcoming(s)["q"]["image"], "/images/private")
        for p in (None, "0"):
            v = g.view(s, p, 1)
            self.assertEqual(v["q"]["kind"], "predict")
            self.assertNotIn("choices", v["q"])
            self.assertNotIn("/images/private", json.dumps(v))
        with self.assertRaises(ValueError):
            g.submit(s, "0", 6, 1)
        for p, guess in zip(g.PLAYERS, [2, 3, 2, 0, 5]):
            g.submit(s, p, guess, 1)
        self.assertEqual(s["phase"], "between")
        self.assertFalse(s["history"])
        g.start(s, 100)
        self.assertEqual(s["turn"], 2)
        self.assertNotIn("actual", g.view(s, "0", 100))
        for p, v in zip(g.PLAYERS, [1, 0, 0, 1, 1]):
            g.submit(s, p, v, 101)
        self.assertEqual(list(s["scores"].values()), [4, 5, 9, 0, 0])
        self.assertEqual(s["comparison"]["0"], 0)
        self.assertEqual(s["comparison"]["ghost"], 5)
        v = g.view(s, "0", 102)
        self.assertEqual((v["outcome"], v["actual"], v["predicted"]), ("wrong", 2, 2))
        self.assertNotIn("decisions", v)

    def test_hubris_cap(self):
        s = self.begin("choice", before="bet")
        self.assertEqual(g.view(s, "0", 1)["q"]["high"], 5)
        for lock in (False, True):
            with self.assertRaises(ValueError):
                g.submit(s, "0", 6, 1, lock)
        s["deck"]["betMax"] = 7
        s["budget"]["1"] = 3
        s["budget"]["2"] = 0
        self.assertEqual(g.view(s, "1", 1)["q"]["high"], 3)
        g.submit(s, "0", 7, 1)
        s["practice"] = True
        with patch.object(g.rng, "randint", side_effect=lambda lo, hi: hi):
            g.simulate(s, 2)
        self.assertEqual(list(s["decisions"].values()), [7, 3, 0, 7, 7])
        self.assertEqual(s["budget"]["0"], 13)

    def test_hubris_cap_validation(self):
        deck = g.starter()
        for value in (0, -1, 2.5, True):
            with self.assertRaises(ValueError):
                g.validate(dict(deck, betMax=value))
        del deck["betMax"]
        self.assertEqual(g.session(deck, False)["deck"]["betMax"], 5)

    def test_shared_budget(self):
        s = self.begin("choice", before="bet", correct=1)
        s["deck"]["betMax"] = 20
        s["deck"]["questions"].append(
            g.question("multi", "More", before="bet", correct=[0])
        )
        with self.assertRaises(ValueError):
            g.submit(s, "0", -1, 1)
        for p, stake in zip(g.PLAYERS, [20, 10, 5, 0, 9]):
            g.submit(s, p, stake, 1)
        s = json.loads(json.dumps(s))
        g.start(s, 2)
        for p in g.PLAYERS[:-1]:
            g.submit(s, p, 0 if p == "1" else 1, 3)
        g.expire(s, 65000)
        self.assertEqual(list(s["scores"].values()), [20, -10, 5, 0, -9])
        self.assertEqual(g.view(s, "4", 65000)["delta"], -9)
        g.start(s, 66000)
        self.assertEqual(g.view(s, "0", 66000)["remaining"], 0)
        self.assertEqual(g.view(s, "1", 66000)["remaining"], 10)
        for p, v in [("0", 1), ("1", 11), ("2", 16)]:
            with self.assertRaises(ValueError):
                g.submit(s, p, v, 66001)
        g.submit(s, "1", 10, 66001, False)
        g.expire(s, 120000)
        g.start(s, 120001)
        g.submit(s, "1", [0, 1], 120002)
        g.expire(s, 190000)
        self.assertEqual(s["scores"]["1"], -20)
        self.assertEqual(s["budget"]["1"], 0)

    def test_deferred_grade(self):
        for mode in ("predict", "bet"):
            s = self.begin("manual", before=mode, points=2)
            s["deck"]["questions"].append(g.question("choice", "Next"))
            for p in g.PLAYERS:
                g.submit(s, p, int(p) + 1 if mode == "bet" else 1, 1)
            g.start(s, 2)
            for p in g.PLAYERS[:2]:
                g.submit(s, p, "test", 3)
            g.expire(s, 70000)
            self.assertEqual(g.view(s, "0", 70000)["outcome"], "grading")
            g.start(s, 70001)
            right, wrong = (1, 0) if mode == "bet" else (2, 1)
            g.mark(s, 0, [
                right if r["p"] == "0" else wrong for r in s["pending"][0]["rows"]
            ])
            self.assertEqual(
                list(s["scores"].values()),
                [5, 4, 3, 3, 3] if mode == "predict" else [1, -2, -3, -4, -5],
            )

    def test_measurement(self):
        s = self.begin("measure", correct=1.8, unit="m", tolerance=5, points=4)
        g.validate(s["deck"])
        guesses = [1.71, 1.89, 1.7099, 1.8901, 1.8]
        for p, value in zip(g.PLAYERS, guesses):
            v = g.view(s, p, 1)
            self.assertNotIn("correct", v["q"])
            self.assertNotIn("right", v)
            self.assertNotIn("draws", v)
            g.submit(s, p, value, 1)
            self.assertEqual(g.view(s, p, 1)["right"], 1.8)
        self.assertEqual(list(s["scores"].values()), [4, 4, 0, 0, 4])
        self.assertEqual(g.view(s, "2", 2)["outcome"], "wrong")

    def test_measurement_hubris(self):
        s = self.begin("measure", before="bet", correct=250, unit="g", live=False)
        g.validate(s["deck"])
        for p in g.PLAYERS:
            g.submit(s, p, 3, 1)
        g.start(s, 2)
        for invalid in [-1, False, "250", float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                g.submit(s, "0", invalid, 3)
        g.submit(s, "0", 262.5, 3)
        self.assertNotIn("right", g.view(s, "0", 3))
        g.submit(s, "1", 262.51, 3)
        g.expire(s, 65000)
        self.assertEqual(g.view(s, "0", 65000)["right"], 250)
        self.assertEqual(list(s["scores"].values()), [3, -3, -3, -3, -3])
        g.current(s)["correct"] = 0
        with self.assertRaises(ValueError):
            g.validate(s["deck"])

    def test_comeback_tracks_last_place_per_question(self):
        deck = g.starter()
        deck["questions"] = [
            g.question("choice", "Q", comeback=enabled, points=4)
            for enabled in (True, True, False)
        ]
        s = g.session(deck, False)
        s["scores"] = dict(zip(g.PLAYERS, [0, 0, 2, 3, 4]))
        for i, eligible in enumerate((["0", "1"], ["2"], [])):
            g.start(s, i * 10)
            self.assertEqual(s["comebackSeats"], eligible)
            for p in g.PLAYERS:
                self.assertNotIn("comebackSeats", g.view(s, p, i * 10))
                g.submit(s, p, 0, i * 10 + 1)
        self.assertEqual(list(s["scores"].values()), [16, 16, 18, 15, 16])

    def test_comeback_hubris(self):
        s = self.begin("choice", comeback=True, before="bet")
        for p in g.PLAYERS:
            g.submit(s, p, 3, 1)
        g.start(s, 2)
        for p in g.PLAYERS:
            g.submit(s, p, int(p) % 2, 3)
        self.assertEqual(g.view(s, "0", 4)["delta"], 6)
        self.assertEqual(g.view(s, "1", 4)["delta"], -3)
        self.assertEqual(s["budget"]["0"], 17)
        self.assertEqual(list(s["scores"].values()), [6, -3, 6, -3, 6])

    def test_comeback_deferred_marking(self):
        s = self.begin("manual", points=2, comeback=True)
        s["deck"]["questions"].extend(
            [
                g.question("choice", "Normal"),
                g.question("choice", "Next", comeback=True),
            ]
        )
        g.submit(s, "0", "Answer", 1)
        g.expire(s, 61000)
        g.start(s, 62000)
        g.expire(s, 130000)
        with self.assertRaisesRegex(ValueError, "Mark pending"):
            g.start(s, 130001)
        g.mark(s, 0, [1])
        self.assertEqual(s["scores"]["0"], 2)
        g.start(s, 130002)
        self.assertEqual(s["comebackSeats"], g.PLAYERS[1:])

    def test_greed(self):
        for answers, zero in [
            ([1, 2, 3, 4, 5], None),
            ([1, 1, 1, 5, 5], 1),
            ([2, 2, 3, 3, 5], 3),
        ]:
            s = self.begin("greed")
            for p, n in zip(g.PLAYERS, answers):
                g.submit(s, p, n, 1)
            self.assertEqual(
                list(s["scores"].values()), [0 if a == zero else a for a in answers]
            )

    def test_configurable_greed(self):
        s = self.begin("greed", greedMax=8, greedMultiplier=2, preplay=True, prior=7)
        g.validate(s["deck"])
        with self.assertRaises(ValueError):
            g.submit(s, "0", 9, 1)
        for p, n in zip(g.PLAYERS, [6, 6, 7, 7, 8]):
            g.submit(s, p, n, 1)
        self.assertEqual(list(s["scores"].values()), [12, 12, 0, 0, 16])
        self.assertEqual(s["comparison"]["ghost"], 0)
        self.assertEqual(g.view(s, "4", 2)["bad"], 7)
        self.assertEqual(g.view(s, None, 2)["q"]["greedMax"], 8)

    def test_legacy_greed(self):
        s = self.begin("greed", high=100)
        q = g.current(s)
        del q["greedMax"], q["greedMultiplier"]
        g.validate(s["deck"])
        self.assertFalse(g.valid(q, 6, s["names"]))
        self.assertEqual(g.ordinary(q, {"0": 5}, None), {"0": 5})
        self.assertEqual(g.view(s, "0", 1)["q"]["greedMultiplier"], 1)
        for key, value in [("greedMax", 1), ("greedMultiplier", 0)]:
            q[key] = value
            with self.assertRaises(ValueError):
                g.validate(s["deck"])
            del q[key]

    def test_average_ties_and_ghost(self):
        # Mean 40, target 35, equal distances from opposite sides.
        s = self.begin("average", points=15, preplay=True, prior=35)
        for p, a in zip(g.PLAYERS, [30, 40, 20, 50, 60]):
            g.submit(s, p, a, 1)
            self.assertNotIn("target", g.view(s, None, 1))
            self.assertIn("target", g.view(s, p, 1))
        self.assertEqual(list(s["scores"].values()), [8, 8, 0, 0, 0])
        self.assertEqual(s["comparison"]["ghost"], 15)
        self.assertEqual(g.split(10, 3), 3)
        self.assertEqual(g.split(11, 3), 4)

    def test_pair_privacy(self):
        s = self.begin("pair")
        for p in g.ALL:
            g.submit(s, p, int(p) % 2, 1)
            if p != "5":
                self.assertNotIn("previous", g.view(s, p, 1))
        self.assertEqual(g.view(s, "0", 2)["previous"], 1)
        g.start(s, 2)
        for p in g.ALL:
            self.assertNotEqual(g.partner(p, 0), g.partner(p, 1))
            g.submit(s, p, 0, 3)
        self.assertEqual(list(s["scores"].values()), [3, 8, 3, 8, 3])

    def test_host_rank_counts_both_pair_rounds_for_everyone(self):
        s = self.begin("choice", preplay=True, prior=0, correct=0, points=1)
        s["deck"]["questions"].extend([
            g.question("pair", "Steal or Share"),
            g.question("ghost", "Host rank"),
        ])
        for p in g.PLAYERS:
            g.submit(s, p, 1, 1)
        for t, decisions in [(2, [1, 0, 1, 0, 0, 1]), (4, [0, 0, 1, 0, 0, 0])]:
            g.start(s, t)
            for p, decision in zip(g.ALL, decisions):
                g.submit(s, p, decision, t + 1)
        g.start(s, 6)
        # Host has 1 + 5 + 3, behind only player 2 on 10.
        self.assertEqual(s["snapshot"]["ghost"], 2)

    def test_x_rotation(self):
        s = self.begin("x", high=999, points=12)
        for i, p in enumerate(g.PLAYERS):
            self.assertEqual(s["active"], [p])
            g.submit(s, p, 100, 10)
            self.assertEqual(len(s["draws"]), 4)
            self.assertTrue(all(1 <= n <= 100 for n in s["draws"]))
            for j, other in enumerate(s["active"]):
                v = g.view(s, other, 11)
                self.assertNotIn("secret", v)
                self.assertNotIn("answers", v)
                self.assertIsNone(v["value"])
                g.submit(s, other, 95 if i == 0 and j == 0 else 106, 11)
            if i < 4:
                g.start(s, 12)
        self.assertEqual(list(s["scores"].values()), [0, 13, 13, 13, 13])
        self.assertEqual(s["phase"], "review")

    def test_timeout(self):
        s = self.begin("exact", correct=10)
        g.submit(s, "0", 10, 36000)
        g.submit(s, "1", 10, 42000, False)
        self.assertFalse(g.expire(s, 59999))
        self.assertTrue(g.expire(s, 60000))
        self.assertEqual(s["reserve"]["0"], 24000)
        self.assertEqual(s["reserve"]["1"], 0)
        self.assertEqual(list(s["scores"].values()), [5, 5, 0, 0, 0])
        s = self.begin("average", overtime=False)
        g.expire(s, 30000)
        self.assertEqual(s["reserve"]["1"], 30000)
        self.assertEqual(sum(s["scores"].values()), 0)

    def test_snapshot(self):
        s = self.begin("leader")
        s["deck"]["questions"].append(g.question("rank", "Rank"))
        for p in g.PLAYERS:
            if p == "1":
                continue
            g.submit(s, p, 2, 1)
        self.assertNotIn("leaders", g.view(s, "0", 1))
        g.expire(s, 60000)
        self.assertEqual(g.view(s, "0", 60000)["leaders"], g.PLAYERS)
        g.start(s, 61000)
        self.assertEqual(s["snapshot"]["rank"]["1"], 5)
        g.submit(s, "1", 5, 61001)
        g.expire(s, 130000)
        self.assertEqual(s["scores"]["1"], 5)
        self.assertEqual(g.view(s, "1", 130000)["place"], 5)
        self.assertNotIn("scores", g.view(s, "1", 130000))

    def test_slide(self):
        for visible in (True, False):
            s = self.begin("slide", showBoard=visible)
            self.assertIsNone(s["deadline"])
            self.assertFalse(g.expire(s, 999999))
            for p in (None, "1"):
                self.assertEqual("scores" in g.view(s, p, 1), visible)
            with self.assertRaises(ValueError):
                g.submit(s, "1", 1, 1)
            s["deck"]["questions"].append(g.question("choice", "Next"))
            g.start(s, 999999)
            self.assertNotIn("scores", g.view(s, "1", 999999))
            self.assertEqual(s["reserve"]["1"], 30000)

    def test_slide_waits_for_grading(self):
        s = self.begin("manual")
        g.submit(s, "0", "Answer", 1)
        g.expire(s, 60000)
        s["deck"]["questions"].append(g.question("slide", "Standings"))
        with self.assertRaises(ValueError):
            g.start(s, 61000)
        g.mark(s, 0, [1])
        g.start(s, 62000)
        self.assertEqual(g.view(s, None, 62000)["scores"]["0"], 1)


class Sessions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "db"
        self.open_db()

    def open_db(self):
        self.db = quiz.Store(self.path, "http://local/")
        self.addCleanup(self.db.db.close)

    def host(self, op="poll", **kw):
        return self.db.request(dict(key=quiz.HOST_KEY, op=op, **kw), True)

    def test_host_pair_and_reserves(self):
        room = self.host("create", revision=0, practice=True, only=2)["games"][0][
            "room"
        ]
        lobby = self.host(room=room)
        self.assertEqual(lobby["reserves"], dict.fromkeys(g.ALL, 30000))
        phone = dict(room=room, token=lobby["hostToken"])
        with patch("quiz.time.time_ns", return_value=0):
            first = self.host("start", room=room, turn=0)
        self.assertEqual((first["me"], first["partner"]), ("5", "4"))
        with patch("quiz.time.time_ns", return_value=33_000_000_000):
            self.host("draft", room=room, turn=1, value=0)
            self.assertEqual(self.db.request(phone)["value"], 0)
            locked = self.host("lock", room=room, turn=1, value=0)
            self.assertTrue(self.db.request(phone)["locked"])
            self.assertEqual(locked["reserves"]["5"], 27000)
            self.assertNotIn("reserves", self.db.request(phone))
            self.assertNotIn("reserves", self.db.request(dict(room=room)))
            with self.assertRaises(ValueError):
                self.db.request(dict(phone, op="lock", turn=1, value=1))
            self.host("simulate", room=room, turn=1)
            second = self.host("start", room=room, turn=1)
            self.assertEqual(second["partner"], "0")
            self.assertIn("previous", second)
            self.assertIsNone(second["value"])
            self.db.request(dict(phone, op="lock", turn=2, value=1))
            self.assertTrue(self.host(room=room)["locked"])
            self.assertEqual(self.host(room=room)["value"], 1)

    def test_private_preview(self):
        room = self.host("create", revision=0, practice=True)["games"][0]["room"]
        lobby = self.host(room=room)
        self.assertEqual(lobby["upcoming"]["q"]["kind"], "greed")
        self.assertNotIn("deadline", lobby)
        self.assertNotIn("upcoming", self.db.request(dict(room=room)))
        open_view = self.host("start", room=room, turn=0)
        review = self.host("simulate", room=room, turn=1)
        self.assertEqual(review["upcoming"], open_view["upcoming"])
        self.assertEqual(review["upcoming"]["q"]["kind"], "average")
        self.assertEqual(review["deadline"], open_view["deadline"])
        self.assertEqual(
            self.host("start", room=room, turn=1)["q"], review["upcoming"]["q"]
        )

    def test_nicknames(self):
        room = self.host("create", revision=0, practice=True)["games"][0]["room"]

        def join(seat, name):
            return self.db.request(dict(room=room, op="join", seat=seat, nickname=name))

        player = join("0", "  Elf  ")
        self.assertEqual(
            player["names"], ["Lander", "Tibe", "Siem", "Moeders", "Vaders", "Tuur"]
        )
        self.assertNotIn("upcoming", player)
        for invalid in (" ", "elf", "x" * 25):
            with self.assertRaises(ValueError):
                join("1", invalid)
        self.db.request(
            dict(
                room=room,
                op="nickname",
                token=self.host(room=room)["hostToken"],
                nickname="Santa",
            )
        )
        self.open_db()
        self.assertEqual(
            self.db.request(dict(room=room))["nicknames"], {"0": "Elf", "5": "Santa"}
        )
        self.host("release", room=room, turn=0, seat="0")
        self.assertNotIn("0", self.host(room=room)["nicknames"])

    def test_upgrade_placeholder_names(self):
        book = self.db.get("book")
        book["deck"]["names"] = ["Alex", "Bo", "Charlie", "Dani", "Eli", "Host"]
        book["deck"]["questions"][0]["prompt"] = "Custom"
        with self.db.db:
            self.db.put("book", book)
        self.open_db()
        self.assertEqual(self.host()["deck"]["names"], g.FAMILY)
        self.assertEqual(self.host()["deck"]["questions"][0]["prompt"], "Custom")

    def test_full_session(self):
        b = self.host()
        with self.assertRaises(ValueError):
            self.host("create", practice=False, revision=0)
        deck = b["deck"]
        deck["questions"][0]["prior"] = 5
        deck["questions"][1]["prior"] = 32
        self.host("save", deck=deck, revision=0)
        room = self.host("create", revision=1, practice=False)["games"][0]["room"]
        tokens = {
            p: self.db.request(dict(room=room, op="join", nickname="Elf" + p, seat=p))[
                "token"
            ]
            for p in g.PLAYERS
        }
        v = self.host(room=room)
        tokens["5"] = v["hostToken"]
        self.assertEqual(len(set(tokens.values())), 6)
        for _ in range(25):
            if v.get("mark"):
                self.assertNotIn("rows", v["mark"])
                v = self.host(
                    "mark", room=room, turn=v["turn"], grades=[2] * 5, i=v["mark"]["i"]
                )
            if v["i"] == 9 and v["phase"] == "review":
                break
            if v["phase"] != "open":
                v = self.host("start", room=room, turn=v["turn"])
            kind = v["q"]["kind"]
            answer = dict(
                greed=1,
                average=20,
                pair=1,
                choice=1,
                speaker=0,
                manual="Guess",
                x=99,
                leader=0,
                rank=1,
                ghost=1,
            )[kind]

            def lock(p):
                return self.db.request(
                    dict(
                        op="lock",
                        turn=v["turn"],
                        room=room,
                        token=tokens[p],
                        value=answer,
                    )
                )

            with concurrent.futures.ThreadPoolExecutor(6) as pool:
                for r in pool.map(lock, v["active"]):
                    self.assertTrue(r["locked"])
                    for name in (
                        "scores",
                        "comparison",
                        "snapshot",
                        "tokens",
                        "answers",
                        "deck",
                        "mark",
                    ):
                        self.assertNotIn(name, r)
            with self.assertRaises(ValueError):
                lock(v["active"][0])
            v = self.host(room=room)
        self.assertEqual(v["i"], 9)
        self.assertEqual(v["turn"], 20)
        self.open_db()
        reconnect = self.db.request(dict(room=room, token=tokens["3"]))
        self.assertEqual(reconnect["value"], 1)
        self.assertNotIn("scores", reconnect)
        self.host("reveal", room=room, turn=v["turn"])
        self.assertEqual(self.db.request(dict(room=room))["scores"], v["scores"])

    def test_practice_and_access(self):
        room = self.host("create", revision=0, only=0, practice=True)["games"][0][
            "room"
        ]
        with self.assertRaises(ValueError):
            self.db.request(dict(room=room, op="start", turn=0, key=quiz.HOST_KEY))
        v = self.host("start", room=room, turn=0)
        self.assertEqual(v["total"], 1)
        self.host("simulate", room=room, turn=1)
        self.assertEqual(self.host(room=room)["phase"], "review")
        self.assertEqual(self.host()["deck"], g.starter())

    def test_deadline_and_drafts(self):
        room = self.host("create", revision=0, only=1, practice=True)["games"][0][
            "room"
        ]
        token = self.db.request(dict(room=room, op="join", nickname="Elf", seat="0"))[
            "token"
        ]
        with patch("quiz.time.time_ns", return_value=0):
            self.host("start", room=room, turn=0)
            self.db.request(dict(room=room, op="draft", token=token, turn=1, value=50))
        with patch("quiz.time.time_ns", return_value=60_000_000_000):
            with self.assertRaises(ValueError):
                self.db.request(
                    dict(room=room, op="lock", token=token, turn=1, value=20)
                )
            self.assertEqual(self.db.request(dict(room=room, token=token))["value"], 50)


class HTTP(unittest.TestCase):
    def test_handler(self):
        class FakeSocket:
            def __init__(self, body):
                self.body = io.BytesIO(body)
                self.output = bytearray()

            def makefile(self, *args):
                return self.body

            def sendall(self, data):
                self.output.extend(data)

        class Server:
            store = quiz.Store(":memory:", "http://local/")

        self.addCleanup(Server.store.db.close)
        for url in ("/?room=abc", "/app.js", "/style.css", "/qr.js"):
            sock = FakeSocket(f"GET {url} HTTP/1.0\r\n\r\n".encode())
            quiz.Handler(sock, ("127.0.0.1", 1), Server)
            self.assertIn(b"200 OK", sock.output)
        body = json.dumps(dict(key=quiz.HOST_KEY)).encode()
        sock = FakeSocket(
            f"POST /api HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n".encode()
            + body
        )
        quiz.Handler(sock, ("127.0.0.1", 1), Server)
        self.assertEqual(
            json.loads(sock.output.split(b"\r\n\r\n")[1])["deck"], g.starter()
        )
