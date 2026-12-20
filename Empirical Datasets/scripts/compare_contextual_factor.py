#!/usr/bin/env python3
"""Check both judges' decisions and export only the sample IDs that require adjudication."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from judge_contextual_factor import (
    CONFIG_FILENAME, content_fingerprint, dataset_dir, get_samples, iter_jsonl,
    judgment_fingerprint, load_config, pick_items, prompt_for, resolve_llm_settings,
    safe_name, sha16,
)


def row_decision(row: dict) -> str | None:
    """Return yes, no or review for a usable decision and None for an unparseable one."""
    if row.get("review"):
        return "review"
    lab = row.get("label")
    if lab is True:
        return "yes"
    if lab is False:
        return "no"
    return None


def cohen_kappa(a: list[bool], b: list[bool]) -> float | None:
    """Compute Cohen's kappa for paired binary labels, adjusting for chance agreement."""
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe >= 1 else round((po - pe) / (1 - pe), 4)


def load_judgments(cfg, ds, model, subset=None):
    name = ds["name"]
    path = dataset_dir(cfg, name) / "judgments" / f"{safe_name(model)}__{safe_name(name)}.jsonl"
    if not path.is_file():
        raise SystemExit(f"Missing local judgments from {model} for {name}. Use analyze.py --check to verify public results.")
    meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    model_cfg = next(m for m in cfg["models"] if m["name"] == model)
    settings = resolve_llm_settings(model_cfg, cfg["llm_defaults"])
    sample_key = content_fingerprint(ds)
    if subset is not None:
        sample_key = sha16({"sample": sample_key, "subset": sorted(subset)})
    expected = judgment_fingerprint(prompt_for(cfg, ds), settings, sample_key)
    if meta["fingerprint"] != expected or meta["sample_file"] != Path(ds["file"]).name:
        raise SystemExit(f"Configuration, sample file or adjudication set mismatch for {model} on {name}")
    rows = {}
    for row in iter_jsonl(path):
        sid = row["sample_id"]
        if sid in rows or row["dataset"] != name or row["model"] != model:
            raise ValueError(f"Duplicate sample ID or inconsistent dataset or model name in {path.name}")
        rows[sid] = row
    return rows, meta


def model_names(cfg):
    judges = [m["name"] for m in cfg["models"] if m.get("role") != "adjudicator"]
    adj = [m["name"] for m in cfg["models"] if m.get("role") == "adjudicator"]
    if len(judges) != 2 or len(adj) != 1:
        raise ValueError("Configure exactly two initial judges and one adjudicator")
    return judges, adj[0]


def compare_dataset(cfg, ds):
    judges, _ = model_names(cfg)
    ids = [s["sample_id"] for s in get_samples(cfg, ds)]
    judgments = {}
    for model in judges:
        rows, _ = load_judgments(cfg, ds, model)
        if rows.keys() != set(ids):
            raise SystemExit(f"Judgments from {model} for {ds['name']} have missing or extra sample IDs")
        judgments[model] = rows
    agreed, disputed, errors = [], [], []
    for sid in ids:
        a, b = (row_decision(judgments[m][sid]) for m in judges)
        if a is None or b is None:
            errors.append(sid)
        elif a == b and a != "review":
            agreed.append(sid)
        else:
            disputed.append(sid)
    return ids, judgments, agreed, disputed, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=Path(__file__).with_name(CONFIG_FILENAME))
    parser.add_argument("--dataset", action="append")
    args = parser.parse_args()
    cfg = load_config(args.config)
    for ds in pick_items(cfg["datasets"], args.dataset, "dataset"):
        ids, judgments, agreed, disputed, errors = compare_dataset(cfg, ds)
        del ids, judgments
        path = dataset_dir(cfg, ds["name"]) / "disagreements.txt"
        path.write_text("".join(sid + "\n" for sid in disputed), encoding="utf-8")
        print(f"{ds['name']}  Agreed {len(agreed):,}  Sent for adjudication {len(disputed):,}  Parse failures {len(errors):,}")


if __name__ == "__main__":
    main()
