"""V2.12 replay contract, checked without starting the generation engine."""

from copy import deepcopy
import json
import math
import unittest
from unittest.mock import patch

from scripts import user_state as state


REPLACED = "1b63048120df308e00aa54"
KEPT = "484408d83c73c33b03d320"
SILENT = "4720b25f8f5d4dd1e16c79"
RATING = "043aa73ffb6a9f7228cd85"
UNKNOWN = "b7cb569b0ab6c1d8926fcf"
CONTENT = {"actor", "director", "plot", "runtime"}
NUMBERS = {"long", "recent", "other", "fit", "adjustment", "score", "cutoff", "margin"}
FLAGS = {"veto", "eligible", "accepted"}


def process(key, through=None):
    return state.replay_state(key, through=through)["comparison"]["process"]


class DecisionProcess(unittest.TestCase):
    def check_score(self, row, heard):
        # No free text, raw parameters or condition labels, including in silent cases.
        self.assertEqual(set(row), NUMBERS | FLAGS | {"level"})
        for key in NUMBERS:
            self.assertIn(type(row[key]), (int, float))
            self.assertTrue(math.isfinite(row[key]))
        for key in FLAGS:
            self.assertIs(type(row[key]), bool)
        self.assertIs(type(row["level"]), int)
        self.assertEqual(row["level"], min(2, len(heard & CONTENT)))
        self.assertAlmostEqual(row["fit"], row["long"] + row["recent"] + row["other"],
                               delta=2e-6)
        # V212 rounds fit in thousandths before applying the condition term.
        self.assertIn(row["adjustment"], (0, -.09, -.75))
        self.assertAlmostEqual(row["score"], row["fit"] + row["adjustment"], delta=.000501)
        self.assertAlmostEqual(row["margin"], row["score"] - row["cutoff"], places=6)
        self.assertEqual(row["accepted"], row["eligible"] and row["margin"] >= 0)
        if row["veto"]:
            self.assertFalse(row["eligible"])

    def check_inquiry(self, inquiry, before, heard, question):
        self.assertEqual(set(inquiry), {"gate", "values", "override", "field"})
        gate, values = inquiry["gate"], inquiry["values"]
        self.assertIs(type(inquiry["override"]), bool)
        self.assertEqual(inquiry["field"], question and question["field"])
        self.assertIn(inquiry["field"], CONTENT | {"rating", None})
        if gate in ("veto", "budget", "sufficient"):
            self.assertIsNone(question)
            self.assertFalse(inquiry["override"])
            self.assertEqual(values, {})
            if gate == "veto":
                self.assertTrue(before["veto"])
            if gate == "sufficient":
                self.assertTrue(before["accepted"])
                self.assertGreaterEqual(before["margin"], .2)
            return
        self.assertFalse(before["veto"])
        expected = ("below" if not before["accepted"] else
                    "close" if before["margin"] < .2 else "sample")
        self.assertEqual(gate, expected)
        self.assertEqual(set(values), CONTENT - heard)
        for number in values.values():
            self.assertIn(type(number), (int, float))
            self.assertTrue(math.isfinite(number))
        # In controlled dialogues no offer is delegated to another beneficiary.
        if inquiry["override"]:
            self.assertEqual(inquiry["field"], "rating")
        elif max(values.values(), default=0) > 0:
            self.assertAlmostEqual(values[inquiry["field"]], max(values.values()), places=6)
        else:
            self.assertIsNone(inquiry["field"])

    def check_dialogue(self, label):
        data = state.replay_state(label["dialogue_id"])
        rows = data["comparison"]["process"]
        choices = [e for e in data["events"] if e["type"] == "choice"]
        questions = {e["offer"]: e for e in data["events"] if e["type"] == "question"}
        answers = {e["offer"]: e for e in data["events"] if e["type"] == "answer"}
        offers = [(index, o) for index, o in enumerate(label["offers"], 1)
                  if o["outcome"] != "reconsidered"]
        self.assertEqual(len(rows), len(offers))
        self.assertEqual(len(rows), len(choices))
        for row, (index, offer), event in zip(rows, offers, choices, strict=True):
            self.assertEqual(set(row) - {"after"}, {"offer", "index", "turn", "before", "inquiry"})
            start = offer["turn"]
            self.assertEqual((row["index"], row["offer"], event["offer"]), (index, start, start))
            question = questions.get(start)
            self.assertEqual(row["turn"], question["turn"] if question else event["turn"])
            self.assertEqual(event["turn"], row["turn"] + (2 if question else 0))
            heard = {k for u in data["updates"] if u["offer"] == start and u["turn"] < row["turn"]
                     for k in u["facts"]}
            before, after = row["before"], row.get("after")
            self.check_score(before, heard)
            self.check_inquiry(row["inquiry"], before, heard, question)
            if question:
                self.assertEqual(answers[start]["turn"], row["turn"] + 1)
                self.check_score(after, set(event["heard"]))
                self.assertEqual(event["flipped"], before["accepted"] != after["accepted"])
                if not answers[start]["known"]:
                    self.assertEqual(after, before)
            else:
                self.assertIsNone(after)
            last = after or before
            self.assertEqual(last["accepted"], offer["outcome"] == "ACCEPT")
            for key in ("margin", "accepted", "veto"):
                self.assertEqual(last[key], event[key])

    def test_all_controlled_decisions_match_labels_and_events(self):
        cases = decisions = skipped = 0
        with (state.RUN / "labels/context_index.jsonl").open("rb") as source:
            for label in map(json.loads, source):
                if label["source"] != "controlled":
                    continue
                cases += 1
                for offer in label["offers"]:
                    skipped += offer["outcome"] == "reconsidered"
                    decisions += offer["outcome"] != "reconsidered"
                with self.subTest(dialogue_id=label["dialogue_id"]):
                    self.check_dialogue(label)
        self.assertEqual((cases, decisions, skipped), (3600, 7021, 262))

    def test_repair_rewind_and_answer_visibility(self):
        # Keep the original step number even after the first offer is superseded.
        [replacement] = process(REPLACED)
        self.assertEqual((replacement["offer"], replacement["index"], replacement["turn"]), (6, 2, 7))
        self.assertEqual(replacement["inquiry"]["field"], "director")
        self.assertEqual(replacement["after"]["margin"], .016)
        for turn in (9, 6, 7, 8, 4, 9, 7):
            rows = process(REPLACED, turn)
            if turn < 7:
                self.assertEqual(rows, [])
            else:
                [row] = rows
                self.assertEqual(row["before"], replacement["before"])
                self.assertEqual(row["inquiry"], replacement["inquiry"])
                self.assertEqual(row.get("after"), replacement["after"] if turn == 9 else None)
        self.assertEqual(process(KEPT, 6), [])
        [kept] = process(KEPT, 7)
        self.assertEqual((kept["offer"], kept["index"], kept["turn"]), (4, 1, 7))
        self.assertIsNone(kept.get("after"))
        self.assertEqual(kept["before"]["margin"], .375)

    def test_rating_override_flips_choice_but_not_taste_channels(self):
        [row] = process(RATING)
        self.assertEqual(row["turn"], 5)
        self.assertTrue(row["inquiry"]["override"])
        self.assertEqual(row["inquiry"]["field"], "rating")
        self.assertIsNone(process(RATING, 6)[0].get("after"))
        a, b = row["before"], row["after"]
        self.assertFalse(a["accepted"])
        self.assertTrue(b["accepted"])
        self.assertEqual(b["margin"], .06)
        self.assertGreater(b["other"], a["other"])
        for key in ("long", "recent", "level", "cutoff", "adjustment"):
            self.assertEqual(a[key], b[key])

    def test_unknown_answer_and_private_veto(self):
        first = process(UNKNOWN)[0]
        self.assertEqual(first["inquiry"]["field"], "actor")
        self.assertEqual(first["before"], first["after"])
        second = process(SILENT, 9)[1]
        self.assertEqual(second["before"]["margin"], .073)
        self.assertTrue(second["before"]["veto"])
        self.assertFalse(second["before"]["accepted"])
        self.assertNotIn("duration", json.dumps(process(SILENT)))

    def test_missing_or_malformed_cache_preserves_events(self):
        original = state.replay_state(RATING)
        cache = state.preference_features
        dirty = deepcopy(original["comparison"])
        dirty["process"][0]["inquiry"]["values"]["PRIVATE"] = 1
        for records in ({}, {RATING: dirty}):
            with patch.object(cache, "_cache", return_value=records):
                data = state.replay_state(RATING)
                self.assertEqual(data["events"], original["events"])
                self.assertEqual(data["updates"], original["updates"])
                self.assertNotIn("PRIVATE", json.dumps(data))
                if not records:
                    self.assertIsNone(data["comparison"])

    def test_projection_filters_unexpected_fields_and_future_decisions(self):
        clean = state.replay_state(RATING)["comparison"]
        copy = deepcopy(clean)
        row = copy["process"][0]
        for node in (copy, row, row["inquiry"], row["before"], row["after"]):
            node["PRIVATE"] = "NEVER RETURN"
        with patch.object(state.preference_features, "_cache", return_value={RATING: copy}):
            self.assertEqual(state.replay_state(RATING)["comparison"], clean)
            row["after"]["score"] = float("nan")
            self.assertNotIn("after", process(RATING, 6)[0])
            self.assertIsNone(state.replay_state(RATING, through=7)["comparison"])
            row["turn"] -= 1
            self.assertIsNone(state.replay_state(RATING, through=4)["comparison"])


if __name__ == "__main__":
    unittest.main()
