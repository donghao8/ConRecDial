# Dialogue Explorer for movie recommendations

What changes when a viewer mentions a time limit after the first recommendation? Dialogue Explorer follows a simulated conversation one turn at a time. It shows which movies the recommender considered, what the viewer had learned and why the viewer asked a question, accepted a pick or left. The reference data and simulator both use **DialogueAgent v2.12**.

**Current release.** This repository includes the viewer source and a self-contained fictional example. The six reference files, model inputs and full simulator are outside this initial release. The research instructions below describe the v2.12 reference workspace. Its sample sizes refer to that version only.

[Try the demo](#try-the-demo) · [Viewer defaults](config/llm.toml) · [Empirical study](../../Empirical%20Datasets/README.md)

## Try the demo

Run these commands from `DialogueAgent/Visualization/` with Python 3.12. The demo uses the standard library and a browser. It requires no data download, API key or internet connection. On Windows, double-click [launch.cmd](launch.cmd) to open the demo automatically when the reference run directory is absent.

```bash
python -B -X utf8 server.py --demo
```

Open [the local viewer](http://127.0.0.1:8212/). The demo starts at turn 6 in **Ranking**. Go back to turn 4 to see a 112-minute comedy. At turn 5 the viewer mentions a 90-minute limit. At turn 6 the recommender switches to a 78-minute film. **Memory** shows what the viewer has learned at each step. Select **JSON** to export the turns visible so far.

The [seven-turn example](scripts/demo.py) and both film titles were written for this preview. They contribute no observations to the study. Demo mode is read-only and disables live generation, model settings and research data access. Stop it with **Ctrl+C**. If the port is busy, add `--port 8213` and open [port 8213](http://127.0.0.1:8213/).

To check the demo and the optional text rewriting code with local test doubles, run the following command from this directory.

```bash
python -B -X utf8 -m unittest tests.test_demo tests.test_llm_text tests.test_provider
```

## Research workspace

The remaining instructions require additional research files. The case links below refer to the local reference server launched without `--demo`.

| Goal | Required resources | Start here |
|---|---|---|
| Inspect a recorded dialogue and its candidate list | Python 3.12, a browser and six files from the v2.12 distribution | [Run the viewer](#run-the-viewer) |
| Reproduce a result on the timeline | The same six files for ranking, plus local model inputs for detailed decision scores | [Follow a reference case](#follow-a-reference-case) |
| Inspect pre-task history and model features | The original local histories, simulation records and a validated feature cache | [Restore the local research environment](#restore-the-local-research-environment) |
| Change a condition and simulate a new dialogue | The full local v2.12 environment | [Generate a comparison](#generate-a-comparison) |
| Check the data joins and implementation | Python for replay, the local environment for integration tests and Node.js for frontend tests | [Verify the results](#verify-the-results) |

## Run the viewer

Use **Python 3.12** and a current browser. Run all commands from the directory containing this README. Basic replay uses the Python standard library. It runs offline without a frontend build, model service or API key.

1. In an existing DialogueAgent workspace, keep `Visualization/` beside `V212/`. If the full run is already present, skip extraction.
2. If you have the v2.12 distribution ZIP, extract the six entries below into an empty `../V212/Harness/runs/full/` directory, preserving the archive paths. Keep `options.jsonl.gz` compressed. The distribution contains the replay inputs. Private histories and trained model inputs are separate.
3. Check the replay data and start the server.

```text
DialogueAgent/
  Visualization/
    README.md
    server.py
    scripts/
    static/
    tests/
    config/
  V212/Harness/runs/full/
    public/controlled/train.jsonl
    public/controlled/dev.jsonl
    public/controlled/test.jsonl
    labels/context_index.jsonl
    labels/comparisons.jsonl
    candidates/options.jsonl.gz
```

```bash
python --version
python -B -X utf8 -m unittest tests.test_replay
python -B -X utf8 server.py
```

Open [Dialogue Explorer](http://127.0.0.1:8212/) and keep the terminal open. On Windows, double-click [launch.cmd](launch.cmd) to start the server and open the browser, or to reconnect to a running viewer. The launcher uses `python.exe` on `PATH`. Press **Ctrl+C** in the server window to stop it. If port 8212 is busy, run `python -B -X utf8 server.py --port 8213` and use that port in the links below.

The server listens on `127.0.0.1`. Opening `static/index.html` directly skips the Python data service. The first request for a dialogue builds an in-memory index of the compressed candidate table.

### Reference records

[Replay](scripts/replay.py) joins the transcripts, context labels, comparisons and candidate records by anonymous `dialogue_id`. The controlled set contains **3,600 dialogues in 1,200 matched groups of three**. There are 2,160 training, 720 development and 720 test dialogues. The recorded outcomes are 2,741 acceptances and 859 departures. These counts describe simulated interactions.

## Follow a reference case

Open [Friends · New pick at turn 6](http://127.0.0.1:8212/?case=1b63048120df308e00aa54&step=6&panel=decision). Each turn corresponds to one utterance. Use the timeline or the left and right arrow keys to move through the conversation. The space bar toggles playback. On narrow screens, use the tabs above the conversation.

1. Open **Ranking** and return to turn 4. The recommender offers a 118-minute film. At turn 5 the viewer discloses a 90-minute limit.
2. Advance to turn 6. The new pick lasts 59 minutes. Open **Details** to check the runtimes. Of the 100 initial candidates, 32 fit the limit, 66 exceed it and 2 have unknown runtimes. **History** shows that ignoring the limit at this decision would retain the 118-minute film.
3. Open **Memory**. At turn 7 the viewer asks about the director. At turn 8 the answer becomes available. The viewer accepts at turn 9. Use **Timeline** to inspect events up to the selected turn.
4. Return to turn 6 and open **JSON** in **Dialogue**. The export contains six utterances. Its filename ends in `-through-6.json`. Advance to the end for the full transcript.

**Setup** shows the experiment settings. **Ranking**, **Memory** and **Decisions** follow the selected turn. Moving backward removes later disclosures, replies and decisions from the active view. **Library** filters by ID, split, setting, condition and disclosure time. In **Replay**, selecting a record opens its saved conversation. In **Generate**, the selection changes the starting history and keeps the form settings.

### Eight examples to inspect

The links use the default local port. The `case` parameter is the anonymous dialogue ID, `step` is the utterance number and `panel` selects Ranking (`decision`), Memory (`memory`) or Decisions (`process`). Detailed model scores require the local research environment.

| Example | Dialogue ID | What to check |
|---|---|---|
| [Friends · New pick](http://127.0.0.1:8212/?case=1b63048120df308e00aa54&step=6&panel=decision) | `1b63048120df308e00aa54` | At turn 6 the new runtime limit changes the pick from 118 to 59 minutes. |
| [Hotel · Director](http://127.0.0.1:8212/?case=015ad4b83a28fabd7515dc&step=5&panel=memory) | `015ad4b83a28fabd7515dc` | At turn 3 the viewer mentions muted playback. English subtitles are confirmed at turn 4. The director is pending at turn 5 and known at turn 6. The viewer accepts at turn 7. |
| [Cast · Threshold shift](http://127.0.0.1:8212/?case=ec498672c490021cb4aaf3&step=5&panel=process) | `ec498672c490021cb4aaf3` | Advance to turn 7. The cast information changes both the score and the acceptance threshold. |
| [Drama · Preferences](http://127.0.0.1:8212/?case=071d1de410323123838c3c&step=4&panel=memory) | `071d1de410323123838c3c` | Drama scores +0.165 long term and −0.076 recently. The replacement at turn 6 has the same genre and the same two genre inputs. |
| [Date · Same pick](http://127.0.0.1:8212/?case=484408d83c73c33b03d320&step=6&panel=decision) | `484408d83c73c33b03d320` | A 105-minute film fits the 120-minute limit. Two ranking decisions produce one offer. |
| [Holiday · Unshared](http://127.0.0.1:8212/?case=4720b25f8f5d4dd1e16c79&step=9&panel=process) | `4720b25f8f5d4dd1e16c79` | The viewer never discloses the limit. At turn 9 a hard constraint rules out the film despite a +0.073 margin. |
| [Family · Wider search](http://127.0.0.1:8212/?case=b7cb569b0ab6c1d8926fcf&step=6&panel=decision) | `b7cb569b0ab6c1d8926fcf` | Follow the lighthearted mood request to the end. Selected additions appear separately from the initial pool. |
| [Ratings · Change of heart](http://127.0.0.1:8212/?case=043aa73ffb6a9f7228cd85&step=7&panel=process) | `043aa73ffb6a9f7228cd85` | A ratings question at turn 5 changes the margin from −0.036 to +0.060 by turn 7. |

## Read the evidence

### Ranking

Each square represents one initial candidate in its original order. An outline marks the selected movie. The colors reflect evidence for that edition. Missing runtime is unknown. Missing subtitle, audio, format or genre information leaves the condition unverified. The table lacks complete mood labels, so the viewer cannot report a pool-wide mood match rate. Covers are illustrations.

Once the viewer has disclosed a condition, the comparison keeps the same dialogue history and masks the condition at the same selection step. The fixed pool, limited rank promotion and earlier weighting comparisons also apply to that one step. These comparisons do not simulate the rest of the conversation. The saved records omit full per-turn scores and retain only selected editions from an expanded search.

### Memory and preferences

The session keeps the opening setting and adds a condition when the viewer mentions it. A follow-up stays pending until the recommender replies. Checking the same film updates its known attributes. Switching films starts a new set of facts. Only an explicit rejection enters the rejected list. A catalogue card can contain details that the viewer has yet to hear.

Before the first offer, **History** shows the three genres with the highest weighted support. **Details** lists all eligible genres. After an offer, **Current film** compares attributes already mentioned in the dialogue. The pre-task history stays fixed throughout playback. In the hotel example, the director first appears at turn 6. **No match** indicates zero support. A numeric zero can occur when positive and negative signals cancel.

The choice model (`../V212/UserSim/choice.py`) uses the attribute calculations (`../V211/UserSim/taste.py`) and record weights (`../V211/config/taste.toml`) from v2.11. For each of the `seq − 1` earlier interactions, let `w` denote its weight, `m` the match strength, `d` the rating residual after community adjustment and weighted user centering, and `k` the number of interactions since that rating.

| Quantity | Calculation |
|---|---|
| Weighted support | `S = Σ(w × m)` |
| Long-term input | `Σ(w × m × d) / (2 + S)` |
| Recent input | `Σ(w × m × d × exp(−k / 8)) / (2 + S)` |
| Delta | Recent input minus long-term input |

Decay applies only to the numerator. The most recent record has weight 1 for time and a record eight interactions earlier has weight about 0.368. Runtime similarity is `exp(−abs(minutes apart) / 20)`. Genre membership, overlapping credits and matching title or plot terms supply the other attribute matches. The model treats semantic plot similarity and public ratings separately.

The blue and green columns share a zero point and a scale that adapts to the visible rows. The history summary counts ratings of at least four stars. A film can appear in multiple genres. Switching between the full history and its last five records changes the summary only.

### Decisions

Open [Cast · Threshold shift](http://127.0.0.1:8212/?case=ec498672c490021cb4aaf3&step=5&panel=process) and select **Details**. Turn 5 shows the initial judgment and the question. The agent replies at turn 6. The updated judgment appears when the viewer responds at turn 7.

| Quantity | Before the question | After the answer |
|---|---:|---:|
| Weighted long-term contribution | −0.0032 | +0.0354 |
| Weighted recent contribution | +0.0027 | −0.0637 |
| Other contributions | −0.0985 | +0.1557 |
| Utility | −0.099 | +0.127 |
| Information level | 1 | 2 |
| Acceptance threshold | +0.226 | +0.022 |
| Margin | −0.325 | +0.105 |

The model multiplies each preference input by its learned coefficient. It adds the other contributions, rounds the sum to thousandths and applies a condition adjustment of 0 for a verified match, −0.090 for insufficient evidence or −0.750 for a conflict. The displayed margin is utility minus the acceptance threshold. The viewer converts both stored integer scores to units of 0.001.

With enough turns left and no hard veto, the simulated viewer can ask a question after an initial rejection, an acceptance margin below 0.200 or a ratings spot check. The question policy (`../V211/UserSim/policy.py`) considers the viewer's priorities, expected answerability, information value, cost and random variation. It selects the highest positive net value among unknown attributes, subject to the ratings check. Each offer allows at most one follow-up.

The threshold depends on the offer count, weighted high-rating rate and information level. Plot, cast, director and runtime each add one level, capped at two. Acceptance requires sufficient evidence, a passing hard constraint and a nonnegative margin. The [decision reconstruction](scripts/decision_process.py) checks the question and outcome against the original simulation (`../V212/Harness/dialogue.py`).

## Restore the local research environment

For complete model features or new simulations, use the original DialogueAgent workspace. Keep the sibling `V28/`, `V29/`, `V210/`, `V211/` and `V212/` modules, their data and the local model caches listed in `../V212/README.md` in the full workspace. The environment needs the original pre-task histories, model weights, catalogue data, plot vectors and `restricted/allocation.jsonl` and `restricted/trace.jsonl` under the full run. The [input signature](scripts/preference_features.py) lists the files used for cache validation.

In the project's Python 3.12 environment, install the dependencies from the full workspace’s `../requirements.txt` if needed. Package installation alone cannot restore private research inputs.

```bash
python -m pip install -r ../requirements.txt
```

The replay history summary uses `pyarrow`. If local history or simulation records are unavailable, the viewer shows the facts it can establish from the available records. If a cache is missing or fails validation, detailed preference inputs and decision scores are unavailable. Missing values are never filled with synthetic scores.

To rebuild the optional local feature cache after restoring the inputs, run the following command.

```bash
python -B -X utf8 -m scripts.build_preferences
```

The [builder](scripts/build_preferences.py) reads the frozen histories and checks all 3,600 dialogues before replacing `cache/preferences-v212.json.gz`. It works offline. Refresh the page after rebuilding and restart the server if the underlying histories or traces changed. Keep this cache and all restricted records local.

## Generate a comparison

1. Open the Friends example and select **Generate** in **Setup**. Use the same history, **With friends**, **Runtime** and **After first pick**. Keep local templates enabled.
2. Choose **≤ 90 min** and press **Generate**. Inspect the change from the 118-minute film to the 59-minute film.
3. Change only the value to **≤ 120 min** and press **Generate** again. At turn 6 the original 118-minute film now passes the check. Editing the form alone leaves the current conversation unchanged.

The [local worker](scripts/live.py) restores the pre-task history, previous exposures and seed, then runs one invocation of `play()`. It runs one job at a time and releases the model after ten idle minutes. Allow about 15–30 seconds for the first run, depending on hardware and cache state. Playback starts when the simulation finishes. Each new sample receives an anonymous ID. Demonstration runs do not enter the reference allocation or evaluation, and the viewer leaves the frozen results intact.

### Optional language model

Saved dialogues always use their recorded wording. New dialogues use local templates by default. To rewrite a new simulation, open **LLM settings**, choose a protocol, enter a model and service URL, and supply a key when required. **Test connection** sends a short probe without any sample or configuration save. Enable **Use a custom LLM** and select **Save** to apply the settings.

| Protocol | Setting | Endpoint suffix |
|---|---|---|
| Chat Completions | `chat` | `/chat/completions` |
| Responses | `responses` | `/responses` |
| Anthropic Messages | `anthropic` | `/messages` |

Use a base URL or the full endpoint. Remote services require HTTPS and a key. Only loopback services accept HTTP or an empty key. The default limit is 2,048 output tokens and the timeout is 60 seconds.

The server reads `config/llm.local.toml` when present and otherwise uses [config/llm.toml](config/llm.toml). Restart after manual edits. To use an environment variable, set `key_mode = "environment"` in the active configuration and set `DIALOGUEAGENT_LLM_API_KEY` before launch. A key entered in the UI stays in memory by default. Windows accounts with `win32crypt` can optionally protect a saved key with DPAPI. Keep keys out of source files and keep the local override private.

After the simulation decides what happens, rewriting sends instructions and the complete simulated English conversation to the selected service. It can incur charges. Movie titles and situations mentioned in the conversation are included. Identifiers, rating histories, feature tables, candidate lists and decision traces stay local. Only use an approved service. A timeout, request failure or rejected rewrite restores the original wording for the entire dialogue. Check the information button in **Dialogue** to inspect the original or the fallback reason. Verify any rewritten quotation against the original before citing it.

### Export a transcript

**JSON** copies or downloads only `dialogue_id` and the visible `turns`. Each turn contains `role` and `text`. Successful rewrites export the displayed text. The export omits hidden state, original alternatives, settings and evaluation labels. Check the applicable permissions before sharing transcripts or catalogue data.

## Verify the results

For basic replay, `python -B -X utf8 -m unittest tests.test_replay` runs six checks, including the joins across all 3,600 records. For the full suite, use the local research environment, its validated cache and Node.js 24. The frontend tests call Python from `PATH`. Node.js is only needed for testing.

```bash
python -B -X utf8 -m unittest discover -s tests -p "test_*.py" -v
node --test tests/test_flow.mjs
```

The full suite covers candidate selection, simulation, history cutoffs, decision scores, HTTP access, turn-by-turn visibility, export and text rendering. The optional Windows key-storage check may be skipped on other platforms.

The following integration tests use local mock endpoints and temporary settings. The HTTP settings test also requires the reference replay files.

```bash
python -B -X utf8 -m unittest tests.test_provider tests.test_llm_text tests.test_llm_api -v
```

## File guide

| Location | Purpose |
|---|---|
| [server.py](server.py) and [launch.cmd](launch.cmd) | Local HTTP service and Windows entry point |
| [scripts/](scripts/) | Shared paths, replay, simulation, user state, decision reconstruction, cache building and optional wording service |
| [static/](static/) | Browser application, styles, timeline, ranking, memory and decision panels |
| [config/llm.toml](config/llm.toml) | Shared defaults with external rewriting disabled |
| [tests/](tests/) | Python integration tests and JavaScript tests |
| `cache/` | Local derived features, excluded from version control |
