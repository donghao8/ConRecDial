"""Local user-state integration tests. Use python -B -m unittest tests.test_user_state."""

import json
import math
import unittest
from unittest.mock import patch

from scripts import live, user_state as state


VISIT = live.DEFAULT_BASE
KEEP = "484408d83c73c33b03d320"
SILENT = "4720b25f8f5d4dd1e16c79"
HOTEL = "015ad4b83a28fabd7515dc"
LATE_GENRE = "4de56c7b5688ece6a0ad00"
LATE_DURATION = "3d23d78330c01427bcfc93"


class UserState(unittest.TestCase):
    def test_cutoff_and_aggregate(self):
        data = state.replay_state(VISIT)
        self.assertTrue(data["available"])
        h = data["history"]
        self.assertEqual((h["count"], h["high"], h["eligible"]), (37, 35, 28))
        self.assertEqual(h["recent"], dict(count=5, high=5, mean=4.8))
        self.assertEqual(h["genres"][0], dict(name="Drama", count=17, high=17,
                                             recent=0, recent_high=0))
        self.assertEqual(data["preferences"]["ask"], ["director", "runtime"])
        self.assertAlmostEqual(data["preferences"]["like_rate"], .87464, places=5)
        # The two conditions and the baseline use one shared history.
        for key in ("592eb1f871c85babc5de41", "e77be166e63aa5c2a1ddb5"):
            other = state.replay_state(key)
            self.assertEqual(other["history"], h)
            self.assertEqual(other["preferences"], data["preferences"])
        uid, seq, cutoff, *_ = state._traces()[VISIT]
        with self.assertRaises(ValueError):
            state._profile(uid, seq, cutoff - 1)

    def test_only_visible_events(self):
        expected = [(6, "replace"), (7, "question"), (8, "answer"), (9, "choice")]
        for turn in range(10):
            events = state.replay_state(VISIT, through=turn)["events"]
            self.assertEqual([(e["turn"], e["type"]) for e in events],
                             [pair for pair in expected if pair[0] <= turn])
        self.assertNotIn("flipped", events[1])
        self.assertNotIn("known", events[1])
        self.assertNotIn("accepted", events[2])
        self.assertEqual((events[-1]["margin"], events[-1]["accepted"]), (0.016, True))
        self.assertEqual([(e["turn"], e["type"]) for e in state.replay_state(KEEP)["events"]],
                         [(6, "keep"), (7, "choice")])

    def test_veto_can_override_positive_margin(self):
        choices = [e for e in state.replay_state(SILENT)["events"] if e["type"] == "choice"]
        self.assertEqual([e["turn"] for e in choices], [7, 9, 11])
        self.assertTrue(choices[1]["veto"])
        self.assertGreater(choices[1]["margin"], 0)
        self.assertFalse(choices[1]["accepted"])

    def test_an_answer_becomes_visible_only_when_spoken(self):
        offer = dict(turn=4, offer=4, facts={"genre": "Comedy", "runtime": 95}, signal=2)
        reply = dict(turn=6, offer=4, facts={"director": ["Paul Thomas Anderson"]})
        for step in [7, 3, 4, 5, 6, 1, 5]:
            got = state.replay_state(HOTEL, through=step)["updates"]
            self.assertEqual(got, [r for r in (offer, reply) if r["turn"] <= step])

    def test_repair_preserves_or_changes_the_current_offer(self):
        kept = state.replay_state(KEEP)["updates"]
        self.assertEqual(kept[0]["facts"]["runtime"], 105)
        self.assertNotIn("signal", kept[0])
        self.assertEqual(kept[1], dict(turn=6, offer=4, facts={"runtime": 105}, signal=2))
        late = state.replay_state(LATE_DURATION)["updates"]
        self.assertNotIn("runtime", late[0]["facts"])
        self.assertEqual(late[1], dict(turn=6, offer=4, facts={"runtime": 88}, signal=2))
        self.assertEqual(late[2]["turn"], 8)
        self.assertEqual(late[2]["offer"], 4)
        self.assertEqual(late[2]["facts"]["actor"], ["Jodie Whittaker", "John Boyega"])
        genre = state.replay_state(LATE_GENRE)["updates"]
        self.assertEqual(genre[0]["facts"]["genre"], "Comedy")
        self.assertEqual(genre[1], dict(turn=6, offer=4, facts={"genre": "Drama"}, signal=2))
        self.assertEqual(len(genre), 2)  # Unknown rating response adds no fact.
        replaced = state.replay_state(VISIT)["updates"]
        self.assertEqual([(x["turn"], x["offer"]) for x in replaced], [(4, 4), (6, 6), (8, 6)])
        self.assertIs(replaced[0]["facts"]["plot"], True)
        self.assertNotIn("signal", replaced[0])
        self.assertEqual(replaced[1]["signal"], 2)
        self.assertNotIn("signal", replaced[2])
        self.assertFalse(any("signal" in x for x in state.replay_state(SILENT)["updates"]))

    def test_all_controlled_records(self):
        count = 0
        for split in ("test", "dev", "train"):
            with (state.RUN / f"public/controlled/{split}.jsonl").open("rb") as f:
                for doc in map(json.loads, f):
                    data = state.replay_state(doc["dialogue_id"])
                    self.assertTrue(data["available"])
                    self.assertTrue(30 <= data["history"]["count"] <= 39)
                    self.assertEqual(len(data["preferences"]["ask"]), 2)
                    turns = doc["turns"]
                    events = data["events"]
                    self.assertEqual(events[-1]["turn"], len(turns))
                    self.assertEqual(events[-1]["type"], "choice")
                    for event in events:
                        speaker = turns[event["turn"] - 1]["role"]
                        self.assertEqual(event["type"] in ("question", "choice"), speaker == "user")
                    updates = data["updates"]
                    self.assertTrue(updates)
                    comparison = data["comparison"]
                    self.assertIsNotNone(comparison)
                    self.assertEqual([(v["offer"], v["turn"]) for v in comparison["offers"]],
                                     [(u["offer"], u["turn"]) for u in updates])
                    names = {g["name"] for g in data["history"]["genres"]}
                    for g in comparison["genres"]:
                        self.assertIn(g["name"], names)
                        self.assertGreater(g["support"], 0)
                    for snapshot, delta in zip(comparison["offers"], updates, strict=True):
                        if delta["turn"] == delta["offer"]:
                            heard = {"title"}
                        heard.update(set(delta["facts"]) - {"rating"})
                        self.assertEqual({r["name"] for r in snapshot["rows"]}, heard)
                        for r in snapshot["rows"]:
                            self.assertEqual(set(r), {"name", "long", "recent", "support"})
                            if not r["support"]:
                                self.assertEqual((r["long"], r["recent"]), (0, 0))
                    self.assertEqual([u["turn"] for u in updates], sorted({u["turn"] for u in updates}))
                    for update in updates:
                        turn = turns[update["turn"]-1]
                        self.assertEqual(turn["role"], "recommender")
                        self.assertLessEqual(update["offer"], update["turn"])
                        facts = update["facts"]
                        self.assertLessEqual(set(facts), {"actor", "director", "plot", "genre", "runtime", "rating"})
                        if "plot" in facts:
                            self.assertIs(facts["plot"], True)
                        if "runtime" in facts:
                            self.assertIn(f'{facts["runtime"]} minutes', turn["text"])
                        if "rating" in facts:
                            self.assertIn(facts["rating"], ("H", "L"))
                        for field in ("actor", "director"):
                            for name in facts.get(field, []):
                                self.assertIn(name, turn["text"])
                    for choice in (e for e in events if e["type"] == "choice"):
                        known = {field for u in updates if u["offer"] == choice["offer"]
                                 and u["turn"] < choice["turn"] for field in u["facts"]}
                        self.assertEqual(known, set(choice["heard"]) - {"title"})
                    count += 1
        self.assertEqual(count, 3600)

    def test_local_data_optional(self):
        with patch.object(state, "_traces", side_effect=FileNotFoundError()):
            self.assertEqual(state.replay_state(VISIT),
                             dict(available=False, history=None, preferences=None, events=[],
                                  updates=[], comparison=None))
        with patch.object(state, "_profile", side_effect=ImportError()):
            reduced = state.replay_state(VISIT)
            self.assertFalse(reduced["available"])
            self.assertIsNone(reduced["history"])
            self.assertIsNone(reduced["comparison"])
            self.assertTrue(reduced["events"])
            self.assertTrue(reduced["updates"])
        self.assertFalse(state.replay_state("../not-an-id")["available"])

    def test_missing_or_incompatible_cache_does_not_hide_events(self):
        features = state.preference_features
        path = features.CACHE
        with patch.object(features, "CACHE", path.with_name("does-not-exist.gz")):
            reduced = state.replay_state(HOTEL)
            self.assertTrue(reduced["available"])
            self.assertIsNone(reduced["comparison"])
            self.assertTrue(reduced["updates"])
        with patch.object(features, "SCHEMA", -1):
            self.assertEqual(features._cache.__wrapped__(path, None), {})
        with patch.object(features, "source_signature", return_value="other version"):
            self.assertEqual(features._cache.__wrapped__(path, None), {})
        # An empty set of positive-weight genres is a valid model output.
        empty = state.replay_state("2385a1e4b7ef7062b31ec7")["comparison"]
        self.assertEqual(empty["genres"], [])
        self.assertTrue(empty["offers"])

    def test_comparison_rewind_and_repair(self):
        for turn in (6, 5, 4, 3, 7):
            snapshots = state.replay_state(HOTEL, through=turn)["comparison"]["offers"]
            self.assertEqual([s["turn"] for s in snapshots], [t for t in (4, 6) if t <= turn])
            if snapshots:
                last = {x["name"]: x for x in snapshots[-1]["rows"]}
                self.assertEqual("director" in last, turn >= 6)
                self.assertLess(last["runtime"]["long"], 0)
                self.assertGreater(last["runtime"]["recent"], 0)
        genre = state.replay_state(LATE_GENRE)["comparison"]
        references = {g["name"]: g for g in genre["genres"]}
        for snap, name in zip(genre["offers"], ("Comedy", "Drama"), strict=True):
            self.assertEqual(snap["offer"], 4)
            self.assertEqual(next(x for x in snap["rows"] if x["name"] == "genre"),
                             references[name] | {"name": "genre"})
        replaced = state.replay_state(VISIT)["comparison"]["offers"]
        self.assertIn("plot", {x["name"] for x in replaced[0]["rows"]})
        self.assertNotIn("plot", {x["name"] for x in replaced[1]["rows"]})

    def test_real_model_recent_decay_only_in_numerator(self):
        _, _, user, _ = live._runtime()
        basis = live._history_index()[HOTEL]
        person = user.profile(basis.user, basis.seq)
        expected = state.replay_state(HOTEL)["comparison"]["genres"]
        for row in expected:
            ix = [i for i, tags in enumerate(person.g) if row["name"] in tags]
            support = sum(person.weight[i] for i in ix)
            # The 'stars' channel is already centered and role-weighted.
            stars = person.channels[1][0]
            total = sum(stars[i] for i in ix)
            recent = sum(stars[i] * math.exp((i - person.m + 1)/8) for i in ix)
            self.assertAlmostEqual(row["support"], support, places=8)
            self.assertAlmostEqual(row["long"], total / (2+support), places=8)
            self.assertAlmostEqual(row["recent"], recent / (2+support), places=8)

    def test_contributions_use_only_the_displayed_non_rating_columns(self):
        _, _, user, _ = live._runtime()
        from V211.UserSim import taste

        # Reconstruct the displayed contributions from the already projected
        # attribute rows, independently of decision_process._snapshot.
        for key in (HOTEL, VISIT, SILENT, "043aa73ffb6a9f7228cd85"):
            basis = live._history_index()[key]
            weights = user.profile(basis.user, basis.seq).model["personal"]
            data = state.replay_state(key)["comparison"]
            for action in data["process"]:
                for phase, offset in (("before", 0), ("after", 2)):
                    if phase not in action:
                        continue
                    rows = next(v["rows"] for v in reversed(data["offers"])
                                if v["offer"] == action["offer"]
                                and v["turn"] < action["turn"] + offset)
                    for metric, channel in (("long", "stars"), ("recent", "recent")):
                        expected = 0.
                        for row in rows:
                            slot = taste.SLOTS.index(row["name"])
                            col = taste.BASE + len(taste.CHANNELS) * slot + taste.CHANNELS.index(channel)
                            expected += row[metric] * weights[col]
                        self.assertAlmostEqual(action[phase][metric], expected, delta=1e-7)

    def test_no_raw_fields_or_free_text(self):
        raw = dict(offers=[dict(
            turn=2, questions=[], heard={"title": "PRIVATE_TITLE", "plot": "PRIVATE_TEXT"},
            reason="PRIVATE_REASON", outcome="ACCEPT",
            choice=dict(accept=True, utility=164, threshold=10, veto=False,
                        public_only=False, rating_flip=False),
        )], turn=1)
        events = state._events(raw)
        self.assertNotIn("PRIVATE", json.dumps(events))
        self.assertEqual(events[0]["heard"], ["title", "plot"])
        self.assertIsNone(events[0]["reason"])
        source = dict(title="PRIVATE_TITLE", plot="PRIVATE_TEXT", actor=["PRIVATE_NAME"],
                      runtime=95, secret="SECRET")
        self.assertEqual(state._spoken("The listing says 95 minutes.", source), {"runtime": 95})
        serialized = json.dumps(state.replay_state(VISIT), allow_nan=False)
        for field in ("movie_id", "uid", "seq", "cut", "task_id", "parent_asin", "seed",
                      "utility", "threshold", "rid", "mid", "text", "rating", "review"):
            self.assertNotIn(f'"{field}":', serialized)

    def test_live_and_replay_agree(self):
        for key, scene, cap in ((VISIT, "visit", 90), (KEEP, "date", 120)):
            result = live.generate(dict(base_id=key, scene=scene, value=cap), lambda *_: None)
            self.assertEqual(result["user_state"], state.replay_state(key))
            self.assertTrue(all(set(t) == {"role", "text"} for t in result["turns"]))


if __name__ == "__main__":
    unittest.main()
