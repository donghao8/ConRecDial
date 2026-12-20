# ConRecDial Dialogue Explorer

**[Open the online viewer](https://donghao8.github.io/ConRecDial/)** · [Project overview](../README.md) · [Data guide](../dataset/README.md) · [Standalone reader](../dataset/browse.html)

Explore 15,230 complete simulated conversations and 70 opening exchanges. The viewer shows how a request changes, which films match it and what the recommender picked at each turn. All recommendations come from recorded sessions.

## Open the viewer online

[Start with the paper example](https://donghao8.github.io/ConRecDial/) in a current browser. Use **Library** to choose another recording and select **EN** or **Chinese** in the header. No local service or account is needed. The hosted viewer loads the index and three examples first. It fetches additional movie cards and conversations when you open other records.

## Run the viewer locally

Download and extract the [public release](https://github.com/donghao8/ConRecDial/archive/refs/heads/main.zip). Keep `Visualization/` and `dataset/` beside each other. Run the following from the extracted repository root with Python 3.11 or later.

```bash
python -B -X utf8 Visualization/server.py --open
```

The viewer uses the Python standard library and runs on your computer. No packages, API keys or model downloads are required. If the default port is busy, add `--port 0` to select a free port. On Windows, [launch.cmd](launch.cmd) does this automatically. Press Ctrl+C in the terminal to stop the server.

To search transcripts without running Python, open the downloaded [browse.html](../dataset/browse.html) in a current browser. It contains the same transcripts and works offline.

## Replay the paper examples

The viewer opens at turn 6 of the date-night example in [Figure 2](../images/framework.png). Select a point on the timeline or use the arrow keys to move one turn at a time. Space plays or pauses. Use **Library** to search by record number or select a featured conversation.

| Record | What to look for |
|---|---|
| [Date night, turn 4](https://donghao8.github.io/ConRecDial/?case=v26_04839&step=4) | The viewer confirms a two-hour limit. Of 100 candidates, 68 have a documented runtime within that limit. |
| [Date night, turn 6](https://donghao8.github.io/ConRecDial/?case=v26_04839&step=6) | The viewer withdraws the limit. Compare the current requirement with the original reference. |
| [Film club, turn 4](https://donghao8.github.io/ConRecDial/?case=v26_13536&step=4) | The viewer asks for a thriller. All 100 candidates remain eligible and the top choice changes. |

These links open the hosted viewer. To replay the same cases locally, use **Library** or append the query string from a link to your local server address.

- **Ranking** shows the films in their original order. The outline marks the recorded choice. When available, the comparison shows which film was selected with and without the active condition.
- **Memory** follows the request, the current film and the responses the viewer has given so far.
- **Decisions** traces the recorded selection, questions and feedback through the current turn.
- **JSON** exports the conversation up to the selected turn. A response or final outcome appears only after the corresponding event.
- **EN** and **Chinese** switch interface labels. The browser remembers the language locally. The dialogue, movie titles and exported data keep their original wording.

## What the viewer reads

The server joins [complete dialogues](../dataset/dialogues.jsonl) and [openings](../dataset/prefixes.jsonl) to two compressed, precomputed tables. Leave both files compressed.

| File | Contents |
|---|---|
| [records/events.jsonl.gz](records/events.jsonl.gz) | One row for each public conversation number. It references 100 movie cards and records the displayed selections, comparison picks and follow-up questions. |
| [records/movies.jsonl.gz](records/movies.jsonl.gz) | 26,276 shared movie cards with public film and edition metadata. The card references in the events file are zero-based row offsets. |

Movie labels such as `M007` and `E007` are local to a single dialogue. The artwork consists of illustrations. Missing or conflicting catalogue information can leave a requirement unverified.

The local server reads only these files and the bundled interface assets. It listens on loopback and exposes a read-only case list and individual records. The full records include information from later turns, so they are suitable for replay and should be excluded from prediction inputs. The display does not run a user model, score new recommendations or generate conversations.

## Run the checks

From the repository root, use Python for the data and server checks. The optional interface tests use Node.js 22.7 or later.

```bash
python -B -X utf8 -m unittest discover -s Visualization/tests
node --test Visualization/tests/replay.mjs
```

## Build the static website

The [Pages workflow](../.github/workflows/pages.yml) builds the viewer from public files on updates to the viewer or dataset on the main branch. It publishes only the generated site directory. The hosted page replays saved records and does not call a model or a local API.

To verify a build locally, choose an empty destination and run the following from the repository root. Open [the static preview](http://127.0.0.1:8080/) while the last command is running.

```bash
python -B -X utf8 Visualization/build_pages.py _site
node Visualization/tests/check_site.mjs _site
python -m http.server 8080 --bind 127.0.0.1 --directory _site
```
