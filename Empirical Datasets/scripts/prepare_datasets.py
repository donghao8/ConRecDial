#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prepare Reddit and Amazon samples and six dialogue datasets.

The script locates the project root automatically and stores full Reddit and Amazon
files in Origin. Use the dialogues command for complete dialogue datasets and the
samples command for the fixed Reddit and Amazon batches.
"""
import argparse
import ast
import collections
import csv
import json
import os
import random
import re
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

import judge_contextual_factor as judge

WORKSPACE = Path(__file__).resolve().parents[2]
ORIGIN = WORKSPACE / "Origin"
REDDIT = ORIGIN / "Reddit-Movie"
REDDIT_VERSIONS = ("reddit_movie_small_v1", "reddit_movie_large_v1")
REDDIT_REPOS = ("reddit_movie_raw", *REDDIT_VERSIONS)
REDDIT_SPLITS = ("train", "valid", "test")


# ============================================================================
# Download Reddit-Movie from Hugging Face
# ============================================================================
HF_MIRROR = "https://hf-mirror.com"
HF_OFFICIAL = "https://huggingface.co"
HF_MAX_WORKERS = 6


def _hf_manifest(repo: str) -> list[dict]:
    url = f"{HF_OFFICIAL}/api/datasets/ZhankuiHe/{repo}/tree/main?recursive=true"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=90) as resp:
        items = json.load(resp)
    return [f for f in items if f.get("type") == "file"]


def _hf_download_one(repo: str, f: dict) -> tuple[str, str, int]:
    rel = f["path"]
    expected = f["size"]
    folder = REDDIT / repo
    dest = (folder / rel).resolve()
    if repo not in REDDIT_REPOS or not dest.is_relative_to(folder):
        raise ValueError(f"Invalid download path {repo}/{rel}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == expected:
        return rel, "skip", expected
    partial = dest.with_name(dest.name + ".part")
    url = f"/datasets/ZhankuiHe/{repo}/resolve/main/{quote(rel)}?download=true"
    cmd = ["curl", "-fL", "--noproxy", "*", "--retry", "5", "--retry-delay", "3",
           "--connect-timeout", "30", "--max-time", "7200", "-sS", "-o", str(partial)]
    if partial.exists() and partial.stat().st_size < expected:
        cmd.extend(["-C", "-"])
    try:
        subprocess.run([*cmd, HF_MIRROR + url], check=True)
    except subprocess.CalledProcessError:
        subprocess.run([*cmd, HF_OFFICIAL + url], check=True)
    actual = partial.stat().st_size
    if actual != expected:
        raise RuntimeError(f"size mismatch for {repo}/{rel}: {actual} != {expected}")
    partial.replace(dest)
    return rel, "ok", actual


def cmd_download(args: argparse.Namespace) -> None:
    repos = list(dict.fromkeys(args.repos or REDDIT_REPOS))
    jobs = [(repo, f) for repo in repos for f in _hf_manifest(repo)]
    total = sum(f["size"] for _, f in jobs)
    print(f"[info] {len(jobs)} files, {total / 1024**3:.2f} GiB total", flush=True)
    done_bytes = 0
    failures = []
    with ThreadPoolExecutor(max_workers=HF_MAX_WORKERS) as pool:
        futures = {pool.submit(_hf_download_one, r, f): (r, f) for r, f in jobs}
        for fut in as_completed(futures):
            repo, f = futures[fut]
            try:
                rel, status, size = fut.result()
                done_bytes += size if status == "ok" else 0
                print(f"[{status}] {repo}/{rel} ({size / 1024**2:.1f} MiB)", flush=True)
            except Exception as exc:
                failures.append(f"{repo}/{f['path']}: {exc}")
                print(f"[FAIL] {repo}/{f['path']}: {exc}", flush=True)
    if failures:
        print(f"[error] {len(failures)} file(s) failed:", flush=True)
        for msg in failures:
            print("  " + msg, flush=True)
        raise SystemExit(1)
    print(f"[done] all files verified, {done_bytes / 1024**3:.2f} GiB newly downloaded", flush=True)

    # Fill in missing JSONL files. Use reddit-csv2jsonl --apply to rebuild existing ones.
    for repo in repos:
        if repo in REDDIT_VERSIONS:
            for split in REDDIT_SPLITS:
                src = REDDIT / repo / f"{split}.csv"
                if src.is_file() and not src.with_suffix(".jsonl").exists():
                    n = reddit_convert_one(src, apply=True)
                    print(f"  [convert] {repo}/{split}.jsonl ({n:,} rows)", flush=True)


# ============================================================================
# Convert Reddit v1 CSV files to JSONL
# ============================================================================
LIST_COLS = {"processed", "raw", "context_processed", "context_raw", "context_turn_ids"}
BOOL_COLS = {"is_seeker"}
INT_COLS = {"turn_order", "utc_time"}
FLOAT_COLS = {"upvotes"}


def _to_native(name: str, value: str):
    """Convert a CSV field to a native JSON value, keeping the original string if parsing fails."""
    if name in BOOL_COLS:
        return str(value).strip().lower() == "true"
    if name in INT_COLS:
        try:
            return int(float(value)) if value.strip() != "" else None
        except ValueError:
            return value
    if name in FLOAT_COLS:
        try:
            return float(value) if value.strip() != "" else None
        except ValueError:
            return value
    if name in LIST_COLS:
        s = value.strip()
        if s.startswith("[") or s.startswith("("):
            try:
                parsed = ast.literal_eval(s)
                if isinstance(parsed, (list, tuple)):
                    return list(parsed)
            except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
                pass
        return value
    return value


def reddit_convert_one(csv_path: Path, apply: bool) -> int:
    """Count CSV records and optionally replace the adjacent JSONL file atomically."""
    if not csv_path.resolve().is_relative_to(REDDIT):
        raise ValueError("Reddit conversion requires a CSV file under Origin/Reddit-Movie")
    csv.field_size_limit(max(csv.field_size_limit(), 64 * 1024**2))
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fin:
        reader = csv.reader(fin)
        header = next(reader, None)
        if not header:
            raise ValueError(f"Missing CSV header in {csv_path.name}")
        if not apply:
            return sum(1 for row in reader if row)
        n = 0
        temp = NamedTemporaryFile("w", encoding="utf-8", dir=csv_path.parent, delete=False)
        try:
            with temp as fout:
                for row in reader:
                    if not row:
                        continue
                    rec = {k: _to_native(k, v) for k, v in zip(header, row, strict=True)}
                    fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n += 1
            Path(temp.name).replace(csv_path.with_suffix(".jsonl"))
        finally:
            Path(temp.name).unlink(missing_ok=True)
    return n


def cmd_reddit_csv2jsonl(args: argparse.Namespace) -> None:
    print("Converting files in Origin/Reddit-Movie" if args.apply else "Counting records only. Use --apply to write JSONL files.")
    total = 0
    for ver in REDDIT_VERSIONS:
        for split in REDDIT_SPLITS:
            src = REDDIT / ver / f"{split}.csv"
            if not src.is_file():
                print(f"  Skipping missing file {ver}/{src.name}")
                continue
            n = reddit_convert_one(src, args.apply)
            total += n
            print(f"  {ver}/{src.name} contains {n:,} rows")
    print(f"Total of {total:,} rows")


# ============================================================================
# Build one record per conversation for six dialogue datasets
# ============================================================================
def _prep_pearl():
    rows = []
    for split in ("train", "valid", "test"):
        path = ORIGIN / "PEARL" / "dataset" / f"{split}.json"
        rows.extend(dict(r, split=split) for r in json.loads(path.read_bytes()))
    return rows


def _prep_distillrec():
    rows = []
    folder = ORIGIN / "DistillRecDial" / "dataset" / "DistillRecDial"
    for split in ("train", "valid", "test"):
        path = folder / f"Movies_and_TV_llama3.1_reserved_special_token_10_{split}.jsonl"
        rows.extend(dict(r, split=split, id=f"{split}:{i}") for i, r in enumerate(judge.iter_jsonl(path)))
    return rows


def _prep_redial():
    d = ORIGIN / "ReDial"
    rows = []
    for fn, split in [("train_data.jsonl", "train"), ("test_data.jsonl", "test")]:
        with (d / fn).open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                raw_mm = obj.get("movieMentions", {})
                if isinstance(raw_mm, list):
                    mm = {str(i): str(v) for i, v in enumerate(raw_mm)}
                elif isinstance(raw_mm, dict):
                    mm = {str(k): str(v) for k, v in raw_mm.items()}
                else:
                    mm = {}
                dialogue = []
                for m in obj["messages"]:
                    text = re.sub(r"@(\d+)", lambda x: "\u300a" + mm.get(x.group(1), x.group(1)) + "\u300b", m["text"])
                    role = "SEEKER" if m["senderWorkerId"] == obj["initiatorWorkerId"] else "RECOMMENDER"
                    dialogue.append(f"{role}: {text}")
                rows.append({
                    "data_id": f"ReDial-{obj['conversationId']}", "split": split,
                    "dialogue": dialogue, "n_turns": len(dialogue),
                    "movie_mentions": list(mm.values()),
                })
    return rows


def _prep_inspired():
    d = ORIGIN / "INSPIRED" / "data" / "dialog_data"
    rows = []
    for split in ["train", "dev", "test"]:
        groups = {}
        with (d / f"{split}.tsv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                groups.setdefault(r["dialog_id"], []).append(r)
        for did, rs in groups.items():
            dialogue, strategies = [], []
            for r in rs:
                role = "SEEKER" if r["speaker"] == "SEEKER" else "RECOMMENDER"
                dialogue.append(f"{role}: {r['text']}")
                if r.get("expert_label"):
                    strategies.append(r["expert_label"])
            rows.append({
                "data_id": f"INSPIRED-{did}", "split": split,
                "dialogue": dialogue, "n_turns": len(dialogue),
                "recommend_strategies": sorted(set(strategies)),
                "outcome": rs[-1].get("fine_label", ""),
            })
    return rows


def _prep_opendialkg():
    d = ORIGIN / "OpenDialKG"
    rows = []
    with (d / "opendialkg.csv").open(encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f)):
            dialogue = []
            for a in json.loads(r["Messages"]):
                if a.get("type") != "chat":
                    continue   # Graph traversal actions are separate from dialogue turns.
                role = "USER" if a.get("sender") == "user" else "ASSISTANT"
                dialogue.append(f"{role}: {a.get('message', '')}")
            rows.append({
                "data_id": f"OpenDialKG-{i}", "split": "all",
                "dialogue": dialogue, "n_turns": len(dialogue),
                "user_rating": r.get("User Rating", ""),
                "assistant_rating": r.get("Assistant Rating", ""),
            })
    return rows


def _prep_gorecdial():
    d = ORIGIN / "GoRecDial" / "raw_data"
    with (d / "mid2name_gorecdial.json").open(encoding="utf-8") as f:
        mid2name = json.load(f)

    def repl(u):
        return re.sub(r"MID(\d+)", lambda m: "\u300a" + mid2name.get(m.group(1), "MID" + m.group(1)) + "\u300b", u)

    rows = []
    for fn, split in [("train.json", "train"), ("test.json", "test")]:
        with (d / fn).open(encoding="utf-8") as f:
            recs = json.load(f)
        groups = {}
        for r in recs:
            groups.setdefault(r["dialog_num"], []).append(r)
        for did, rs in groups.items():
            last = max(rs, key=lambda r: len(r["context"]))
            turns = list(last["context"])
            final = rs[-1]["utterance"]
            if not turns or turns[-1] != final:
                turns.append(final)
            dialogue = []
            for i, u in enumerate(turns):
                role = "SEEKER" if i % 2 == 0 else "RECOMMENDER"
                dialogue.append(f"{role}: {repl(u)}")
            rows.append({
                "data_id": f"GoRecDial-{split}-{did}", "split": split,
                "dialogue": dialogue, "n_turns": len(dialogue),
                "intent": collections.Counter(r["intent"] for r in rs).most_common(1)[0][0],
            })
    return rows


DIALOGUES = {
    "PEARL": _prep_pearl, "DistillRecDial": _prep_distillrec,
    "ReDial": _prep_redial, "INSPIRED": _prep_inspired,
    "OpenDialKG": _prep_opendialkg, "GoRecDial": _prep_gorecdial,
}


# ============================================================================
# Preprocess Amazon Reviews 2023
# ============================================================================
AMAZON_SOURCE_DIR = ORIGIN / "Amazon-Reviews-2023" / "review_categories"
AMAZON_OUTPUT_DIR = ORIGIN / "Amazon-Movies-and-TV"
AMAZON_DEFAULT_CATEGORY = "Movies_and_TV"
AMAZON_PROGRESS_EVERY = 2_000_000


def _extract_amazon_category(category: str, source_dir: Path) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_& .-]*", category):
        raise ValueError("Enter a category name. Specify the input directory with --source-dir.")
    src_path = source_dir / f"{category}.jsonl"
    n_in = n_valid_user = n_valid_item = n_empty_text = 0
    t0 = time.monotonic()
    out_path = AMAZON_OUTPUT_DIR / f"{category}_reviews.jsonl"
    stats_path = AMAZON_OUTPUT_DIR / f"{category}_stats.json"
    if out_path.exists() or stats_path.exists():
        raise FileExistsError(f"Reviews or statistics for {category} already exist in Origin/Amazon-Movies-and-TV. No files were overwritten.")
    if not src_path.is_file():
        raise FileNotFoundError(f"Cannot find {src_path.name}. Set --source-dir to the directory containing the original Amazon reviews.")
    # Use orjson when available to speed up large imports.
    try:
        from orjson import dumps, loads
    except ImportError:
        loads = json.loads

        def dumps(record):
            return json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    AMAZON_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with src_path.open("rb") as fin, out_path.open("xb") as fout:
        for line in fin:
            n_in += 1
            r = loads(line)
            user_id = r.get("user_id")
            if not user_id:
                continue
            n_valid_user += 1
            item_id = r.get("parent_asin") or r.get("asin")
            if not item_id:
                continue
            n_valid_item += 1
            text = r.get("text") or ""
            if not text:
                n_empty_text += 1
            rec = {
                "user_id": user_id, "item_id": item_id, "asin": r.get("asin", ""),
                "rating": r.get("rating"), "timestamp": r.get("timestamp"),
                "title": r.get("title", ""), "text": text,
            }
            fout.write(dumps(rec) + b"\n")
            if n_in % AMAZON_PROGRESS_EVERY == 0:
                rate = n_in / max(time.monotonic() - t0, 1e-6)
                print(f"  Processed {n_in:,} rows at {rate:,.0f} rows/s", flush=True)
    stats = {
        "category": category, "source_file": src_path.name,
        "source_size_bytes": src_path.stat().st_size,
        "output_file": out_path.relative_to(WORKSPACE).as_posix(),
        "total_lines": n_in, "kept": n_valid_item,
        "dropped_no_user": n_in - n_valid_user,
        "dropped_no_item": n_valid_user - n_valid_item,
        "empty_text": n_empty_text,
        "elapsed_seconds": round(time.monotonic() - t0, 1),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    with stats_path.open("x", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    return stats


def cmd_amazon(args: argparse.Namespace) -> None:
    source = args.source_dir or os.environ.get("AMAZON_REVIEWS_SOURCE_DIR") or AMAZON_SOURCE_DIR
    source_dir = (WORKSPACE / Path(source).expanduser()).resolve()
    print(f"[Amazon Reviews 2023] Processing {args.category}", flush=True)
    stats = _extract_amazon_category(args.category, source_dir)
    print("\n===== Complete =====")
    for k in ("total_lines", "kept", "dropped_no_user", "dropped_no_item",
              "empty_text", "elapsed_seconds", "output_file"):
        print(f"{k}: {stats[k]}")


_ENCODING_HINT = re.compile(r"[âÃ][\u0080-\u00bf€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œž¡-¿]")
_CP1252 = str.maketrans({bytes([i]).decode("cp1252"): chr(i) for i in range(128, 160)
                         if i not in (129, 141, 143, 144, 157)})


def _fix_encoding(text):
    if _ENCODING_HINT.search(text):
        try:
            return text.translate(_CP1252).encode("latin1").decode("utf-8")
        except UnicodeError:
            pass
    return text


def _reddit_batch(ds, paths):
    ids = list(dict.fromkeys(r["conv_id"] for p in paths for r in judge.iter_jsonl(p)))
    random.Random(ds["random_seed"]).shuffle(ids)
    selected = {}
    for cid in ids:
        thread = re.sub(r"_\d+/\d+$", "", cid)
        selected.setdefault(thread, cid)
        if len(selected) == ds["sample_size"]:
            break
    turns = {cid: [] for cid in selected.values()}
    files = collections.defaultdict(list)
    for path, rel in zip(paths, ds["source_files"], strict=True):
        for line, row in enumerate(judge.iter_jsonl(path), 1):
            cid = row["conv_id"]
            raw = row["raw"]
            if cid not in turns or not isinstance(raw, list) or len(raw) < 2:
                continue
            if rel not in files[cid]:
                files[cid].append(rel)
            turn = {k: row[k] for k in ("turn_order", "turn_id", "user_id", "is_seeker", "utc_time", "upvotes")}
            text = str(raw[1])
            turn.update(role=str(raw[0]), text=_fix_encoding(text) if ds["fix_mojibake"] else text,
                        source_file=path.name, source_line=line)
            turns[cid].append(turn)
    meta = {}
    raw_root = REDDIT / "reddit_movie_raw" / "Reddit-Movie-large" / "subreddit"
    for path in sorted(raw_root.glob("*.jsonl")):
        for row in judge.iter_jsonl(path):
            for thread, post in (row.get("submission") or {}).items():
                if thread in selected:
                    meta[thread] = (post.get("subreddit"), _fix_encoding(str(post.get("title") or "")))
    for thread, cid in selected.items():
        dialogue = turns[cid]
        if not dialogue:
            raise ValueError("The Reddit sample contains an empty conversation")
        dialogue.sort(key=lambda t: t["turn_order"] if t["turn_order"] is not None else 10**9)
        sub, title = meta.get(thread, (None, None))
        record = dict(conv_id=cid, thread_id=thread, subreddit=sub, thread_title=title,
                      utc_time=dialogue[0]["utc_time"], n_turns=len(dialogue), turns=dialogue)
        yield cid, {"conv_id": cid, "files": files[cid]}, record


def _amazon_batch(ds, paths):
    """Preserve both batches in order. The original draws served as one-based line numbers."""
    path, = paths
    seed, size = ds["random_seed"], ds["sample_size"]
    with path.open("rb") as stream:
        n = sum(chunk.count(b"\n") for chunk in iter(lambda: stream.read(1 << 24), b""))
        if path.stat().st_size:
            stream.seek(-1, os.SEEK_END)
            n += stream.read(1) != b"\n"
    if not 0 < size < n:
        raise ValueError("The requested Amazon sample size exceeds the valid line range")
    first = sorted(i for i in random.Random(seed).sample(range(n), min(size, 2000)) if i > 0)
    chosen = set(first)
    rng = random.Random(seed)
    while len(chosen) < size:
        line = rng.randrange(n)
        if line > 0:
            chosen.add(line)
    order = first + sorted(chosen.difference(first))
    records = {}
    offset = 0
    with path.open("rb") as stream:
        for line, data in enumerate(stream, 1):
            if line in chosen:
                records[line] = (offset, judge.json_loads(data))
                if len(records) == size:
                    break
            offset += len(data)
    if len(records) != size:
        raise ValueError("The Amazon source file is missing sampled rows")
    for line in order:
        offset, record = records[line]
        yield f"{path.name}:{line}", dict(file=path.name, line_no=line, byte_offset=offset), record


SAMPLES = {"Reddit-Movie": _reddit_batch, "Amazon-Movies-and-TV": _amazon_batch}


def _sample_rows(cfg, ds):
    paths = [judge.resolve_path(cfg, p) for p in ds["source_files"]]
    rows, seen = [], set()
    for sid, locator, record in SAMPLES[ds["name"]](ds, paths):
        if not sid or sid in seen:
            raise ValueError(f"{ds['name']} contains an empty or duplicate sample ID")
        seen.add(sid)
        text, truncated = judge.truncate_text(judge.render_text(ds, record), ds.get("max_chars"))
        rows.append(dict(sample_id=sid, text=text, truncated=truncated, locator=locator, record=record))
    return rows


def cmd_inputs(args: argparse.Namespace) -> None:
    cfg = judge.load_config(Path(__file__).with_name(judge.CONFIG_FILENAME))
    for name in args.dataset or args.names:
        ds, = judge.pick_items(cfg["datasets"], [name], "dataset")
        path = judge.resolve_path(cfg, ds["file"])
        if path.exists() and not args.check:
            print(f"Skipping {name} because the input file already exists")
            continue
        if args.check and not path.is_file():
            raise SystemExit(f"Missing input file {ds['file']} for {name}")
        rows = _sample_rows(cfg, ds) if name in SAMPLES else DIALOGUES[name]()
        if len(rows) != ds["sample_size"]:
            raise ValueError(f"Expected {ds['sample_size']} rows for {name}, found {len(rows)}")
        if args.check:
            for i, (new, old) in enumerate(zip(rows, judge.iter_jsonl(path), strict=True), 1):
                if new != old:
                    fields = sorted(k for k in new.keys() | old.keys() if new.get(k) != old.get(k))
                    raise SystemExit(f"{ds['name']} has mismatched fields {fields} on line {i}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as out:
                for row in rows:
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{'Verified' if args.check else 'Wrote'} {len(rows):,} rows for {name}", flush=True)
        del rows


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = ap.add_subparsers(dest="command", required=True)
    download = sub.add_parser("download", help="Download Reddit files to Origin/Reddit-Movie")
    download.add_argument("repos", nargs="*", metavar="REPO",
                          help="Choose repositories to download. The default includes all of " + ", ".join(REDDIT_REPOS))
    download.set_defaults(run=cmd_download)

    convert = sub.add_parser("reddit-csv2jsonl", allow_abbrev=False,
                             help="Count records in the Reddit CSV files in Origin and optionally convert them to JSONL")
    convert.add_argument("--apply", action="store_true", help="Write JSONL files alongside the CSV files in Origin/Reddit-Movie")
    convert.set_defaults(run=cmd_reddit_csv2jsonl)

    for command, builders, help_text in (
        ("dialogues", DIALOGUES, "Build six dialogue datasets from the original splits"),
        ("samples", SAMPLES, "Build the fixed Reddit and Amazon samples"),
    ):
        parser = sub.add_parser(command, allow_abbrev=False, help=help_text)
        parser.add_argument("--dataset", action="append", choices=list(builders), help="Select a dataset. Repeat to select more than one.")
        parser.add_argument("--check", action="store_true", help="Rebuild in memory and compare every field without writing files")
        parser.set_defaults(run=cmd_inputs, names=tuple(builders))

    amazon = sub.add_parser("amazon", allow_abbrev=False, help="Preprocess a full Amazon Reviews 2023 category")
    amazon.add_argument("category", nargs="?", default=AMAZON_DEFAULT_CATEGORY,
                        help="Category filename without .jsonl (default Movies_and_TV)")
    amazon.add_argument("--source-dir", type=Path,
                        help="Original reviews directory. Defaults to AMAZON_REVIEWS_SOURCE_DIR, then "
                             "Origin/Amazon-Reviews-2023/review_categories. Relative paths start in the parent "
                             "of the directory that contains scripts/ and Results/.")
    amazon.set_defaults(run=cmd_amazon)

    args = ap.parse_args(argv)
    if args.command == "download" and set(args.repos).difference(REDDIT_REPOS):
        download.error("Choose from " + ", ".join(REDDIT_REPOS))
    args.run(args)


if __name__ == "__main__":
    main()
