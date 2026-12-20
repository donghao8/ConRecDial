"""Integration checks for the frozen local V2.12 inputs. Run with python -B -m unittest tests.test_live."""

import json
import unittest

from scripts import live


class LocalGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (live.RUN / "public/controlled/test.jsonl").open(encoding="utf8") as f:
            cls.archive = {r["dialogue_id"]: r["turns"] for r in map(json.loads, f)}

    def run_case(self, **params):
        stages = []
        data = live.generate(params, lambda i, msg: stages.append(i))
        self.assertEqual(stages, [1, 2, 3, 4])
        self.assertNotIn(data["id"], self.archive)
        self.assertIsNone(data["pair_id"])
        self.assertEqual(data["count"], len(data["turns"]))
        self.assertTrue(all(set(t) == {"role", "text"} for t in data["turns"]))
        encoded = json.dumps(data, allow_nan=False)
        for field in ("movie_id", "uid", "seed", "task_id", "parent_asin", "utility", "threshold"):
            self.assertNotIn(f'"{field}":', encoded)
        ids = {x["id"] for x in data["candidates"]}
        self.assertEqual(len(ids), len(data["candidates"]))
        self.assertTrue(all(x["id"] in ids for x in data["offers"]))
        for d in data["decisions"]:
            for key, action in d.items():
                if key != "turn" and action["id"] is not None:
                    self.assertIn(action["id"], ids)
        return data

    def test_minutes_change_only_after_disclosure(self):
        short = self.run_case(value=90)
        long = self.run_case(value=120)
        self.assertEqual(short["turns"], self.archive[live.DEFAULT_BASE])
        self.assertEqual(short["turns"][:4], long["turns"][:4])
        self.assertNotEqual(short["id"], long["id"])
        for data, minutes in ((short, 59), (long, 118)):
            self.assertEqual(data["disclosure"], 5)
            self.assertEqual(data["outcome"], "accepted")
            self.assertEqual([x["turn"] for x in data["decisions"]], [4, 6])
            before, after = data["decisions"]
            self.assertNotIn("masked", before)
            self.assertEqual(before["actual"]["id"], after["masked"]["id"])
            times = {c["id"]: c["runtime"] for c in data["candidates"]}
            self.assertEqual(times[before["actual"]["id"]], 118)
            self.assertEqual(times[after["actual"]["id"]], minutes)

    def test_silent_and_background(self):
        for base, scene, slot in (("4720b25f8f5d4dd1e16c79", "holiday", "duration"),
                                  ("e77be166e63aa5c2a1ddb5", "visit", "none")):
            data = self.run_case(base_id=base, scene=scene, slot=slot, release="silent")
            self.assertEqual(data["turns"], self.archive[base])
            self.assertIsNone(data["disclosure"])
            self.assertTrue(all(set(x) == {"turn", "actual"} for x in data["decisions"]))
            self.assertEqual(data["release"], "none" if slot == "none" else "silent")

    def test_extended_candidates(self):
        base = "b7cb569b0ab6c1d8926fcf"
        data = self.run_case(base_id=base, scene="family", slot="mood", release="opening")
        self.assertEqual(data["turns"], self.archive[base])
        self.assertEqual(data["disclosure"], 1)
        self.assertEqual(data["outcome"], "declined")
        extra = [c["title"] for c in data["candidates"] if c["position"] is None]
        self.assertCountEqual(extra, ["Spooky House", "Frankenweenie"])

    def test_all_condition_values(self):
        for slot, choices in live.VALUES.items():
            for value in choices:
                with self.subTest(slot=slot, value=value):
                    data = self.run_case(slot=slot, value=value, release="ask")
                    self.assertEqual(data["disclosure"], 3)
                    self.assertIn("masked", data["decisions"][0])

    def test_invalid_choices(self):
        for params in ({"scene": "INVALID"}, {"value": 100}, {"slot": "invalid"},
                       {"base_id": "../V212"}, {"slot": "audio", "value": "French"}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                live.generate(params, lambda *_: None)


if __name__ == "__main__":
    unittest.main()
