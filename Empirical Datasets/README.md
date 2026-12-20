# Viewing context in movie recommendations

How often do people describe the circumstances of a viewing choice? This study annotates seven dialogue datasets and one review dataset. It distinguishes a specific situation, a mention of timing, and an explicit connection between a situation and a choice. A separate rubric covers retrospective reviews.

**Public release.** The eight count tables and summaries are sufficient to verify the reported results offline. The complete source texts, saved judgments, and evidence excerpts stay with the original data holders or in the research workspace. Reannotating the source datasets requires separate downloads and model access.

[Results report](Results/_shared/report.md) · [Summary CSV](Results/_shared/summary.csv) · [Model settings and both prompts](scripts/config.toml)

| Goal | Required files | Start here |
|---|---|---|
| Recompute the published tables offline | Eight pairs of `label_counts.csv` and `summary.json`, plus the scripts and reference tables | [Verify the results](#verify-the-results) |
| Check the original annotation inputs | Source datasets or prepared inputs | [Download the datasets](#download-the-datasets) |
| Audit the decisions without new model calls | Prepared inputs, saved judgments, metadata and final results | [Audit saved decisions](#audit-saved-decisions) |
| Run the experiment again | Source datasets and three compatible model services | [Create a separate run](#create-a-separate-run) |

## Verify the results

Use **Python 3.11 or later** with UTF-8 support. The scripts use the standard library. The optional `orjson` package speeds up large JSON reads. Start in the directory containing this README, `scripts/` and `Results/`. On Windows, substitute `py -3.12` for `python` if needed.

```bash
python --version
python -B scripts/analyze.py --check
```

The expected message is `Verified summaries for 8 datasets, the CSV and the report.` This check needs no network access or API key. It reads `final_labels.jsonl` when present and otherwise uses the public category counts. Each combination contributes its recorded frequency. It checks the record counts and eligible positives against the per-dataset summaries, then compares the recomputed table and report with the reference files. To write a separate copy, run `python -B scripts/analyze.py --output-dir comparison`.

The reference run submitted **231,661** records. Initial parsing failed for 101. Of the 231,560 remaining records, 214,367 received matching decisions and 17,193 went to adjudication. Two remained unresolved. Task filtering excluded another 11,873 records, leaving 219,685 eligible records across the eight datasets. Each reported rate uses its own dataset's denominator.

## Create a separate run

Keep the reference results intact. For a fresh run, create an empty sibling directory such as `Replication/`, copy only `scripts/` into it, and work from there. This also keeps the original saved judgments out of the resume logic. The following commands work in Bash and PowerShell when run from the reference directory.

```bash
python -B -c "import shutil; shutil.copytree('scripts', '../Replication/scripts')"
cd ../Replication
python -B scripts/judge_contextual_factor.py --list
```

The copy command stops if the destination scripts directory already exists. Keep the full sources in a sibling directory named `Origin`. Both the reference directory and a fresh run can use the same sources.

```text
workspace/
  Origin/                 # Full sources and intermediate files
  Empirical Datasets/     # Reference scripts, labels and tables
  Replication/            # Working directory for a new run
    scripts/
    Results/              # Created during annotation
```

## Download the datasets

The paths in this table start at **`../Origin/`**. Preserve the file names and split order. If a download contains a repository or archive wrapper, copy the specified files into the indicated directory. Use the original files to preserve the published splits and row order. Check each provider's terms before downloading, redistributing or submitting text to an external service.

| Dataset | Source files and download links | Destination under `Origin/` | Submitted |
|---|---|---|---:|
| Reddit-Movie | [Small v1](https://huggingface.co/datasets/ZhankuiHe/reddit_movie_small_v1/tree/main) provides `train.csv`, `valid.csv` and `test.csv`. [Raw posts](https://huggingface.co/datasets/ZhankuiHe/reddit_movie_raw) provide thread metadata. | `Reddit-Movie/reddit_movie_small_v1/` and `Reddit-Movie/reddit_movie_raw/` | 18,076 |
| Amazon-Movies-and-TV | [Amazon Reviews 2023, Movies and TV](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/blob/main/raw/review_categories/Movies_and_TV.jsonl). Download the full review file `Movies_and_TV.jsonl`. | `Amazon-Reviews-2023/review_categories/` | 100,000 |
| PEARL | [LangAGI-Lab/pearl files](https://huggingface.co/datasets/LangAGI-Lab/pearl/tree/main). Use the JSON arrays `train.json`, `valid.json`, `test.json`. | `PEARL/dataset/` | 57,277 |
| DistillRecDial | [swap-uniba/DistillRecDial](https://huggingface.co/datasets/swap-uniba/DistillRecDial). Under **Files**, open `DistillRecDial/` and download the three processed JSONL files listed below. | `DistillRecDial/dataset/DistillRecDial/` | 21,039 |
| ReDial | [Official download](https://redialdata.github.io/website/download) · [redial_dataset.zip](https://github.com/ReDialData/website/blob/data/redial_dataset.zip). Extract `train_data.jsonl` and `test_data.jsonl`. | `ReDial/` | 11,348 |
| INSPIRED | [Dialogue TSVs](https://github.com/sweetpeach/Inspired/tree/master/data/dialog_data) · [Reference revision](https://github.com/sweetpeach/Inspired/archive/782d7c1845d11f75d2542809c7f2a51b63ef0304.zip). Extract `train.tsv`, `dev.tsv` and `test.tsv` from `data/dialog_data/`. | `INSPIRED/data/dialog_data/` | 999 |
| OpenDialKG | [OpenDialKG dialogue CSV](https://github.com/facebookresearch/opendialkg/blob/main/data/opendialkg.csv). Download the raw `opendialkg.csv` file. | `OpenDialKG/` | 13,802 |
| GoRecDial | [CR-Walker data instructions](https://github.com/truthless11/CR-Walker#data) · [Authors' download folder](https://drive.google.com/drive/folders/1Jg65ibsj_2tybZyCQnGD7y9a80FlCX61?usp=sharing). Extract `train.json`, `test.json` and `mid2name_gorecdial.json` from `data/gorecdial/raw/`. | `GoRecDial/raw_data/` | 9,120 |

The required DistillRecDial files contain conversations in the Llama 3.1 template. The teacher and student logs in `raw_response/` are separate generation artifacts.

```text
Movies_and_TV_llama3.1_reserved_special_token_10_train.jsonl
Movies_and_TV_llama3.1_reserved_special_token_10_valid.jsonl
Movies_and_TV_llama3.1_reserved_special_token_10_test.jsonl
```

### Prepare Reddit and Amazon

For Reddit, choose one of the two methods below.

- **Automatic download.** With `curl` on the system path, run `python -B scripts/prepare_datasets.py download reddit_movie_small_v1 reddit_movie_raw`. This also converts missing split JSONL files. The downloader uses the Hugging Face file listing and tries a mirror before the original host.
- **Manual download.** Place the three CSV files as shown above. From the raw repository, retain all five JSONL files under `reddit_movie_raw/Reddit-Movie-large/subreddit/` for the subreddit and thread title fields. Run `python -B scripts/prepare_datasets.py reddit-csv2jsonl --apply` to convert the CSV files. This rewrites the corresponding JSONL files.

The sample comes from small v1. The large raw post directory supplies metadata only. The separate [large v1 dialogue splits](https://huggingface.co/datasets/ZhankuiHe/reddit_movie_large_v1/tree/main) are optional for this experiment.

For Amazon, allow room for the 8.39 GB input and approximately 7.02 GB of processed reviews. With the uncompressed category file in the table's destination, run the following once.

```bash
python -B scripts/prepare_datasets.py amazon
```

The command produces `Movies_and_TV_reviews.jsonl` and `Movies_and_TV_stats.json` in `../Origin/Amazon-Movies-and-TV/`. The study retained **17,328,314** rows. If both files already exist, skip this step. The command refuses to overwrite either file. To use another source directory, pass `--source-dir` or set `AMAZON_REVIEWS_SOURCE_DIR`. Relative values for this option start at the workspace directory containing `Origin/`.

## Rebuild and verify the inputs

```bash
python -B scripts/prepare_datasets.py dialogues
python -B scripts/prepare_datasets.py samples
python -B scripts/prepare_datasets.py dialogues --check
python -B scripts/prepare_datasets.py samples --check
python -B scripts/judge_contextual_factor.py --check-inputs
```

The first two commands create missing inputs and skip existing files. The next two reconstruct each input from its sources and check every field in order. The last command independently compares the **ordered sample IDs, model input texts and truncation flags** with the reference SHA-256 values in `scripts/config.toml`. It only needs the prepared inputs. All five commands accept `--dataset NAME` for a single supported dataset. For example, use `samples --dataset Reddit-Movie` for the Reddit sample and `dialogues --dataset ReDial` for ReDial.

If the checksum differs, check the upstream revision, split order, file format and preprocessing before spending money on inference. The checksum excludes local paths and private metadata. The script hashes one compact UTF-8 JSON array `[sample_id, text, truncated]` per record, followed by a line feed.

### Sampling and text construction

- **Reddit-Movie.** Read train, valid and test in sequence. Shuffle unique conversation IDs with Python's seed 42 and retain the first chain per thread until 18,076 threads are selected. Sort each chain by turn order. The reference batch has 44,033 turns.
- **Amazon.** Preserve the original line order. Seed 42 selects 2,000 reviews first and another 98,000 unique reviews second. The sampler preserves the study's one-based line lookup and within-batch ordering. A single draw of 100,000 rows changes the input sequence. The model sees the title and text when a title is present, otherwise just the text.
- **PEARL and DistillRecDial.** Concatenate train, valid and test. PEARL contributes 50,000, 5,000 and 2,277 dialogues. DistillRecDial contributes 16,835, 2,102 and 2,102. Only the dialogue turns enter the prompts. The renderer removes the synthetic system prompt and item tokens from DistillRecDial.
- **ReDial and INSPIRED.** Restore speaker roles and movie names for the 10,006 training and 1,342 test conversations in ReDial. Group INSPIRED rows by `dialog_id` within split. The reference files yield 801, 99 and 99 distinct dialogues.
- **OpenDialKG and GoRecDial.** Keep one record per OpenDialKG CSV row and use only chat actions. For GoRecDial, group by `dialog_num` within split, reconstruct turns and replace movie IDs using the provided mapping. The CR-Walker files yield 8,211 training and 909 test dialogues.

Both initial judges evaluate each record. Inputs longer than 16,000 characters are cut at that boundary and marked as truncated. The two English rubrics and the exact templates are in [config.toml](scripts/config.toml).

## Run a new annotation experiment

### 1. Preview the inputs

From the fresh run directory, inspect one example of each task locally. The preview prints source text, so keep its output private.

```bash
python -B scripts/judge_contextual_factor.py --dataset Reddit-Movie --dry-run --limit 1
python -B scripts/judge_contextual_factor.py --dataset Amazon-Movies-and-TV --dry-run --limit 1
```

### 2. Configure the model services

Use the model IDs below to match the reference configuration. Provide compatible chat-completion services through the environment of the shell running Python. The project does not include model weights, service credentials or a hosted endpoint.

| Role | Model ID sent to the service | Base URL variable | Key variable | Maximum output tokens |
|---|---|---|---|---:|
| First judge | `qwen3.5-9b` | `QWEN_BASE_URL` | `QWEN_API_KEY` | 512 |
| Second judge | `gemma-4-12b` | `GEMMA_BASE_URL` | `GEMMA_API_KEY` | 512 |
| Adjudicator | `DeepSeek-V4.1-Flash-1017` | `DEEPSEEK_BASE_URL` | `DEEPSEEK_API_KEY` | 1,024 |

Set each base URL to the API root including its version path, for example `https://service.example/v1`. The client appends `/models` for a preflight check and `/chat/completions` for requests. A service that lists its models must advertise the configured ID. Both initial judges support keyless local servers. The adjudicator requires a key. Load secrets through your environment or a secret manager and keep them out of the project files.

For example, in Bash use `export QWEN_BASE_URL="https://service.example/v1"`. In PowerShell use `$env:QWEN_BASE_URL = "https://service.example/v1"`. Replace the example URL and set the remaining variables from the table in the same shell.

All three models use temperature 0 and seed 42. The configuration disables thinking for Qwen and DeepSeek and requests a JSON object from DeepSeek. Keep the prompt text and model-specific options unchanged for a close replication. The default is 32 concurrent requests, a 600-second timeout and up to eight retries. Lower concurrency with `--workers 4` if needed. Record the exact deployed model revisions, inference software and any settings you change. Serving implementations can differ even at temperature 0.

### 3. Obtain initial judgments and compare them

**The following steps send text to the configured services and may incur charges.** The reference experiment made two initial judgments per input and required 17,193 adjudications. That amounts to 480,515 decisions before retries. Run these commands only after verifying the inputs and confirming permission to process the source text.

```bash
python -B scripts/judge_contextual_factor.py
python -B scripts/compare_contextual_factor.py
```

The first command runs both initial judges on every configured dataset. It saves one JSONL and a metadata file per model under `Results/<dataset>/judgments/`. The second checks sample coverage, model names and configuration fingerprints. It writes `Results/<dataset>/disagreements.txt` with one ID per line.

- If either response cannot be parsed, the record is excluded from the merge.
- If both judges agree on a binary answer, the merge uses that answer and the first judge's detailed fields.
- If the answers differ or a judge requests review, the third model independently evaluates the same input using the task rubric.

For an interrupted job, repeat the same command to process missing IDs. Check any `*.failed.json` files if requests failed. A completed but unparseable response remains a recorded outcome. Start a separate run if the data, prompt, deployment or model parameters change. The `--restart` option archives prior judgments only when the stored fingerprint differs.

### 4. Adjudicate disputed cases

Run this command for **each** dataset with a nonempty dispute file, substituting the dataset name in both places.

```bash
python -B scripts/judge_contextual_factor.py --dataset Reddit-Movie --model DeepSeek-V4.1-Flash --only-ids Results/Reddit-Movie/disagreements.txt
```

Alternatively, the following block processes all eight lists, skips empty lists and stops on a missing file or failed request batch. It runs in Bash or PowerShell.

```bash
python -B -c "
from pathlib import Path
import subprocess, sys, tomllib
cfg = tomllib.loads(Path('scripts/config.toml').read_text(encoding='utf-8'))
for ds in cfg['datasets']:
    name = ds['name']
    ids = Path(cfg['project']['output_dir']) / name / 'disagreements.txt'
    if ids.read_text(encoding='utf-8').strip():
        subprocess.run([sys.executable, '-B', 'scripts/judge_contextual_factor.py',
                        '--dataset', name, '--model', 'DeepSeek-V4.1-Flash',
                        '--only-ids', str(ids)], check=True)
"
```

### 5. Merge decisions and produce the tables

```bash
python -B scripts/finalize_contextual_factor.py
python -B scripts/analyze.py
python -B scripts/finalize_contextual_factor.py --check
python -B scripts/analyze.py --check
```

The merge verifies that the adjudicator covered exactly the requested IDs. It writes the final files listed below. Analysis generates `Results/_shared/summary.csv` and `Results/_shared/report.md`. The last two commands verify the new run against its own saved decisions and outputs. Compare the new CSV with the [reference table](Results/_shared/summary.csv) by dataset. Record differences in coverage and unresolved decisions before comparing rates.

To run a single dataset, add the same `--dataset NAME` to the initial judgment, comparison and merge commands. Adjudicate its nonempty list as shown above. The combined analysis expects results for all eight datasets. A single dataset's statistics are in its own `final/summary.json`.

## Audit saved decisions

If you already have the prepared inputs, saved model outputs, metadata and final files for the reference experiment, run the following from the **reference directory**. These checks do not call any model or rewrite results.

```bash
python -B scripts/judge_contextual_factor.py --check-inputs
python -B scripts/finalize_contextual_factor.py --check
python -B scripts/analyze.py --check
```

The merge check reconstructs individual labels, compares all summary fields except the generation timestamp and verifies the category counts. The public analysis reads agreement and adjudication counts from each saved summary, since the counts exclude individual judge responses.

## Interpret the results

| File under `Results/<dataset>/final/` | Contents |
|---|---|
| `summary.json` | Coverage, agreement, adjudication outcomes, positive rates and category counts. `final_positive_rate` uses all resolved records before task filtering. |
| `label_counts.csv` | Each row groups a unique combination of six categories and records its frequency in `count`. The eight tables contain 370 combinations across 231,560 merged records. They contain no identifiers, original ordering, free text or evidence excerpts. |
| `final_labels.jsonl` | Local record-level decisions with sample IDs, evidence and the contributing model. A source of `agreement` means both initial judges gave the same binary label. |

The public CSV encodes booleans as `1` and `0`. Empty fields indicate missing or unresolved values. The task and code definitions are specific to the two [annotation rubrics](scripts/config.toml).

| Field | Interpretation |
|---|---|
| `count` | Number of merged records with this combination of values, before eligibility filtering |
| `label` | Final binary decision on whether a personal viewing or selection context is present |
| `task` | Eligible dialogue tasks are `MOVIE`, `TV` and `MIX`. The eligible review task is `REVIEW`. |
| `code` | In dialogues, `S` denotes a specific situation and `T` a timing-only mention. In reviews, `B` denotes a purchase or choice reason, `E` a specific experience or plan, and `H` habitual use. |
| `link` | Whether the speaker explicitly ties the situation to a choice |
| `origin` | How the situation came up, such as volunteered, elicited or confirmed. The export preserves the categorical values returned by the model. |
| `type` | Kind of circumstance, such as a social setting, an activity or a personal state |

For the combined table, **N** is the number of resolved, task-eligible records in a dataset. **C** is the positive binary count divided by N. The report gives a 95% Wilson interval for C. For dialogues, **L** counts `S` records with `link=1`. The table reports S/N, T/N, L/N and L/S. For reviews, the combined category rate is (B + E + H)/N. The binary decision and the detailed code occasionally differ. The report preserves that difference. Initial agreement uses all merged records as its denominator.

As a check on the denominator, Reddit-Movie has 18,076 submitted dialogues and 16,452 eligible ones. Of those, 2,946 are positive (17.91%). Amazon has 100,000 submitted reviews, 99,988 eligible ones and 11,365 positives (11.37%).
