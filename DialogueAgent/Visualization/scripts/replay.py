"""Read the public V2.12 controlled dialogues and their evaluation records."""

from copy import deepcopy
import gzip
import json
from pathlib import Path
import re
import threading
import zlib

from . import RUN

_ID_PREFIX = re.compile(rb'^\s*\{\s*"dialogue_id"\s*:\s*"([a-zA-Z0-9_-]+)"')
_CANDIDATE_FIELDS = (
    "id", "position", "title", "genres", "actors", "directors", "runtime",
    "audio", "subtitles", "formats", "dubbed", "year", "edition_year", "rating",
)


def _records(path):
    with path.open("rb") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def _candidate_index(path, wanted):
    # The gzip file is not randomly seekable. Keep only controlled records,
    # each compressed separately, so we never materialize 360k movie objects.
    index = {}
    with gzip.open(path, "rb") as stream:
        for line in stream:
            if not line.strip():
                continue
            # The official exporter writes dialogue_id first. Also accept
            # JSON with a different key order, without assuming a line order.
            prefix = _ID_PREFIX.match(line)
            key = prefix[1].decode("ascii") if prefix else json.loads(line)["dialogue_id"]
            if key in wanted:
                if key in index:
                    raise ValueError(f"Duplicate dialogue ID {key} in the candidate table.")
                index[key] = zlib.compress(line, level=1)
    return index


def _basic_decisions(offers):
    # The baseline has no comparison rows. Its offers establish which movie
    # was shown, but there was no condition and hence no masked decision.
    return [
        {
            "turn": offer["turn"],
            "actual": {"id": offer["id"], "status": "offer", "extra": 0, "examined": 0},
        }
        for offer in offers
    ]


class Replay:
    """Thread-safe read-only access. All joins use the anonymous dialogue ID."""

    def __init__(self, root=RUN):
        self.root = Path(root)
        self._cases = {}
        self._details = {}
        self._candidate_rows = None
        self._candidate_lock = threading.Lock()

        labels = self.root / "labels"
        index = {
            row["dialogue_id"]: row
            for row in _records(labels / "context_index.jsonl")
            if row["source"] == "controlled"
        }
        decisions = {
            row["dialogue_id"]: row["decisions"]
            for row in _records(labels / "comparisons.jsonl")
            if row["dialogue_id"] in index
        }
        for split in ("test", "dev", "train"):
            for row in _records(self.root / "public" / "controlled" / f"{split}.jsonl"):
                key = row["dialogue_id"]
                label = index.get(key)
                if not label or key in self._cases or label["split"] != split:
                    raise ValueError(f"Inconsistent index, ID or split for controlled dialogue {key}.")
                turns = [{"role": t["role"], "text": t["text"]} for t in row["turns"]]
                self._cases[key] = {
                    "id": key,
                    "pair_id": label["pair_id"],
                    "split": split,
                    "scene": label["scene_family"],
                    "slot": label["condition_type"] or "none",
                    "value": label["value"],
                    "release": label["path"] or "none",
                    "disclosure": label["disclosure_turn"],
                    "count": len(turns),
                    "outcome": label["decision"],
                }
                offers = label["offers"]
                from_offers = key not in decisions and not label["condition_type"]
                if key not in decisions and not from_offers:
                    raise ValueError(f"Missing decision record for controlled dialogue {key}.")
                self._details[key] = {
                    "turns": turns,
                    "offers": offers,
                    "decisions": _basic_decisions(offers) if from_offers else decisions[key],
                    "decisions_from_offers": from_offers,
                    "fit_at_choice": label.get("fit_at_choice"),
                    "evidence_status": label.get("evidence_status"),
                }
        if self._cases.keys() != index.keys():
            raise ValueError("The controlled dialogues and the label index contain different IDs.")

    def list_cases(self):
        """Return compact summaries without decompressing the candidate file."""
        return [item.copy() for item in self._cases.values()]

    def detail(self, dialogue_id):
        """Return a fresh JSON-ready object, or raise KeyError on an unknown ID."""
        summary = self._cases[dialogue_id]
        with self._candidate_lock:
            if self._candidate_rows is None:
                self._candidate_rows = _candidate_index(
                    self.root / "candidates" / "options.jsonl.gz", self._cases
                )
            packed = self._candidate_rows.get(dialogue_id)
        if packed is None:
            raise ValueError(f"Missing movie candidates for dialogue {dialogue_id}.")
        record = json.loads(zlib.decompress(packed))
        if record["dialogue_id"] != dialogue_id:
            raise ValueError("The candidate table belongs to a different dialogue.")
        return {
            **summary,
            **deepcopy(self._details[dialogue_id]),
            "candidates": [
                {field: movie.get(field) for field in _CANDIDATE_FIELDS}
                for movie in record["candidates"]
            ],
        }
