"""Read-only, local projections of the V2.12 simulator's memory and choices.

The public export contains no history. Missing local data must not prevent a
public dialogue from playing. Only aggregate counts, fixed categories and
turn-indexed decisions leave this module. No raw review text is needed.
"""

from collections import Counter, defaultdict
from functools import lru_cache
import json
import re
from statistics import pstdev
import sys
from threading import RLock
import tomllib
import unicodedata

from . import ROOT, RUN, preference_features

_LOCK = RLock()
_ATTRS = ("title", "genre", "plot", "runtime", "actor", "director", "rating")
_REASONS = frozenset(("yes", "private", "kind", "short", "maker", "cast", "uncertain",
                      "unconfirmed", "conflict", "long", "interest", "plot", "no_plot",
                      "good_reviews", "low_reviews", "actor", "director", "genre"))
_MISSING = (ImportError, OSError, ValueError, IndexError, KeyError, TypeError)


def _events(record):
    """Mirror V212/Harness/dialogue.py. A choice occurs at the user's response,
    after any verification and item question, never on the initial offer.
    """
    events = []
    for offer in record["offers"]:
        start = cursor = int(offer["turn"])
        if start == 4 and record["turn"] == 5:
            # A late condition takes two utterances (repair and system reply).
            cursor = 6
            if offer["outcome"] == "reconsidered":
                if record["decisions"][1]["actual"]["status"] == "offer":
                    events.append(dict(turn=cursor, type="replace", offer=start))
                continue
            events.append(dict(turn=cursor, type="keep", offer=start))
        questions = offer["questions"]
        for question in questions:
            key = question["key"]
            if key not in _ATTRS:
                raise ValueError("Unknown follow-up topic.")
            events.append(dict(turn=cursor+1, type="question", offer=start, field=key))
            events.append(dict(turn=cursor+2, type="answer", offer=start, field=key,
                               known=bool(question["known"])))
            cursor += 2
        choice = offer["choice"]
        reason = offer.get("reason")
        events.append(dict(
            turn=cursor+1, type="choice", offer=start, accepted=bool(choice["accept"]),
            margin=(int(choice["utility"]) - int(choice["threshold"])) / 1000,
            veto=bool(choice["veto"]), reason=reason if reason in _REASONS else None,
            heard=[k for k in _ATTRS if k in offer["heard"]],
            flipped=any(q["flip"] for q in questions) if questions else None,
            public_only=bool(choice["public_only"]), rating_flip=bool(choice["rating_flip"]),
        ))
    return events


@lru_cache(maxsize=1)
def _phrases():
    # V211/Harness/realize emits a description on REC. On VERIFY it calls
    # V210's INFO renderer, which uses the separate, literal genre wording.
    with (ROOT / "V210/prompts/realize.toml").open("rb") as f:
        forms = tomllib.load(f)
    rec = {line.format(value=desc): name for name, desc in forms["genres"].items()
           for line in forms["genre"]}
    return rec, forms["info"]


def _spoken(text, source, *, verify=False):
    """Only project attributes uttered in this reply. In particular, final
    offer.heard may include a later answer, a delayed runtime or a *different*
    genre from the one initially announced.
    """
    rec, info = _phrases()
    facts = {}
    runtime = source.get("runtime")
    if type(runtime) is int and any(t.format(value=runtime) in text for t in info["runtime"]):
        facts["runtime"] = runtime
    if verify:
        genre = source.get("genre")
        if genre in _genres() and any(t.format(value=genre) in text for t in info["genre"]):
            facts["genre"] = genre
        return facts
    if "genre" in source:
        # The original public wording survives even when VERIFY overwrote it.
        genre = next((name for phrase, name in rec.items() if phrase in text), None)
        if genre:
            facts["genre"] = genre
    for k in ("actor", "director"):
        names = source.get(k)
        if isinstance(names, (list, tuple)):
            visible = [" ".join(n.split()) for n in names if isinstance(n, str) and n.strip()]
            if visible and all(n in text for n in visible):
                facts[k] = visible
    if source.get("plot") and " ".join(source["plot"].split()) in text:
        facts["plot"] = True
    rating = source.get("rating")
    if rating in ("H", "L") and any(t in text for t in info[rating]):
        facts["rating"] = rating
    return facts


def _updates(record, turns):
    """Deltas are keyed by the utterance that introduced *this* film.
    A replacement starts a new offer, while a verification still belongs to #4.
    """
    changes = []
    if not turns:
        return changes
    disclosed = record["turn"]
    for offer in record["offers"]:
        start = int(offer["turn"])
        keep = start == 4 and disclosed == 5 and offer["outcome"] != "reconsidered"
        checked = 6 if keep else start
        heard = offer["heard"]
        asked = {q["key"] for q in offer["questions"]}
        initial = {k: v for k, v in heard.items() if k not in asked}

        def add(n, source, *, verify=False):
            t = turns[n-1]
            if t["role"] != "recommender":
                return
            # The live result retains the exact facts for REC and INFO.
            # Released transcripts need a projection of the heard fields.
            if not verify:
                source = t.get("facts", source)
            facts = _spoken(t["text"], source, verify=verify)
            delta = dict(turn=n, offer=start, facts=facts)
            if disclosed and n == checked and n > disclosed and "signal" in offer:
                delta["signal"] = int(offer["signal"])
            if facts or "signal" in delta or n == start:
                changes.append(delta)

        add(start, initial)
        if keep:
            add(checked, heard, verify=True)
        for i, q in enumerate(offer["questions"], 1):
            if q["known"]:
                add(checked+2*i, {q["key"]: heard[q["key"]]})
    return changes


@lru_cache(maxsize=1)
def _traces():
    """Keep event projections and row locators, not the full private traces."""
    try:
        from orjson import loads
    except ImportError:
        loads = json.loads
    restricted = RUN / "restricted"
    with (restricted / "allocation.jsonl").open("rb") as stream:
        seq = {r["task_id"]: r["seq"] for r in map(loads, stream) if "block" in r}
    docs = {}
    for split in ("train", "dev", "test"):
        path = RUN / "public" / "controlled" / f"{split}.jsonl"
        if path.is_file():
            with path.open("rb") as stream:
                docs.update((r["dialogue_id"], r["turns"]) for r in map(loads, stream))
    with (restricted / "trace.jsonl").open("rb") as stream:
        return {r["dialogue_id"]: (r["uid"], seq[r["task_id"]], r["cut"], _events(r),
                                   _updates(r, docs.get(r["dialogue_id"])))
                for r in map(loads, stream) if r["source"] == "controlled"}


def _stats(history):
    ratings = [rating for _, rating in history]
    return dict(count=len(ratings), high=sum(r >= 4 for r in ratings),
                mean=round(sum(ratings) / len(ratings), 2) if ratings else None)


@lru_cache(maxsize=1)
def _genres():
    with (ROOT / "V210/prompts/realize.toml").open("rb") as f:
        return frozenset(tomllib.load(f)["genres"])


def _aggregate(history, weights, plans=None, ask=None, rate=None):
    """Raw rating counts use the whole prefix. Inquiry priorities only use
    positive-weight history, as in V211/UserSim/policy.profile and taste.Person.
    Each genre counts once per film. Genres can overlap.
    """
    counts = defaultdict(Counter)
    eligible = 0
    liked = []
    for i, ((movie, rating), weight) in enumerate(zip(history, weights, strict=True)):
        if weight > 0:
            eligible += 1
            if rating >= 4:
                liked.append(movie)
        for name in _genres().intersection(movie["genres"]):
            c = counts[name]
            c["count"] += 1
            c["high"] += int(rating >= 4)
            if i >= len(history)-5:
                c["recent"] += 1
                c["recent_high"] += int(rating >= 4)
    genres = [
        dict(name=name, count=c["count"], high=c["high"],
             recent=c["recent"], recent_high=c["recent_high"])
        for name, c in counts.items()
    ]
    genres.sort(key=lambda x: (-x["high"], -x["count"], x["name"]))
    summary = dict(**_stats(history), eligible=eligible, recent=_stats(history[-5:]), genres=genres)

    def repeated(field):
        names = Counter(name for x in liked for name in x[field][:3])
        return any(n >= 2 for n in names.values())

    durations = [x["runtime"] for x in liked if x["runtime"]]
    tags = {g for x in liked for g in x["genres"] if g in _genres()}
    focus = (repeated("actors"), repeated("directors"),
             len(durations) >= 5 and pstdev(durations) < 19, len(tags) >= 8)
    if ask is None:
        ask = plans[sum(2**i for i, flag in enumerate(focus) if flag)]
    if rate is None:
        # V212/UserSim/choice.py Person.rate, using only the same pre-task rows.
        positive = sum(w for w, (_, stars) in zip(weights, history) if stars >= 4)
        rate = (positive + 7.5) / (sum(weights) + 10)
    prefs = dict(like_rate=round(float(rate), 6), ask=[k for k in ask if k in _ATTRS], repeat_actor=focus[0],
                 repeat_director=focus[1], stable_runtime=focus[2], broad_genres=focus[3])
    return summary, prefs


@lru_cache(maxsize=1)
def _sources():
    """Load projected Arrow columns lazily. No embedding, model or key files."""
    import pyarrow.parquet as pq

    def table(relative, columns):
        return pq.ParquetFile(ROOT / relative).read(columns=columns.split())

    rows = table("V211/Datasets/data/taste_source_full.parquet",
                 "uid seq time movie_id rating role")
    by_user = defaultdict(list)
    for i, uid in enumerate(rows["uid"].to_pylist()):
        by_user[uid].append(i)
    base = table("V28/Datasets/data/core/items.parquet",
                 "movie_id title actors directors description")
    version = table("V28/Datasets/data/core/item_versions.parquet",
                    "movie_id parent_asin actors directors genres")
    chosen = table("V210/Datasets/data/items.parquet",
                   "movie_id parent_asin runtime runtime_disagreement")
    views = [(t, {key: i for i, key in enumerate(t[k].to_pylist())})
             for t, k in ((base, "movie_id"), (chosen, "movie_id"), (version, "parent_asin"))]
    with (ROOT / "V211/config/taste.toml").open("rb") as f:
        weights = tomllib.load(f)["weight"]
    with (ROOT / "V211/Datasets/data/voices.json").open(encoding="utf8") as f:
        plans = json.load(f)["strategy"]
    return rows, by_user, views, weights, plans


def _tokens(text):
    # Same title/credit alias filter as V28/Recommender/catalogue.py. Importing
    # the entire V28 recommendation package would also load model settings.
    return set(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold())) - {"the", "a", "an"}


def _movies(views, ids):
    """Project just these editions through the original credit filters."""
    if str(ROOT) not in sys.path:
        sys.path.append(str(ROOT))
    from V210.Datasets.presentation import clean
    from V212.Recommender.guard import credits

    def take(view, keys):
        table, positions = view
        return table.take([positions[k] for k in keys]).to_pylist()

    base, chosen = take(views[0], ids), take(views[1], ids)
    versions = take(views[2], [x["parent_asin"] for x in chosen])
    for raw, selected, edition in zip(base, chosen, versions, strict=True):
        if raw["movie_id"] != edition["movie_id"]:
            raise ValueError("The movie editions differ.")
        title = _tokens(raw["title"] or "")
        for k in ("actors", "directors"):
            raw[k] = [n for n in raw[k] or [] if _tokens(n) != title]
        clean(raw)
        rec = dict(genres=edition["genres"] or [],
                   runtime=None if selected["runtime_disagreement"] else selected["runtime"])
        for k in ("actors", "directors"):
            names = raw[k]
            if len(names) > 1 and all(len(n.split()) == 1 for n in names[:2]):
                names = [n for n in names if len(n.split()) > 1]
            rec[k] = credits([n for n in names if n in (edition[k] or [])])
        yield rec


@lru_cache(maxsize=1200)
def _profile(uid, seq, cutoff):
    rows, by_user, views, weights, plans = _sources()
    prior = rows.take(by_user[uid][:seq-1]).to_pylist()
    # Sequence and timestamp must both match the trace. Never fill a short
    # history by reaching beyond this sample's original cutoff.
    if (not prior or [x["seq"] for x in prior] != list(range(1, seq))
            or prior[-1]["time"] != cutoff or any(x["time"] > cutoff for x in prior)):
        raise ValueError("The viewing history cutoff does not match the selected dialogue.")
    movies = _movies(views, [x["movie_id"] for x in prior])
    history = list(zip(movies, (x["rating"] for x in prior), strict=True))
    return _aggregate(history, [weights[x["role"]] for x in prior], plans=plans)


def replay_state(dialogue_id, through=None):
    """Optional local detail for a public controlled example. One-based turns."""
    events = []
    updates = []
    summary = prefs = None
    comparison = None
    with _LOCK:
        try:
            uid, seq, cutoff, events, updates = _traces()[dialogue_id]
            summary, prefs = _profile(uid, seq, cutoff)
            comparison = preference_features.cached_comparison(
                dialogue_id, updates, {row["name"] for row in summary["genres"]}, events, through)
        except _MISSING:
            # Public-only installations may have neither traces nor Parquet.
            pass
    if through is not None:
        events = [e for e in events if e["turn"] <= through]
        updates = [u for u in updates if u["turn"] <= through]
    return dict(available=summary is not None, history=summary, preferences=prefs,
                events=events, updates=updates, comparison=comparison)


def generated_state(result, history, profile, seed, condition):
    """Use the exact input rows, inquiry plan and decisions from this run."""
    person = profile["person"]
    summary, prefs = _aggregate(history, person.weight, ask=profile["plan"], rate=person.rate)
    updates = _updates(result, result["turns"])
    return dict(available=True, history=summary, preferences=prefs, events=_events(result),
                updates=updates,
                comparison=preference_features.comparison(profile, result, updates, seed, condition))
