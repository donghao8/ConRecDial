#!/usr/bin/env python3
"""Merge both judges' decisions with adjudications. Use --check to verify existing results in memory."""
from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path

from analyze import wilson
from compare_contextual_factor import cohen_kappa, compare_dataset, load_judgments, model_names, row_decision
from judge_contextual_factor import (
    CONFIG_FILENAME, dataset_dir, iter_jsonl, load_config, now_iso, pick_items, write_json_atomic,
)

SOURCE_AGREED = "agreement"
SUMMARY_NOTE = (
    "The configured adjudicator labels disputed samples. "
    "The final positive rate uses all resolved samples before task filtering."
)
# Restrict public data to fixed categories. Exclude source text, free text, user IDs and sample IDs.
PUBLIC_VALUES = {
    "label": (False, True),
    "task": ("MOVIE", "TV", "MIX", "OTHER", "UNKNOWN", "REVIEW"),
    "code": tuple("STDFHXRWNABE"),
    "link": (False, True),
    "origin": ("none", "volunteered", "U", "user", "elicited", "confirmed"),
    "type": ("none", "purpose", "event", "state", "time", "activity", "setting",
             "other", "social", "access", "purchase"),
}


def public_labels(rows):
    """Count allowed combinations without exporting identifiers, text or original order."""
    records = Counter()
    for row in rows:
        values = []
        for key, allowed in PUBLIC_VALUES.items():
            v = row.get(key)
            if v is None:
                values.append("")
            elif v not in allowed or type(v) is not type(allowed[0]):
                raise ValueError(f"Unexpected value in {key}. Public export stopped.")
            else:
                values.append(str(int(v)) if type(v) is bool else v)
        records[tuple(values)] += 1
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow([*PUBLIC_VALUES, "count"])
    writer.writerows([*values, count] for values, count in sorted(records.items()))
    return text.getvalue().encode("utf-8")


def finalize_dataset(cfg, ds):
    ds_name = ds["name"]
    judges, adjudicator = model_names(cfg)
    samples, rows_j, agreed, disputed, errors = compare_dataset(cfg, ds)
    disputed_set = set(disputed)
    if disputed:
        rows_j[adjudicator], adj_meta = load_judgments(cfg, ds, adjudicator, disputed_set)
        if rows_j[adjudicator].keys() != disputed_set:
            raise SystemExit(f"Adjudication IDs for {ds_name} differ from the disputed sample IDs")
    else:
        rows_j[adjudicator], adj_meta = {}, {}
    errors = set(errors)
    final_rows, unresolved = [], []
    FIELDS = ("task", "code", "type", "origin", "turn", "quote", "parent", "parent_quote",
               "link", "link_turn", "link_quote")
    for sid in samples:
        if sid in errors:
            continue
        model = adjudicator if sid in disputed_set else judges[0]
        source = adjudicator if sid in disputed_set else SOURCE_AGREED
        src_row = rows_j[model][sid]
        label, reason = src_row.get("label"), src_row.get("reason")
        if label is None:
            unresolved.append(sid)
        out_row = {
            "sample_id": sid, "dataset": ds_name, "label": label, "source": source, "reason": reason,
            **{f"label_{m}": rows_j[m].get(sid, {}).get("label") for m in judges + [adjudicator]},
        }
        for k in FIELDS:
            if k in src_row:
                out_row[k] = src_row[k]
        final_rows.append(out_row)

    n_total = len(final_rows)
    n_valid = n_total - len(unresolved)
    if not n_valid:
        raise ValueError(f"No resolved labels for {ds_name}")
    final_pos = sum(1 for r in final_rows if r["label"] is True)
    agreed_pos = sum(1 for sid in agreed if rows_j[judges[0]][sid]["label"] is True)
    adj_valid = [sid for sid in disputed if rows_j[adjudicator][sid].get("label") is not None]
    adj_pos = sum(1 for sid in adj_valid if rows_j[adjudicator][sid]["label"] is True)
    sided = {m: sum(1 for sid in adj_valid if rows_j[adjudicator][sid]["label"] == rows_j[m][sid]["label"])
             for m in judges}
    a, b = judges
    kappa_judges = None
    valid_pairs = [(row_decision(rows_j[a][sid]), row_decision(rows_j[b][sid])) for sid in agreed + disputed]
    valid_pairs = [(x, y) for x, y in valid_pairs if x in ("yes", "no") and y in ("yes", "no")]
    if valid_pairs:
        kappa_judges = cohen_kappa([x == "yes" for x, _ in valid_pairs], [y == "yes" for _, y in valid_pairs])
    summary = {
        "dataset": ds_name,
        "judges": judges,
        "adjudicator": adjudicator,
        "adjudicator_api_model": adj_meta.get("api_model"),
        "sample_file": Path(ds["file"]).name,
        "n_total": n_total,
        "n_valid": n_valid,
        "n_unresolved": len(unresolved),
        "n_agreed": len(agreed),
        "n_disputed": len(disputed),
        "agreed_positive": agreed_pos,
        "adjudicated_positive": adj_pos,
        "adjudicated_negative": len(adj_valid) - adj_pos,
        "adjudicated_unparsed": len(disputed) - len(adj_valid),
        "adjudicator_sided_with": sided,
        "final_positive": final_pos,
        "final_positive_rate": round(final_pos / n_valid, 4) if n_valid else None,
        "final_positive_ci95": list(wilson(final_pos, n_valid)),
        "per_model_positive_rate": {m: round(sum(1 for r in final_rows if rows_j[m].get(r["sample_id"], {}).get("label") is True) / n_valid, 4)
                                     for m in judges},
        "per_model_positive_rate_on_disputed": {
            m: (round(sum(1 for sid in adj_valid if rows_j[m][sid]["label"] is True) / len(adj_valid), 4) if adj_valid else None)
            for m in judges},
        "kappa_adjudicator_vs": {
            m: (lambda pairs: cohen_kappa([x == "yes" for x, _ in pairs],
                                         [y == "yes" for _, y in pairs]) if pairs else None)(
                [(row_decision(rows_j[adjudicator][sid]), row_decision(rows_j[m][sid])) for sid in adj_valid
                 if row_decision(rows_j[adjudicator][sid]) in ("yes", "no")
                 and row_decision(rows_j[m][sid]) in ("yes", "no")])
            for m in judges},
        "kappa_judges": kappa_judges,
        "generated_at": now_iso(),
        "note": SUMMARY_NOTE,
    }
    # Count detailed categories across all resolved labels before filtering by task.
    valid_rows = [r for r in final_rows if r["label"] is not None]
    if valid_rows and any("code" in r for r in valid_rows):
        from collections import Counter
        code_counts = Counter(str(r.get("code")) for r in valid_rows)
        type_counts = Counter(str(r.get("type")) for r in valid_rows)
        task_counts = Counter(str(r.get("task")) for r in valid_rows)
        s_rows = [r for r in valid_rows if r.get("code") == "S"]
        t_rows = [r for r in valid_rows if r.get("code") == "T"]
        l_rows = [r for r in valid_rows if r.get("code") == "S" and r.get("link") is True]
        origin_counts = Counter(str(r.get("origin")) for r in s_rows)
        # Only REVIEW records qualify for reviews. MOVIE, TV and MIX qualify for dialogues.
        is_review = any(r.get("task") == "REVIEW" for r in valid_rows)
        qualified = ([r for r in valid_rows if r.get("task") == "REVIEW"] if is_review
                     else [r for r in valid_rows if r.get("task") in ("MOVIE", "TV", "MIX")])
        movie_only = [r for r in valid_rows if r.get("task") == "MOVIE"]
        summary["metrics"] = {
            "code_counts": dict(code_counts),
            "type_counts": dict(type_counts),
            "task_counts": dict(task_counts),
            "origin_counts": dict(origin_counts),
            "n_task_qualified": len(qualified),
            "task_qualified_positive": sum(1 for r in qualified if r["label"] is True),
            "task_qualified_rate": (round(sum(1 for r in qualified if r["label"] is True) / len(qualified), 4)
                                    if qualified else None),
            "n_movie_only": len(movie_only),
            "movie_only_positive": sum(1 for r in movie_only if r["label"] is True),
            "movie_only_rate": (round(sum(1 for r in movie_only if r["label"] is True) / len(movie_only), 4)
                                if movie_only else None),
            "s_count": len(s_rows), "s_rate": round(len(s_rows) / n_valid, 4) if n_valid else None,
            "t_count": len(t_rows), "t_rate": round(len(t_rows) / n_valid, 4) if n_valid else None,
            "link_count": len(l_rows), "link_rate": round(len(l_rows) / n_valid, 4) if n_valid else None,
            "s_link_rate": round(len(l_rows) / len(s_rows), 4) if s_rows else None,
        }


    return final_rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=Path(__file__).with_name(CONFIG_FILENAME))
    parser.add_argument("--dataset", action="append")
    parser.add_argument("--check", action="store_true", help="Verify final labels, summaries and public data against local judgments")
    args = parser.parse_args()
    cfg = load_config(args.config)
    for ds in pick_items(cfg["datasets"], args.dataset, "dataset"):
        folder = dataset_dir(cfg, ds["name"]) / "final"
        rows, summary = finalize_dataset(cfg, ds)
        detail, stats = folder / "final_labels.jsonl", folder / "summary.json"
        public = folder / "label_counts.csv"
        data = public_labels(rows)
        if args.check:
            saved = json.loads(stats.read_text(encoding="utf-8"))
            for obj in (saved, summary):
                obj.pop("generated_at", None)
            if saved != summary or any(a != b for a, b in zip(rows, iter_jsonl(detail), strict=True)):
                raise ValueError(f"The summary or full labels for {ds['name']} differ from the local judgments")
            if public.read_text(encoding="utf-8-sig") != data.decode("utf-8"):
                raise ValueError(f"Public labels for {ds['name']} differ from the full labels")
        else:
            folder.mkdir(exist_ok=True, parents=True)
            with detail.open("w", encoding="utf-8") as f:
                for row in rows:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            write_json_atomic(stats, summary)
            public.write_bytes(data)
        print(f"{ds['name']}  Merged {len(rows):,}  Sent for adjudication {summary['n_disputed']:,}  Unresolved {summary['n_unresolved']:,}")


if __name__ == "__main__":
    main()
