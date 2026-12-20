#!/usr/bin/env python3
"""Recompute context metrics from review and dialogue labels. Use --check to verify existing reports."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter
from pathlib import Path

if __name__ == "__main__" and "--check" in sys.argv:
    sys.dont_write_bytecode = True

from judge_contextual_factor import CONFIG_FILENAME, iter_jsonl, load_config, resolve_path, safe_name

SUMMARY_FILE = "summary.csv"
REPORT_FILE = "report.md"


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return None, None
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / d
    return round(max(0.0, mid - half), 4), round(min(1.0, mid + half), 4)


def rate(k, n):
    return round(k / n, 4) if n else None


def pct(value):
    return "—" if value is None else f"{value:.2%}"


def iter_labels(folder: Path):
    """Yield each decision and its frequency from local records or public category counts."""
    full = folder / "final_labels.jsonl"
    if full.is_file():
        for row in iter_jsonl(full):
            yield row, 1
        return
    public = folder / "label_counts.csv"
    flags = {"1": True, "0": False, "": None}
    with public.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"label", "task", "code", "link", "origin", "type", "count"}.issubset(reader.fieldnames or ()):
            raise ValueError(f"{public} is missing required label columns")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Unexpected column count on line {reader.line_num} of {public}")
            for key in ("label", "link"):
                if row[key] not in flags:
                    raise ValueError(f"Expected 1, 0 or an empty field for {key} on line {reader.line_num} of {public}")
                row[key] = flags[row[key]]
            count = row.pop("count")
            if not count.isdecimal() or int(count) < 1:
                raise ValueError(f"Invalid record count on line {reader.line_num} of {public}")
            yield row, int(count)


def analyze_dataset(root: Path, ds: dict) -> dict:
    name = ds["name"]
    folder = root / safe_name(name) / "final"
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8-sig"))
    metrics = summary["metrics"]
    review = ds["type"] == "amazon_review"
    eligible = {"REVIEW"} if review else {"MOVIE", "TV", "MIX"}
    tasks, codes, origins, types = Counter(), Counter(), Counter(), Counter()
    total = valid = n = positive = linked = 0
    for row, count in iter_labels(folder):
        total += count
        label = row["label"]
        if label is None:
            continue
        if type(label) is not bool:
            raise ValueError(f"Expected a boolean or null label in record {total} of {name}")
        valid += count
        task = row.get("task") or "None"
        tasks[task] += count
        if task not in eligible:
            continue
        n += count
        positive += count * label
        code = row.get("code") or "None"
        codes[code] += count
        if code == "S":
            linked += count * (row.get("link") is True)
            origins[row.get("origin") or "None"] += count
            types[row.get("type") or "None"] += count

    sent = ds["sample_size"]
    if not n or total > sent:
        raise ValueError(f"Check the input counts for {name} ({sent} submitted, {total} merged, {n} eligible)")
    for key, actual, expected in (
        ("dataset", name, summary["dataset"]),
        ("n_total", total, summary["n_total"]),
        ("n_valid", valid, summary["n_valid"]),
        ("n_agreed + n_disputed", total, summary["n_agreed"] + summary["n_disputed"]),
        ("n_task_qualified", n, metrics["n_task_qualified"]),
        ("task_qualified_positive", positive, metrics["task_qualified_positive"]),
    ):
        if actual != expected:
            raise ValueError(f"Recomputed {key} for {name} is {actual}, but the summary records {expected}")

    result = {
        "dataset": name,
        "n_sent": sent,
        "n_parse_failed": sent - total,
        "n_total": total,
        "n_valid": valid,
        "n_unresolved_review": total - valid,
        "n_task_excluded": valid - n,
        "n_qualified": n,
        "C_count": positive,
        "C_rate": rate(positive, n),
        "C_ci": wilson(positive, n),
        "two_model_agreement": rate(summary["n_agreed"], total),
        "n_agreed": summary["n_agreed"],
        "n_disputed": summary["n_disputed"],
        "adjudicator": summary.get("adjudicator"),
        "task_counts": tasks,
        "code_counts": codes,
    }
    if review:
        for code in ("B", "E", "H"):
            result[f"review_{code}"] = codes[code]
            result[f"review_{code}_rate"] = rate(codes[code], n)
        result["review_BE_rate"] = rate(codes["B"] + codes["E"], n)
        result["review_BEH_rate"] = rate(codes["B"] + codes["E"] + codes["H"], n)
    else:
        for key, count in (("S", codes["S"]), ("T", codes["T"]), ("L", linked)):
            result[f"{key}_count"] = count
            result[f"{key}_rate"] = rate(count, n)
        result["L_given_S"] = rate(linked, codes["S"])
        result["origin_counts_S"] = origins
        result["type_counts_S"] = types
    return result


def render_csv(results):
    # Include columns for both tasks. Sort dictionary keys so row order cannot affect the output.
    fields = list(dict.fromkeys(key for row in results for key in row))
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in results:
        writer.writerow({
            k: json.dumps(v, ensure_ascii=False, sort_keys=True) if isinstance(v, (dict, tuple)) else v
            for k, v in row.items()
        })
    return buffer.getvalue()


def render_report(results):
    lines = [
        "# Context annotation results", "",
        "Each dataset's denominator N counts records with a resolved label and an eligible task. "
        "Initial parse failures equal the configured sample size minus the number of records that entered the merge. "
        "The remaining exclusions cover unresolved adjudications and ineligible tasks.", "",
        "| Dataset | Submitted | Initial parse failures | Merged | Unresolved | Ineligible task | Eligible N |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(f"| {r['dataset']} | {r['n_sent']:,} | {r['n_parse_failed']:,} | {r['n_total']:,} | "
                     f"{r['n_unresolved_review']:,} | {r['n_task_excluded']:,} | {r['n_qualified']:,} |")

    reviews = [r for r in results if "review_B" in r]
    if reviews:
        lines.extend([
            "", "## Types of context in reviews", "",
            "N includes all resolved REVIEW records. B indicates a reason for choosing or buying a title, "
            "E a specific experience or plan, and H habitual use.", "",
            "| Dataset | N | B | B/N | E | E/N | H | H/N | (B+E+H)/N |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for r in reviews:
            lines.append(f"| {r['dataset']} | {r['n_qualified']:,} | {r['review_B']:,} | {pct(r['review_B_rate'])} | "
                         f"{r['review_E']:,} | {pct(r['review_E_rate'])} | {r['review_H']:,} | "
                         f"{pct(r['review_H_rate'])} | {pct(r['review_BEH_rate'])} |")

    dialogues = [r for r in results if "S_count" in r]
    if dialogues:
        lines.extend([
            "", "## Context disclosure and its connection to title selection in dialogues", "",
            "N includes all resolved MOVIE, TV and MIX records in each dataset. S counts dialogues in which the "
            "user describes a specific situation. L counts the subset of S in which the user explicitly connects "
            "that situation to a viewing choice. T counts dialogues that mention only timing. "
            "All three rates use N as the denominator.", "",
            "| Dataset | N | S | S/N | L | L/N | T | T/N | Positive labels − S − T |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for r in dialogues:
            delta = r["C_count"] - r["S_count"] - r["T_count"]
            lines.append(f"| {r['dataset']} | {r['n_qualified']:,} | {r['S_count']:,} | {pct(r['S_rate'])} | "
                         f"{r['L_count']:,} | {pct(r['L_rate'])} | {r['T_count']:,} | {pct(r['T_rate'])} | {delta:+d} |")

    lines.extend([
        "", "## Overall context prevalence and initial agreement", "",
        "C is the share of eligible records with a positive final binary label. The binary labels and detailed "
        "categories occasionally differ, so the report shows both counts. Initial agreement is the share of "
        "merged records for which both judges gave the same binary decision without requesting review.", "",
        "| Dataset | Positive labels | C | Wilson 95% confidence interval | Initial agreement | Sent for adjudication |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for r in results:
        low, high = r["C_ci"]
        lines.append(f"| {r['dataset']} | {r['C_count']:,} | {pct(r['C_rate'])} | {pct(low)}–{pct(high)} | "
                     f"{pct(r['two_model_agreement'])} | {r['n_disputed']:,} |")
    lines.extend(["", f"See the [summary table]({SUMMARY_FILE}) for task, category and disclosure source counts.", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(Path(__file__).with_name(CONFIG_FILENAME)))
    parser.add_argument("--output-dir", type=Path, help="Report directory (defaults to _shared under the results directory)")
    parser.add_argument("--check", action="store_true", help="Verify dataset summaries, the CSV and the report without writing files")
    args = parser.parse_args()
    cfg = load_config(args.config)
    # Resolve paths without creating directories when checking for missing inputs.
    root = resolve_path(cfg, cfg["project"]["output_dir"])
    out = args.output_dir or root / "_shared"
    names = [ds["name"] for ds in cfg["datasets"]]
    if not names or len(names) != len(set(names)):
        raise ValueError("The dataset list is empty or contains duplicate names")
    results = [analyze_dataset(root, ds) for ds in cfg["datasets"]]
    files = [
        (out / SUMMARY_FILE, render_csv(results), "utf-8-sig"),
        (out / REPORT_FILE, render_report(results), "utf-8"),
    ]
    if args.check:
        for path, text, encoding in files:
            if path.read_text(encoding=encoding) != text:
                raise ValueError(f"{path} differs from the results recomputed from label frequencies")
        print(f"Verified summaries for {len(results)} datasets, the CSV and the report.")
    else:
        out.mkdir(parents=True, exist_ok=True)
        for path, text, encoding in files:
            path.write_text(text, encoding=encoding, newline="\n")
            print(f"Wrote {path.name}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, EOFError, csv.Error) as exc:
        raise SystemExit(f"Analysis failed. {exc}") from exc
