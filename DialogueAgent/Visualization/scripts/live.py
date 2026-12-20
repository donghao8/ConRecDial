"""Run a single controlled V2.12 dialogue inside the local, serial worker.

The batch runner writes to the experiment directories and may invoke evaluators.
This adapter only reads the frozen inputs, invokes the original play() function,
and returns an allowlist of public fields. No experiment IDs leave this module.
"""

from contextlib import redirect_stdout
from dataclasses import dataclass
from functools import lru_cache
from io import StringIO
import secrets
import sys

from . import ROOT, RUN

DEFAULT_BASE = "1b63048120df308e00aa54"
SCENES = ("rail", "visit", "family", "club", "shift", "holiday", "hotel", "date")
VALUES = {
    "duration": (90, 120),
    "audio": ("English",),
    "subtitles": ("English",),
    "format": ("DVD",),
    "genre": ("Comedy", "Drama", "Action", "Thriller", "Documentary", "Adventure"),
    "mood": ("light",),
}
RELEASES = ("opening", "ask", "repair", "silent")


def _options(params):
    if not isinstance(params, dict):
        raise ValueError("Invalid simulation settings.")
    base = params.get("base_id", DEFAULT_BASE)
    scene, slot = params.get("scene", "visit"), params.get("slot", "duration")
    if not isinstance(base, str) or scene not in SCENES:
        raise ValueError("Invalid viewing history or scenario.")
    if slot == "none":
        return base, scene, slot, None, "none"
    if not isinstance(slot, str) or slot not in VALUES:
        raise ValueError("Unsupported condition type.")
    release = params.get("release", "repair")
    value = params.get("value", VALUES[slot][0])
    if slot == "duration" and value in ("90", "120"):
        value = int(value)
    if release not in RELEASES or value not in VALUES[slot]:
        raise ValueError("Invalid condition value or disclosure timing.")
    return base, scene, slot, value, release


@dataclass(frozen=True)
class _History:
    key: str
    user: str
    seq: int
    split: str
    seed: str
    previous: tuple


@lru_cache(maxsize=1)
def _history_index():
    """Link anonymous controlled IDs to their pre-task state, never to a target.

    Each task starts with H0. The original loop carries the preceding task's
    exposure into all its variants, replacing H0 with P when P is present.
    Snapshot this state BEFORE processing the current task's own H0.
    """
    import orjson

    restricted = RUN / "restricted"
    with (restricted / "allocation.jsonl").open("rb") as rows:
        jobs = {j["task_id"]: (j["seq"], j["seed"]) for j in map(orjson.loads, rows)
                if "block" in j}
    index, previous, current = {}, {}, {}
    with (restricted / "trace.jsonl").open("rb") as rows:
        for r in map(orjson.loads, rows):
            key, user, variant = r["task_id"], r["uid"], r["variant"]
            if variant == "H0" and key in jobs:
                seq, seed = jobs[key]
                current[key] = _History(key, user, seq, r["split"], seed,
                                        previous.get(user, ()))
            if variant in ("H0", "P"):
                previous[user] = tuple(x["mid"] for x in r["offers"])
            elif r["source"] == "controlled":
                index[r["dialogue_id"]] = current[key]
    return index


@lru_cache(maxsize=1)
def _runtime():
    """Load the read-only engines once per worker, without opening a run sink."""
    if not __debug__:
        raise RuntimeError("V2.12 requires Python assertions. Run Python without optimization.")
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(ROOT / "V28"), str(ROOT)]
    from common import settings
    if settings.ROOT != ROOT / "V28":
        raise RuntimeError("Load the V2.12 environment in a separate process.")
    from V212.Harness import generate as gen
    from V29.Analysis.diagnosis.ranking_replay import Frozen
    from unittest.mock import patch

    # Frozen opens the plot cache read-only, but inherits a fetch-on-miss
    # batch implementation. Fail before that branch can schedule any request.
    read = Frozen.read

    def cached_only(cache, key):
        data = read(cache, key)
        if data is None:
            raise RuntimeError("The local plot review cache is incomplete. Generation stopped.")
        return data

    with gen.threadpool_limits(limits=1), redirect_stdout(StringIO()):
        cat = gen.catalogue_view(None)
        with patch.object(Frozen, "read", cached_only):
            items = gen.catalogue(cat)
        rank = gen.Engine(items)
        gen.quarantine(rank)
        user = gen.User(items, cat, votes=rank.votes)
        voices = gen.load(gen.OLD / "voices.json")
    return gen, rank, user, voices


def _prepare(gen, rank, user, voices, basis):
    # Use the same chronological rows and time cutoff as the choice model.
    # No need to load any held-out targets or rebuild the whole assignment.
    rows = user.history[basis.user][:basis.seq - 1]
    history = [(user.items[row["movie_id"]], row["rating"]) for row in rows]
    seen = {user.items[mid]["work_id"] for mid in basis.previous}
    pool = rank.pool(basis.split, basis.key, previous=seen, history=history)
    if pool.cut != rows[-1]["time"]:
        raise RuntimeError("The viewing history cutoff differs from the cutoff in the candidate cache.")
    person = user.profile(basis.user, basis.seq, history)
    p = gen.profile(history, person, gen.digest([basis.user, "stable"]), voices["strategy"])
    p["negative"] = {"actor": set(), "director": set()}
    anchor = p.get("anchor")
    if anchor and (gen.PACK.search(anchor) or any(c in anchor for c in ("\n", "\r", "@"))):
        p["anchor"] = None
    return pool, p


def _export(gen, result, pool, expanded, split, scene, slot, value, release):
    import orjson

    # Neither candidate IDs nor dialogue IDs are stable across invocations.
    items = {x["movie_id"]: x for x in pool} | expanded
    ids = {mid: secrets.token_hex(6) for mid in items}
    candidates = [
        dict(id=ids[mid], position=x["pos"] if x["pos"] <= 100 else None,
             **gen.attributes(x)) for mid, x in items.items()
    ]
    turns = [dict(role=t["role"], text=t["text"]) for t in result["turns"]]
    offers = [dict(turn=o["turn"], id=ids[o["mid"]], outcome=o["outcome"])
              for o in result["offers"]]
    decisions = []
    for d in result["decisions"]:
        event = dict(turn=d["at"])
        for name in ("actual", "masked", "fixed", "limited", "legacy"):
            if name not in d:
                continue
            choice = d[name]
            local_id = ids[choice["mid"]] if choice["mid"] is not None else None
            event[name] = dict(id=local_id, status=choice["status"],
                               extra=choice["extra"], examined=choice["examined"])
        decisions.append(event)
    outcome = "accepted" if result["accepted"] else "declined"
    if decisions[-1]["actual"]["status"] != "offer":
        outcome = "abstained"
    data = dict(id=secrets.token_hex(11), pair_id=None, split=split, scene=scene,
                slot=slot, value=value, release=release, disclosure=result["turn"],
                count=len(turns), outcome=outcome, turns=turns, candidates=candidates,
                decisions=decisions, offers=offers)
    return orjson.loads(orjson.dumps(data, option=orjson.OPT_SERIALIZE_NUMPY))


def generate(params, progress) -> dict:
    """Generate on this machine, then let the reader step through the result."""
    base, scene, slot, value, release = _options(params)
    progress(1, "Loading viewing history, the local movie catalog and the choice model")
    basis = _history_index().get(base)
    if basis is None:
        raise ValueError("Choose a viewing history from the V2.12 controlled dataset.")
    gen, rank, user, voices = _runtime()
    with gen.threadpool_limits(limits=1):
        progress(2, "Building the candidate pool and user profile")
        pool, profile = _prepare(gen, rank, user, voices, basis)
        job = dict(split=basis.split, seed=basis.seed, block=dict(scene=scene))
        condition = None
        if slot != "none":
            from V212.Datasets.allocation import condition as assign
            condition = assign(slot, basis.seed, release, "controlled")
            condition["value"] = value
        progress(3, "Simulating the dialogue and recording recommendations")
        result, expanded = gen.play(job, "C1" if condition else "B", [], condition,
                                    False, profile, pool, rank, voices)
        progress(4, "Preparing the dialogue, anonymous candidates and decision history")
        data = _export(gen, result, pool, expanded, basis.split, scene, slot, value, release)
        from .user_state import generated_state
        data["user_state"] = generated_state(result, pool.history, profile, basis.seed, condition)
        return data
