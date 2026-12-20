"""Build the offline replay feature cache. Run with python -B -X utf8 -m scripts.build_preferences."""

import gzip
import json
import os
import sys
from tempfile import NamedTemporaryFile

from . import live, preference_features as features, user_state


def _offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("Feature precomputation requires local data only.")


def build():
    fingerprint = features.source_signature()
    print("Loading the local V2.12 choice model and frozen viewing histories.", flush=True)
    gen, rank, user, voices = live._runtime()
    bases = live._history_index()
    traces = user_state._traces()
    cases = {}
    current = None
    # Consecutive controlled variants of a task share its historical prefix.
    # Reuse the original inquiry profile and seed. The recorded offer choices
    # are checked independently. No generated dialogue or ranking is saved.
    with gen.threadpool_limits(limits=1):
        for record in gen.read(live.RUN / "restricted/trace.jsonl"):
            if record["source"] != "controlled":
                continue
            did = record["dialogue_id"]
            uid, seq, cut, _, updates = traces[did]
            basis = bases[did]
            if (uid != record["uid"] or did in cases or not updates or record["beneficiary"]
                    or (uid, seq) != (basis.user, basis.seq)):
                raise ValueError("The local record differs from the public dialogue.")
            if current != (uid, seq):
                if user.history[uid][seq-2]["time"] != cut:
                    raise ValueError("The viewing history cutoffs differ.")
                _, profile = live._prepare(gen, rank, user, voices, basis)
                genres = features.genre_rows(profile["person"])
                current = (uid, seq)
            cases[did] = features.comparison(profile, record, updates, basis.seed,
                                             record["condition"], genres)
            if len(cases) % 600 == 0:
                print(f"Processed {len(cases)} of {len(traces)} dialogues.", flush=True)
    if len(cases) != 3600 or cases.keys() != traces.keys() or fingerprint != features.source_signature():
        raise RuntimeError("The inputs changed or are incomplete. The previous cache is unchanged.")

    payload = dict(schema=features.SCHEMA, source=fingerprint, cases=cases)
    raw = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf8")
    target = features.CACHE
    target.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as tmp:
        temporary = tmp.name
    try:
        with open(temporary, "wb") as f:
            f.write(gzip.compress(raw, compresslevel=6, mtime=0))
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print(f"Wrote {len(cases)} dialogues to {target.relative_to(features.HERE)}.")


if __name__ == "__main__":
    sys.addaudithook(_offline)
    build()
