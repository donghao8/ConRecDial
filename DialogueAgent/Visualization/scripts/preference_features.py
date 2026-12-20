"""Anonymous V2.12 history features. The replay reader only uses the standard library."""
from functools import lru_cache
import gzip
import hashlib
import json
import math
import zlib

from . import HERE, ROOT, decision_process


CACHE = HERE / "cache" / "preferences-v212.json.gz"
SCHEMA = 2
SLOTS = ("genre", "title", "actor", "director", "plot", "runtime")


def _rows(person, heard):
    """Select the two model input columns, not learned coefficients or scores.

    The old block ends before V2.12's two extra semantic plot dimensions.
    support is the raw matching mass returned separately by Person.inputs.
    """
    from V211.UserSim import taste as old

    matrix, support = person.inputs(heard)
    stride = len(old.CHANNELS)
    stars, recent = old.CHANNELS.index("stars"), old.CHANNELS.index("recent")
    rows = []
    for i, name in enumerate(old.SLOTS):
        if name not in SLOTS or name not in heard:
            continue
        start = old.BASE + i * stride
        rows.append(dict(name=name, long=round(float(matrix[0, start + stars]), 9),
                         recent=round(float(matrix[0, start + recent]), 9),
                         support=round(float(support[i]), 9)))
    return rows


def genre_rows(person):
    """One probe per genre in a positive-weight, pre-task history row."""
    from V211.UserSim import taste as old

    observed = {g for names, w in zip(person.g, person.weight, strict=True)
                if w > 0 for g in names if g in old.GEN}
    rows = [_rows(person, {"genre": g})[0] | {"name": g} for g in sorted(observed)]
    return sorted(rows, key=lambda r: -r["support"])


def comparison(profile, record, updates, seed, condition, genres=None):
    """Re-evaluate the visible attributes after each reply using the real person.

    Plot and title text stay inside the local process. Only the corresponding
    feature rows are returned. A VERIFY may replace a previously announced
    genre, so never read the final 'heard' genre ahead of its utterance.
    """
    person = profile["person"]
    original = {o["turn"]: o["heard"] for o in record["offers"]}
    snapshots = []
    current = None
    for u in updates:
        key = u["offer"]
        source = original[key]
        if key != current:
            current = key
            heard = {"title": source["title"]}
        for k, value in u["facts"].items():
            if k in ("plot", "actor", "director"):
                # Respect the simulator's exact tokenization/credit spelling.
                heard[k] = source[k]
            elif k in ("genre", "runtime"):
                heard[k] = value
        snapshots.append(dict(turn=u["turn"], offer=key, rows=_rows(person, heard)))
    return dict(genres=genre_rows(person) if genres is None else genres, offers=snapshots,
                process=decision_process.reconstruct(profile, record, seed, condition))


def source_signature():
    """Fingerprint the local inputs without serializing paths or identifiers."""
    files = (
        "V211/UserSim/taste.py", "V211/config/taste.toml", "V212/UserSim/choice.py",
        "V211/UserSim/policy.py", "V211/Harness/core.py", "V211/Harness/services.py",
        "V211/config/interaction.toml", "V211/config/joint.toml", "V211/Datasets/data/voices.json",
        "V212/Harness/core.py", "V212/config/experiment.toml", "V212/Datasets/data/choice_model.json",
        "V212/UserSim/opening.py", "V212/Datasets/allocation.py",
        "V28/Datasets/data/semantic/plot_vectors.npy", "V28/Datasets/data/semantic/item_rows.parquet",
        "V212/Recommender/catalog.py", "V212/Recommender/guard.py",
        "V212/Harness/dialogue.py", "V210/prompts/realize.toml",
        "V211/Datasets/data/taste_source_full.parquet", "V210/Datasets/data/items.parquet",
        "V28/Datasets/data/core/items.parquet", "V28/Datasets/data/core/item_versions.parquet",
        "V28/Datasets/data/core/users.parquet", "V28/Datasets/data/restricted/reviews.parquet",
        "V212/Harness/runs/full/restricted/allocation.jsonl",
        "V212/Harness/runs/full/restricted/trace.jsonl",
        *(f"V212/Harness/runs/full/public/controlled/{part}.jsonl" for part in ("train", "dev", "test")),
    )
    signature = hashlib.sha256()
    for name in files:
        with (ROOT / name).open("rb") as f:
            signature.update(hashlib.file_digest(f, "sha256").digest())
    return signature.hexdigest()


@lru_cache(maxsize=1)
def _cache(path, revision):
    # The builder publishes atomically. A replacement invalidates this process's
    # memoized result even if the server has been running since before the build.
    with gzip.open(path, "rb") as f:
        data = json.load(f)
    if data["schema"] != SCHEMA or data["source"] != source_signature():
        return {}
    return data["cases"]


def _validated(rows, allowed):
    """Never proxy arbitrary fields or labels from a local cache file."""
    result = []
    seen = set()
    for r in rows:
        name = r["name"]
        if name not in allowed or name in seen:
            raise ValueError("Unexpected preference attribute")
        seen.add(name)
        values = {k: r[k] for k in ("long", "recent", "support")}
        if not all(type(n) in (int, float) and math.isfinite(n) for n in values.values()):
            raise ValueError("Invalid preference feature")
        if values["support"] < 0:
            raise ValueError("Invalid support")
        result.append(dict(name=name, **values))
    return result


def cached_comparison(dialogue_id, updates, allowed_genres, events, through=None):
    """Return None for an absent, stale, damaged or misaligned local projection."""
    try:
        stat = CACHE.stat()
        data = _cache(CACHE, (stat.st_mtime_ns, stat.st_size))[dialogue_id]
        genres = _validated(data["genres"], allowed_genres)
        if any(r["support"] <= 0 for r in genres):
            return None
        offers = []
        known = set()
        for entry, u in zip(data["offers"], updates, strict=True):
            if entry["turn"] != u["turn"] or entry["offer"] != u["offer"]:
                return None
            if u["turn"] == u["offer"]:
                known = {"title"}
            known.update(k for k in u["facts"] if k in SLOTS)
            if through is None or u["turn"] <= through:
                rows = _validated(entry["rows"], known)
                if len(rows) != len(known):
                    return None
                offers.append(dict(turn=u["turn"], offer=u["offer"], rows=rows))
        process = decision_process.validated(data["process"], events, updates, through)
        return dict(genres=genres, offers=offers, process=process)
    except (OSError, EOFError, ValueError, KeyError, TypeError, OverflowError, zlib.error):
        return None
