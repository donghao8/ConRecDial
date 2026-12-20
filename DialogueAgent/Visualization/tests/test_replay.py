"""Integration checks against the public V2.12 release, with no model calls."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import unittest

from scripts.replay import Replay


SWITCH = "1b63048120df308e00aa54"
RETAIN = "484408d83c73c33b03d320"
SILENT = "4720b25f8f5d4dd1e16c79"


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.replay = Replay()
        cls.cases = cls.replay.list_cases()
        # Simulate simultaneous HTTP requests on a cold candidate cache.
        with ThreadPoolExecutor(max_workers=3) as pool:
            cls.switch, cls.retain, cls.silent = pool.map(
                cls.replay.detail, (SWITCH, RETAIN, SILENT)
            )

    def test_switch_after_disclosure(self):
        d = self.switch
        self.assertEqual((d["id"], d["scene"], d["value"]), (SWITCH, "visit", 90))
        self.assertEqual((d["disclosure"], d["count"], d["outcome"]), (5, 9, "accepted"))
        self.assertEqual([o["outcome"] for o in d["offers"]], ["reconsidered", "ACCEPT"])
        first, second = d["decisions"]
        self.assertEqual((first["turn"], second["turn"]), (4, 6))
        self.assertNotIn("masked", first)
        self.assertEqual(first["actual"]["id"], second["masked"]["id"])
        minutes = {movie["id"]: movie["runtime"] for movie in d["candidates"]}
        self.assertEqual(minutes[first["actual"]["id"]], 118)
        self.assertEqual(minutes[second["actual"]["id"]], 59)
        fit = Counter(None if n is None else n <= 90 for n in minutes.values())
        self.assertEqual(fit, {True: 32, False: 66, None: 2})

    def test_retain_when_already_within_limit(self):
        d = self.retain
        self.assertEqual((d["value"], d["disclosure"]), (120, 5))
        self.assertEqual(len(d["offers"]), 1)
        first, second = d["decisions"]
        self.assertEqual((first["turn"], second["turn"]), (4, 6))
        self.assertEqual(first["actual"]["id"], second["actual"]["id"])
        self.assertEqual(second["actual"]["id"], second["masked"]["id"])
        self.assertIn("105", d["turns"][5]["text"])

    def test_no_masked_decision_before_disclosure(self):
        d = self.silent
        self.assertEqual((d["value"], d["release"], d["disclosure"]), (90, "silent", None))
        self.assertEqual([x["turn"] for x in d["decisions"]], [4, 8, 10])
        self.assertTrue(all("masked" not in x for x in d["decisions"]))
        self.assertEqual((d["outcome"], d["count"]), ("declined", 11))

    def test_expansion_and_unknown_branch(self):
        d = self.replay.detail("df6a7762fc788adfef08b9")
        last = d["decisions"][-1]
        self.assertEqual((last["turn"], last["actual"]["extra"]), (10, 100))
        self.assertEqual(last["fixed"]["status"], "unknown")
        self.assertIsNone(last["fixed"]["id"])
        extras = [m["id"] for m in d["candidates"] if m["position"] is None]
        self.assertEqual(extras, [last["actual"]["id"]])

    def test_invalid_id_and_isolated_results(self):
        with self.assertRaises(KeyError):
            self.replay.detail("../not-a-dialogue")
        d = self.replay.detail(SWITCH)
        d["turns"][0]["text"] = "changed"
        d["decisions"].clear()
        self.assertEqual(self.replay.detail(SWITCH), self.switch)

    def test_all_controlled_joins(self):
        self.assertEqual(len(self.cases), 3600)
        self.assertEqual(Counter(c["split"] for c in self.cases),
                         {"test": 720, "dev": 720, "train": 2160})
        groups = defaultdict(list)
        for summary in self.cases:
            key = summary["id"]
            groups[summary["pair_id"]].append(summary)
            d = self.replay.detail(key)
            self.assertEqual({k: d[k] for k in summary}, summary)
            self.assertEqual(len(d["turns"]), d["count"])
            self.assertTrue(all(set(t) == {"role", "text"} for t in d["turns"]))
            pool = {m["id"] for m in d["candidates"]}
            self.assertEqual(len(pool), len(d["candidates"]), key)
            self.assertEqual({m["position"] for m in d["candidates"] if m["position"]},
                             set(range(1, 101)), key)
            self.assertEqual(d["decisions_from_offers"], d["slot"] == "none")
            by_turn = {choice["turn"]: choice for choice in d["decisions"]}
            for offer in d["offers"]:
                self.assertEqual(by_turn[offer["turn"]]["actual"]["id"], offer["id"], key)
            for turn, decision in by_turn.items():
                self.assertEqual(d["turns"][turn - 1]["role"], "recommender", key)
                eligible = d["disclosure"] is not None and turn > d["disclosure"]
                self.assertEqual("masked" in decision, eligible, key)
                for mode, choice in decision.items():
                    if mode != "turn" and choice["id"] is not None:
                        self.assertIn(choice["id"], pool, key)
        self.assertEqual(len(groups), 1200)
        for trio in groups.values():
            self.assertEqual(len(trio), 3)
            self.assertEqual(len({x["split"] for x in trio}), 1)
            self.assertEqual(len({x["scene"] for x in trio}), 1)
            self.assertEqual(len({x["slot"] for x in trio}), 3)
            self.assertIn("none", {x["slot"] for x in trio})


if __name__ == "__main__":
    unittest.main()
