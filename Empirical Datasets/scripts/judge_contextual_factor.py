#!/usr/bin/env python3
"""Annotate fixed samples with two models or adjudicate disagreements. Only the two initial annotators run by default."""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import signal
import socket
import sys
import time
import tomllib
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path
from urllib import error, request

try:
    import orjson  # Optional accelerator

    def json_loads(raw):
        return orjson.loads(raw)

except ImportError:  # pragma: no cover

    def json_loads(raw):
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        return json.loads(raw)


CONFIG_FILENAME = "config.toml"
RETRYABLE_STATUS = {408, 409, 425, 429}


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def safe_name(s: str) -> str:
    """Convert a model or dataset name into a safe filename component."""
    return re.sub(r"[^\w.-]+", "_", str(s)).strip("_") or "unnamed"


def sha16(obj) -> str:
    """Compute a fingerprint that changes when the prompt or parameters change."""
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def iter_jsonl(path: Path):
    with path.open("rb") as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                try:
                    yield json_loads(line)
                except ValueError as exc:
                    raise ValueError(f"Invalid JSON on line {i} of {path.name}") from exc


def load_only_ids(path: str | Path) -> list[str]:
    """Load the exported IDs, keeping the first occurrence of each ID in file order."""
    with Path(path).open(encoding="utf-8-sig") as f:
        ids = list(dict.fromkeys(line.strip() for line in f if line.strip()))
    if not ids:
        raise SystemExit(f"The --only-ids file {path} is empty")
    return ids


def write_json_atomic(path: Path, obj) -> None:
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


# =============================================================================
# Configuration
# =============================================================================
def load_config(path: str | Path) -> dict:
    path = Path(path)
    with path.open("rb") as f:
        cfg = tomllib.load(f)
    cfg["_root"] = path.parent / cfg["project"]["root"]
    cfg["_config_path"] = Path(os.path.relpath(path, cfg["_root"])).as_posix()
    for prompt in cfg["prompts"].values():
        check_prompt_config(prompt)
    return cfg


def prompt_for(cfg: dict, dataset: dict) -> dict:
    key = "review" if dataset["type"] == "amazon_review" else "dialogue"
    return cfg["prompts"][key]


def resolve_path(cfg: dict, path: str) -> Path:
    return cfg["_root"] / path


def dataset_dir(cfg: dict, name: str) -> Path:
    return resolve_path(cfg, cfg["project"]["output_dir"]) / safe_name(name)


def pick_items(items: list[dict], names: list[str] | None, kind: str) -> list[dict]:
    """Select models or datasets by name. Return all entries when no filter is given."""
    if not names:
        return items
    picked = []
    for name in names:
        exact = [it for it in items if it["name"] == name]
        fuzzy = [it for it in items if name.lower() in it["name"].lower()]
        hit = exact or fuzzy
        if not hit:
            raise SystemExit(f"Unknown {kind} '{name}'. Available names are {[it['name'] for it in items]}")
        if len(hit) > 1:
            raise SystemExit(f"'{name}' matches multiple {kind} entries {[it['name'] for it in hit]}. Use the full name.")
        picked.append(hit[0])
    return picked


# =============================================================================
# Prompt construction
# =============================================================================
# Both {{TEXT}} and {{input_text}} stand for the text to annotate.
PLACEHOLDER_RE = re.compile(r"\{\{\s*(TEXT|input_text|DATASET|SAMPLE_ID)\s*\}\}")
TEXT_PLACEHOLDER_RE = re.compile(r"\{\{\s*(?:TEXT|input_text)\s*\}\}")


def build_messages(prompt_cfg: dict, text: str, dataset_name: str, sample_id: str) -> list[dict]:
    """Combine the template and input text into messages for the chat completions API."""
    values = {"TEXT": text, "input_text": text, "DATASET": dataset_name, "SAMPLE_ID": sample_id}

    def render(tpl: str) -> str:
        # Substitute once so that placeholders inside the supplied text remain literal.
        return PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], tpl)

    system = render(prompt_cfg.get("system_prompt", "")).strip()
    user = render(prompt_cfg["user_template"]).strip()
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": user})
    return messages


def check_prompt_config(prompt_cfg: dict) -> None:
    if not TEXT_PLACEHOLDER_RE.search(prompt_cfg.get("user_template", "")):
        raise SystemExit("The prompt's user_template must include {{TEXT}} or {{input_text}} for the input text.")


# =============================================================================
# Parse model responses
# =============================================================================
_THINK_RE = re.compile(r"<think>.*?</think>\s*", flags=re.S)


def strip_think(s: str) -> str:
    """Remove any <think>...</think> blocks from the response."""
    s = _THINK_RE.sub("", s)
    if "<think>" in s and "</think>" not in s:  # Discard incomplete reasoning.
        s = s.split("<think>", 1)[0]
    return s.strip()


def _match_brace(s: str, start: int) -> int:
    """Find the closing brace paired with the opening brace at start, or return -1."""
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(s)):
        ch = s[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _repair_unescaped_quotes(text: str) -> str:
    """Repair string values that contain unescaped quotes copied from the source.

    Treat a quote before a closing brace or the next key as a delimiter. Escape embedded quotes.
    """
    out: list[str] = []
    in_str = False
    esc = False
    n = len(text)
    for i, ch in enumerate(text):
        if not in_str:
            out.append(ch)
            if ch == '"':
                in_str = True
            continue
        if esc:
            out.append(ch)
            esc = False
            continue
        if ch == "\\":
            out.append(ch)
            esc = True
            continue
        if ch == '"':
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            closes = False
            if j >= n or text[j] in "}:":
                closes = True
            elif text[j] == ",":
                k = j + 1
                while k < n and text[k] in " \t\r\n":
                    k += 1
                if k < n and text[k] == '"':
                    m = k + 1
                    while m < n and text[m] != '"':
                        m += 1
                    p = m + 1
                    while p < n and text[p] in " \t\r\n":
                        p += 1
                    if p < n and text[p] == ":":
                        closes = True
            if closes:
                in_str = False
                out.append(ch)
            else:
                out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return "".join(out)


def extract_json_object(s: str) -> dict | None:
    """Extract the first valid JSON object, allowing code fences, extra prose and unescaped quotes."""
    s = strip_think(s)
    start = s.find("{")
    while start != -1:
        end = _match_brace(s, start)
        if end != -1:
            raw = s[start : end + 1]
            try:
                obj = json.loads(raw)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                try:  # Retry after escaping quotes within string values.
                    obj = json.loads(_repair_unescaped_quotes(raw))
                    if isinstance(obj, dict):
                        return obj
                except json.JSONDecodeError:
                    pass
        # An unescaped quote can end the match early. Retry with the outermost braces.
        last = s.rfind("}")
        if last > start:
            try:
                obj = json.loads(_repair_unescaped_quotes(s[start : last + 1]))
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                pass
        start = s.find("{", start + 1)
    return None


def normalize_label(value, positive: set[str], negative: set[str]) -> bool | None:
    """Normalize boolean, numeric and configured text labels. Return None for unknown values."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value == 1:
            return True
        if value == 0:
            return False
        return None
    if isinstance(value, str):
        tok = value.strip().strip(".\u3002!\uff01").strip().lower()
        if tok in positive:
            return True
        if tok in negative:
            return False
    return None


def parse_response(content: str, out_cfg: dict) -> dict:
    """Parse a JSON response and distinguish requests for review from parsing failures."""
    positive = {str(t).lower() for t in out_cfg.get("positive", ["1", "true", "yes"])}
    negative = {str(t).lower() for t in out_cfg.get("negative", ["0", "false", "no"])}
    review = {str(t).lower() for t in out_cfg.get("review", ["review"])}
    result = {"label": None, "label_raw": None, "parse_ok": False, "review": False, "fields": {}}

    obj = extract_json_object(content or "")
    if obj is None:
        return result
    raw = obj.get(out_cfg.get("json_key", "label"))
    result["label_raw"] = raw
    token = raw.strip().strip(".\u3002!\uff01").strip().lower() if isinstance(raw, str) else None
    result["review"] = token in review
    if not result["review"]:
        result["label"] = normalize_label(raw, positive, negative)
    result["parse_ok"] = result["review"] or result["label"] is not None
    result["fields"] = {k: obj[k] for k in out_cfg.get("keep_keys", []) if k in obj}
    return result


# =============================================================================
# Standard-library client for the OpenAI-compatible chat completions API
# =============================================================================
class RetryableError(Exception):
    """Transient failure such as a timeout, a dropped connection, HTTP 429 or a server error."""


class FatalLLMError(Exception):
    """The service rejected the request. Retrying the same request will not help."""


def resolve_llm_settings(model_cfg: dict, defaults: dict) -> dict:
    """Merge inference settings without loading credentials during offline verification."""
    return {"extra_body": {}, **defaults, **model_cfg}


class LLMClient:
    def __init__(self, settings: dict):
        url_env, key_env = settings["url_env"], settings["key_env"]
        base = os.environ.get(url_env, "").strip().rstrip("/")
        if not base.startswith(("https://", "http://")):
            raise SystemExit(f"Set {url_env} to the model service's base URL")
        key = os.environ.get(key_env)
        if not key and settings.get("role") == "adjudicator":
            raise SystemExit(f"Set {key_env} to the adjudication service's API key")
        self.settings = dict(settings, base_url=base, api_key=key or "EMPTY")
        self.endpoint = base + "/chat/completions"
        handlers = [] if settings.get("use_proxy") else [request.ProxyHandler({})]
        self.opener = request.build_opener(*handlers)

    def ping(self, timeout: float = 10.0) -> list[str]:
        """Query GET /models and return the model IDs, or an empty list if the service lacks this endpoint."""
        base = self.settings["base_url"].rstrip("/")
        url = base if base.endswith("/models") else base + "/models"
        req = request.Request(url, headers={"Authorization": f"Bearer {self.settings['api_key']}"})
        try:
            with self.opener.open(req, timeout=timeout) as resp:
                payload = json_loads(resp.read())
        except error.HTTPError as e:
            if e.code in (404, 405, 501):  # Skip this check if the service does not implement /models.
                return []
            raise
        return [str(m.get("id")) for m in (payload.get("data") or []) if isinstance(m, dict)]

    def chat(self, messages: list[dict]) -> dict:
        body = {
            "model": self.settings["model"],
            "messages": messages,
            "temperature": self.settings["temperature"],
            "max_tokens": self.settings["max_tokens"],
            "seed": self.settings.get("seed"),
        }
        body.update(self.settings["extra_body"])  # Pass model-specific options through unchanged.
        req = request.Request(
            self.endpoint,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.settings['api_key']}",
            },
            method="POST",
        )
        with self.opener.open(req, timeout=self.settings["timeout_seconds"]) as resp:
            payload = json_loads(resp.read())

        if not payload.get("choices"):
            raise RetryableError(f"The service returned no choices. Response excerpt {str(payload)[:300]}")
        message = payload["choices"][0].get("message") or {}
        content = message.get("content")
        if isinstance(content, list):  # Some services split message content into segments.
            content = "".join(seg.get("text", "") for seg in content if isinstance(seg, dict))
        content = content or ""
        if not strip_think(content) and message.get("reasoning_content"):
            content = message["reasoning_content"]  # Some services put the final answer in this field.
        usage = payload.get("usage") or {}
        return {
            "content": content,
            "finish_reason": payload["choices"][0].get("finish_reason"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
        }

    def chat_with_retry(self, messages: list[dict]) -> dict:
        last_err: Exception | None = None
        for attempt in range(self.settings["max_retries"] + 1):
            try:
                return self.chat(messages)
            except error.HTTPError as e:
                detail = ""
                try:
                    detail = e.read().decode("utf-8", errors="replace")[:500]
                except Exception:
                    pass
                if e.code in RETRYABLE_STATUS or e.code >= 500:
                    last_err = RetryableError(f"HTTP {e.code}: {detail}")
                else:
                    raise FatalLLMError(f"HTTP {e.code}: {detail}") from e
            except (error.URLError, socket.timeout, TimeoutError, http.client.HTTPException,
                    ConnectionError, OSError) as e:
                last_err = RetryableError(f"Connection failed with {e!r}")
            except ValueError as e:  # The service returned invalid JSON.
                last_err = RetryableError(f"Could not parse the response ({e!r})")
            if attempt < self.settings["max_retries"]:
                # Give the quota window more time to reset after a rate limit response.
                if isinstance(last_err, RetryableError) and "429" in str(last_err):
                    wait = min(15.0 * (attempt + 1), 60.0)
                else:
                    wait = min(2.0 * (2**attempt), 30.0)
                log(f"Attempt {attempt + 1} failed ({last_err}). Retrying in {wait:.0f}s.")
                time.sleep(wait)
        raise RetryableError(f"Request failed after {self.settings['max_retries']} retries ({last_err})")





_LLAMA_HEADER_RE = re.compile(r"<\|start_header_id\|>(user|assistant|system)<\|end_header_id\|>")


def parse_llama_dialogue(text: str) -> list[tuple[str, str]]:
    """Parse a Llama 3.1 Instruct conversation into pairs of roles and messages.

    Keep user and assistant turns. The system message only describes the recommender's role.
    """
    parts = _LLAMA_HEADER_RE.split(text or "")
    turns: list[tuple[str, str]] = []
    for i in range(1, len(parts) - 1, 2):
        role = parts[i]
        if role == "system":
            continue
        content = parts[i + 1].split("<|eot_id|>")[0].strip()
        # Remove any remaining reserved control tokens from the message text.
        content = re.sub(r"<\|reserved_special_token_\d+\|>\s*", "", content).strip()
        if content:
            turns.append((role, content))
    return turns


# =============================================================================
# Samples and identifiers
# =============================================================================
def truncate_text(text: str, max_chars: int | None) -> tuple[str, bool]:
    if max_chars and len(text) > max_chars:
        return text[:max_chars] + "\n[... TRUNCATED ...]", True
    return text, False


def render_text(ds_cfg: dict, record: dict) -> str:
    """Render one record as the plain text sent to the model.

    Reddit's first post already includes its title. USER denotes the seeker and
    SYSTEM denotes the recommender, following the source dataset's role names.
    Amazon uses TITLE for the review title and TEXT for its body.
    PEARL includes all nonempty turns in one sample and omits persona and movie metadata.
    DistillRecDial restores USER and ASSISTANT prefixes from the Llama 3.1 template.
    It omits the system prompt and the target, named_items and scenario fields.
    """
    scope = ds_cfg.get("text_scope", "conversation")
    lines: list[str] = []
    if ds_cfg.get("type") == "reddit_movie":
        turns = record["turns"][:1] if scope == "first_turn" else record["turns"]
        for t in turns:
            lines.append(f"{t['role']}: {t['text']}")
    elif ds_cfg.get("type") == "pearl_conversation":
        # Join the nonempty turns from one conversation.
        # Preserve the original speaker prefixes.
        for turn in record.get("dialogue", []):
            if turn and turn.strip():
                lines.append(turn.strip())
    elif ds_cfg.get("type") == "distillrec_conversation":
        # Extract user and assistant turns from the Llama 3.1 Instruct template.
        # Omit system instructions and item tokens.
        for role, content in parse_llama_dialogue(record.get("text", "")):
            lines.append(f"{'USER' if role == 'user' else 'ASSISTANT'}: {content}")
    else:  # amazon_review
        title, text = str(record.get("title") or ""), str(record.get("text") or "")
        if scope == "title_and_text" and title:
            lines.append(f"TITLE: {title}")
            lines.append(f"TEXT: {text}")
        else:
            lines.append(text)
    return "\n".join(lines).strip()


def content_fingerprint(ds: dict) -> str:
    fields = ("name", "type", "text_scope", "max_chars", "fix_mojibake")
    return sha16({k: ds.get(k) for k in fields})


def get_samples(cfg: dict, ds: dict) -> list[dict]:
    """Read a fixed batch or a full dialogue dataset in its original order with the original IDs."""
    path = resolve_path(cfg, ds["file"])
    if not path.is_file():
        raise SystemExit(f"Missing local data file {ds['file']}. Run analyze.py --check to verify the public data.")
    samples, seen = [], set()
    for row in iter_jsonl(path):
        if ds["type"] in ("amazon_review", "reddit_movie"):
            sample = {k: row[k] for k in ("sample_id", "text", "truncated")}
        else:
            # Four other datasets used the PEARL ID prefix in the original annotations.
            sid = (f"DistillRecDial:{row['id']}" if ds["type"] == "distillrec_conversation"
                   else f"PEARL:{row['data_id']}")
            text, truncated = truncate_text(render_text(ds, row), ds.get("max_chars"))
            sample = {"sample_id": sid, "text": text, "truncated": truncated}
        sid = sample["sample_id"]
        if not sid or sid in seen:
            raise ValueError(f"{ds['name']} contains an empty or duplicate sample ID")
        seen.add(sid)
        samples.append(sample)
    if len(samples) != ds["sample_size"]:
        raise ValueError(f"Expected {ds['sample_size']} rows for {ds['name']}, found {len(samples)}")
    return samples


def input_digest(samples) -> str:
    """Hash the ordered inputs independently of file layout, line endings and private metadata."""
    digest = hashlib.sha256()
    for sample in samples:
        row = [sample["sample_id"], sample["text"], sample["truncated"]]
        digest.update((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
    return digest.hexdigest()


def judge_one(client: LLMClient, prompt_cfg: dict, out_cfg: dict, model_cfg: dict, ds_name: str,
              sample: dict) -> dict:
    messages = build_messages(prompt_cfg, sample["text"], ds_name, sample["sample_id"])
    t0 = time.perf_counter()
    resp = client.chat_with_retry(messages)
    parsed = parse_response(resp["content"], out_cfg)
    row = {
        "sample_id": sample["sample_id"],
        "dataset": ds_name,
        "model": model_cfg["name"],
        "model_release": model_cfg.get("release"),
        "label": parsed["label"],            # Null indicates a parsing failure or a request for review.
        "label_raw": parsed["label_raw"],
        "parse_ok": parsed["parse_ok"],
        "review": parsed.get("review", False),  # Code A flags a request for review.
        "finish_reason": resp.get("finish_reason"),
        "response": resp["content"],
        "prompt_tokens": resp.get("prompt_tokens"),
        "completion_tokens": resp.get("completion_tokens"),
        "latency_ms": round((time.perf_counter() - t0) * 1000),
        "finished_at": now_iso(),
    }
    row.update(parsed["fields"])  # Keep the extra fields specified in the prompt's output.keep_keys.
    return row


# Only inference parameters that affect model output belong in the fingerprint.
# Endpoint, timeout, retry, concurrency and proxy settings may change between runs.
OUTPUT_RELEVANT_KEYS = ("model", "temperature", "max_tokens", "seed", "extra_body")


def judgment_fingerprint(prompt: dict, settings: dict, sample_key) -> str:
    """Fingerprint the prompt, output-related inference settings and sample definition."""
    return sha16({
        "prompt": prompt,
        "llm": {k: settings.get(k) for k in OUTPUT_RELEVANT_KEYS},
        "sample": sample_key,
    })


def archive_stem(stem: str, folder: Path) -> Path:
    archive = folder / "_archive"
    archive.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for path in folder.glob(f"{stem}.*"):
        if path.parent != folder:
            continue
        path.replace(archive / f"{path.stem}.{stamp}{path.suffix}")
    return archive


def summarize_results(result_path: Path) -> tuple[int, int, int, int]:
    """Return counts of all rows, positive labels, parsing failures and requests for review."""
    n_all = n_pos = n_bad = n_review = 0
    for row in iter_jsonl(result_path):
        n_all += 1
        if row.get("label") is True:
            n_pos += 1
        elif row.get("review"):
            n_review += 1
        elif row.get("label") is not False:
            n_bad += 1
    return n_all, n_pos, n_bad, n_review


def log_summary(title: str, result_path: Path) -> None:
    """Report cumulative counts and the positive rate across all batches."""
    if not result_path.is_file():  # All requests failed or the batch stopped before the first successful result.
        return
    n_all, n_pos, n_bad, n_review = summarize_results(result_path)
    if not n_all:
        return
    line = f"{title} Total of {n_all:,} records with {n_pos:,} positive labels"
    if n_pos:
        p = n_pos / n_all
        line += f" ({p:.1%}, approximate 95% confidence interval +/- {1.96 * (p * (1 - p) / n_all) ** 0.5:.1%})"
    if n_review:
        line += f", {n_review:,} pending review"
    log(line + (f", {n_bad:,} unparsed" if n_bad else ""))


def run_judgment(cfg: dict, args, model_cfg: dict, ds_cfg: dict,
                 samples: list[dict], show_prompts: bool = True) -> str:
    title = f"[{model_cfg['name']} / {ds_cfg['name']}]"
    prompt_cfg = prompt_for(cfg, ds_cfg)
    tasks = samples
    # Process only the requested sample IDs in the order specified by the file.
    only_ids = load_only_ids(args.only_ids) if args.only_ids else None
    if model_cfg.get("role") == "adjudicator" and not only_ids and not args.dry_run:
        raise SystemExit(
            f"{model_cfg['name']} only adjudicates disagreements and requests for review.\n"
            f"  Use --only-ids with the disagreements.txt file from the comparison step.")
    if only_ids:
        known = {s["sample_id"]: s for s in samples}
        missing = [sid for sid in only_ids if sid not in known]
        if missing:
            raise SystemExit(f"The --only-ids file contains {len(missing):,} unknown IDs, including {missing[:3]}. "
                             f"Check that it belongs to this dataset.")
        tasks = [known[sid] for sid in only_ids]
    if args.limit:
        tasks = tasks[:args.limit]

    if args.dry_run:
        if not show_prompts:
            log("  Skipping the identical prompt already shown for the previous model.")
            return "done"
        show = tasks[: (args.limit or 3)]
        for i, s in enumerate(show, 1):
            print(f"\n{'=' * 30} Sample {i}/{len(show)}  sample_id={s['sample_id']} {'=' * 30}")
            for m in build_messages(prompt_cfg, s["text"], ds_cfg["name"], s["sample_id"]):
                print(f"--- [{m['role']}] ---\n{m['content']}")
        print(f"\nDry run with {len(tasks):,} selected samples. No model requests were sent.")
        return "done"

    settings = resolve_llm_settings(model_cfg, cfg.get("llm_defaults", {}))
    sample_key = content_fingerprint(ds_cfg)
    if only_ids:
        sample_key = sha16({"sample": sample_key, "subset": sorted(only_ids)})
    fingerprint = judgment_fingerprint(prompt_cfg, settings, sample_key)
    stem = f"{safe_name(model_cfg['name'])}__{safe_name(ds_cfg['name'])}"
    folder = dataset_dir(cfg, ds_cfg["name"]) / "judgments"
    folder.mkdir(parents=True, exist_ok=True)
    result_path, meta_path = folder / f"{stem}.jsonl", folder / f"{stem}.meta.json"
    old_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    stale = result_path.exists() and old_meta.get("fingerprint") != fingerprint
    if stale and not args.restart:
        raise SystemExit(
            f"{title} The saved fingerprint differs from the current prompt, model settings or sample definition.\n"
            f"  Existing results are in {result_path.name}.\n"
            f"  Use --restart to move those results to _archive and run with the new settings."
        )
    done = set() if stale else ({row["sample_id"] for row in iter_jsonl(result_path)} if result_path.exists() else set())
    todo = [s for s in tasks if s["sample_id"] not in done]
    log(f"  Selected {len(tasks):,} records, {len(tasks) - len(todo):,} complete, {len(todo):,} pending, "
        f"{args.workers} workers")
    if not todo:
        log(f"{title} All selected records are complete. No model requests are needed.")
        log_summary(title, result_path)
        return "done"

    client = LLMClient(settings)
    # Check the service and model ID before archiving any previous results.
    # A failed check skips only this model and dataset combination.
    try:
        served = client.ping()
    except Exception as e:
        log(f"{title} Cannot reach the model service ({type(e).__name__}). Check {settings['url_env']}.")
        return "skipped"
    if served and settings["model"] not in served:
        log(f"{title} Skipping model {settings['model']}. The service offers {served}.\n"
            f"  Set the model field in the configuration to one of the listed IDs.")
        return "skipped"
    log(f"  The service is ready for model {settings['model']}.")

    if stale:
        archive_stem(stem, folder)
        log("  The settings changed. Previous results were moved to _archive.")
        old_meta = {}
    meta = dict(old_meta)  # Preserve the previous run's statistics when resuming.
    meta.update({
        "model": model_cfg["name"], "model_release": model_cfg.get("release"),
        "dataset": ds_cfg["name"], "fingerprint": fingerprint,
        "api_model": settings["model"],
        "sample_file": Path(ds_cfg["file"]).name, "n_samples": len(samples), "last_run_limit": args.limit,
        "started_at": old_meta.get("started_at") or now_iso(), "config": str(cfg["_config_path"]),
    })
    if only_ids:
        meta.update({"subset_ids_file": Path(args.only_ids).name, "subset_n_ids": len(only_ids)})
    write_json_atomic(meta_path, meta)

    out_cfg = prompt_cfg["output"]
    stats, failed = Counter(), []
    t_start = time.time()
    log_every = max(args.log_every, 1)

    executor = ThreadPoolExecutor(max_workers=args.workers)
    window = max(args.workers * 4, 64)  # Limit the number of requests queued at once.
    queue = iter(todo)
    pending: dict = {}  # future -> sample
    interrupted = False
    fout = None

    def fill() -> None:
        while len(pending) < window:
            s = next(queue, None)
            if s is None:
                return
            pending[executor.submit(judge_one, client, prompt_cfg, out_cfg, model_cfg, ds_cfg["name"], s)] = s

    def collect(fut, sample: dict) -> None:
        """Collect one completed request and write its result on the main thread."""
        nonlocal fout
        try:
            row = fut.result()
        except (RetryableError, FatalLLMError) as e:
            failed.append({"sample_id": sample["sample_id"], "error": str(e)[:1000]})
            return
        except Exception as e:  # Record unexpected errors and continue with the remaining samples.
            failed.append({"sample_id": sample["sample_id"], "error": f"Internal error ({e!r})"[:1000]})
            return
        if fout is None:  # Create the file only after the first successful response.
            fout = open(result_path, "a", encoding="utf-8")
        fout.write(json.dumps(row, ensure_ascii=False) + "\n")
        fout.flush()
        stats["label_true"] += row["label"] is True
        stats["label_false"] += row["label"] is False
        stats["review"] += bool(row.get("review"))
        stats["unparsed"] += (row["label"] is None and not row.get("review"))

    def report(n: int) -> None:
        rate = n / max(time.time() - t_start, 1e-6)
        eta = (len(todo) - n) / rate if rate else 0
        left = f"{eta / 3600:.1f} h" if eta >= 3600 else f"{eta / 60:.1f} min"
        log(f"  Processed {n:,}/{len(todo):,} at {rate:.2f} records/s. Estimated time left {left}.")

    n_done = 0
    try:
        fill()
        while pending:
            for fut in wait(pending, return_when=FIRST_COMPLETED).done:
                collect(fut, pending.pop(fut))
                n_done += 1
                if n_done % log_every == 0:
                    report(n_done)
            fill()
        if n_done % log_every:  # Report any progress since the last scheduled update.
            report(n_done)
    except KeyboardInterrupt:
        interrupted = True
        log("  Interrupt received. Stopping...")
        for fut in list(pending):  # Save completed results so they need no further requests.
            if fut.done() and not fut.cancelled():
                try:
                    collect(fut, pending[fut])
                except Exception:
                    pass
    finally:
        executor.shutdown(wait=False, cancel_futures=interrupted)
        if fout is not None:
            fout.close()

    elapsed = time.time() - t_start
    if failed:
        fail_path = folder / f"{stem}.failed.json"
        write_json_atomic(fail_path, failed)
    log(f"{title} {'Paused' if interrupted else 'Finished'} after {n_done:,} requests, "
        f"{len(failed):,} failed, elapsed time {elapsed / 60:.1f} min")
    log(f"  Positive {stats['label_true']:,} | Negative {stats['label_false']:,} | Pending review {stats['review']:,} | Unparsed {stats['unparsed']:,}")
    if failed:
        log(f"  See {stem}.failed.json for failures. Repeat this command to retry missing records.")
    log(f"  Results file {result_path.name}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta.update({"last_run_at": now_iso(),
                 "last_run_new": n_done,
                 "last_run_failed": len(failed), "interrupted": interrupted})
    write_json_atomic(meta_path, meta)
    log_summary(title, result_path)
    return "interrupted" if interrupted else ("skipped" if failed else "done")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default=str(Path(__file__).with_name(CONFIG_FILENAME)), help="Path to the TOML configuration file")
    p.add_argument("--model", action="append", help="Select a model by name. Repeat to select multiple models. Defaults to both initial annotators.")
    p.add_argument("--dataset", action="append", help="Select a dataset by name. Repeat to select multiple datasets. Defaults to all configured datasets.")
    p.add_argument("--workers", type=int, help="Concurrent requests (defaults to llm_defaults.concurrency)")
    p.add_argument("--limit", type=int, help="Process only the first N selected samples")
    p.add_argument("--log-every", type=int, default=50, help="Report progress every N records")
    p.add_argument("--only-ids", help="Read one sample ID per line from a file such as disagreements.txt. "
                                       "Required for adjudication.")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview prompts and sample text without calling any model")
    mode.add_argument("--check-inputs", action="store_true",
                      help="Verify each selected dataset against the reference input checksum without calling any model")
    p.add_argument("--restart", action="store_true", help="Archive previous results in _archive and start over if the fingerprint has changed")
    mode.add_argument("--list", action="store_true", help="List configured models and datasets, then exit")
    return p.parse_args(argv)


def main(argv=None) -> None:
    for stream in (sys.stdout, sys.stderr):  # Use UTF-8 on Windows consoles.
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = parse_args(argv)
    if hasattr(signal, "SIGBREAK"):  # Handle Ctrl+Break like Ctrl+C on Windows.
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    cfg = load_config(args.config)
    models, datasets = cfg.get("models", []), cfg.get("datasets", [])
    if args.list:
        print("Models")
        for m in models:
            print(f"  - {m['name']:<16} release={m.get('release', '-')}  model={m.get('model', '-')}")
        print("Datasets")
        for d in datasets:
            print(f"  - {d['name']:<24} type={d.get('type', '-')}  sample_size={d.get('sample_size', '-')}")
        return
    if not models or not datasets:
        raise SystemExit("The configuration requires both [[models]] and [[datasets]] sections.")
    if args.check_inputs:
        if args.limit is not None or args.only_ids:
            raise SystemExit("--check-inputs requires the complete input for each selected dataset.")
        for ds in pick_items(datasets, args.dataset, "dataset"):
            actual = input_digest(get_samples(cfg, ds))
            if actual != ds.get("input_sha256"):
                raise SystemExit(f"{ds['name']} differs from the reference inputs. Observed SHA-256 {actual}")
            print(f"{ds['name']}  Verified {ds['sample_size']:,} ordered inputs")
        return
    args.workers = max(1, args.workers or cfg["llm_defaults"]["concurrency"])
    selected = (pick_items(models, args.model, "model") if args.model
                else [m for m in models if m.get("role") != "adjudicator"])
    if args.only_ids and (not args.dataset or len(args.dataset) != 1):
        raise SystemExit("Use --only-ids with exactly one --dataset")
    skipped = []
    for ds in pick_items(datasets, args.dataset, "dataset"):
        samples = get_samples(cfg, ds)
        for i, model in enumerate(selected):
            status = run_judgment(cfg, args, model, ds, samples, show_prompts=(i == 0))
            if status == "interrupted":
                raise SystemExit("Run interrupted. Repeat the same command to resume.")
            if status == "skipped":
                skipped.append(f"{model['name']} / {ds['name']}")
    if skipped:
        raise SystemExit("Incomplete annotations for " + ", ".join(skipped))


if __name__ == "__main__":
    main()
