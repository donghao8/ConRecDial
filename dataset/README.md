# ConRecDial dataset

**[Explore the dataset online](https://donghao8.github.io/ConRecDial/)** · [Project overview](../README.md) · [Download all files (ZIP)](https://github.com/donghao8/ConRecDial/archive/refs/heads/main.zip)

The V26 release contains simulated English conversations about movie recommendations. The complete dialogues draw on rating histories from 1,525 users in the Movies and TV category of Amazon Reviews 2023. The study assigned the viewing situations and requirements independently. The speakers are simulated, and their acceptance decisions are simulated outcomes.

## Files and splits

Open the downloaded [standalone reader](browse.html) in a current browser to search all 15,300 records offline. The [Dialogue Explorer](../Visualization/README.md) also shows the candidates, recommendations and changes in the request one turn at a time. Both interfaces default to English and offer Chinese.

Start with [index.csv](index.csv) in a spreadsheet. Search for a record ID and read the `file` and `line` columns. Lines start at 1 in each JSON Lines file. Each line contains one UTF-8 JSON object. The CSV includes a UTF-8 byte order mark.

| Split | [Complete dialogues](dialogues.jsonl) | [Opening exchanges](prefixes.jsonl) | Messages in complete dialogues |
|---|---:|---:|---:|
| Training (`train`) | 9,700 | 60 | 79,700 |
| Development (`dev`) | 4,200 | 10 | 34,892 |
| Independent test (`test`) | 1,330 | 0 | 11,142 |
| **Total** | **15,230** | **70** | **125,734** |

The 70 opening exchanges contain 134 additional messages, bringing the combined count to 125,868. These sessions stopped because the simulator could not calibrate an acceptance threshold. Exclude them when measuring completion or acceptance. Of the complete dialogues, 10,276 ended with acceptance, 4,953 exhausted the three-offer budget and one ended with insufficient evidence.

## Find the examples from Figure 2

| Development record | Line in `dialogues.jsonl` | What to inspect |
|---|---:|---|
| `v26_04839` | 4,811 | The viewer confirms a 120-minute limit at turn 3 and withdraws it at turn 5. Compare the [first pick](../images/first-pick.png) with the [next pick](../images/explorer.png). |
| `v26_13536` | 13,474 | A film club asks for a thriller at turn 3. After the recommendation, the viewer asks about the cast and accepts the film. |

The [framework figure](../images/framework.png) condenses both conversations. The files preserve their full wording.

## Record fields

| Field | Interpretation |
|---|---|
| `id` | Unique public conversation number. It does not identify a user or link their sessions. |
| `split`, `scene`, `expression` | Study partition, assigned viewing situation and speaking style (`regular` or `reserved`) |
| `turns` | Ordered messages. Each contains a speaker `role`, a dialogue `act` and the message `text`. Turn 1 is the first message. |
| `prefix_turns` | Number of opening messages before the first recommendation stage, either one or three |
| `prefix_status`, `prefix_requirements` | Reference interpretation of the opening. The status indicates an active requirement (`active`), no active requirement (`clear`) or remaining ambiguity (`unresolved`). |
| `observed_states` | The recommender's interpretation at each listed `turn`. The `active` object can change while the opening reference stays fixed. The closing state may be empty. |
| `offers` | Recommendation `turn`, `response_turn` and `outcome`. A `reconsidered` offer can have a null response turn. Other outcomes are `ACCEPT` and `REJECT`. |
| `terminal` | Final status of the session, one of `accepted`, `exhausted`, `unknown` or `no_calibration` |

The eight settings are date night (`date`), a visit with friends (`visit`), family night (`family`), a train ride (`rail`), a film club (`club`), after work (`shift`), a holiday gathering (`holiday`) and a hotel stay (`hotel`).

Four hard constraints concern runtime in minutes (`duration`), English subtitles (`subtitles`), English audio (`audio`) and DVD availability (`format`). Genre (`genre`) and mood (`mood`) are soft preferences that affect ranking.

## Research use and privacy

- Keep the supplied splits. For a prediction at a given turn, use only information already available at that turn. Later messages, responses and terminal outcomes can reveal the answer.
- The transcripts support analysis of clarification, changes in requirements and responses to recommendations. The [replay annotations](../Visualization/README.md#what-the-viewer-reads) include saved candidate lists and decision outcomes for display. Keep these annotations separate from prediction inputs. The paper's controlled comparisons and ranking experiments require additional reference choices and model outputs.
- The release omits account identifiers, original rating histories, review text, private model inputs and internal catalogue keys. Movie titles, public film credits and some plot details remain in the dialogue. Some strings appear as `[redacted]`.
- The [visualization code](../Visualization/) and [empirical study](../Empirical%20Datasets/README.md) are public. The user simulator, recommender and simulation harness will be released after the paper is accepted.

## File integrity

The following SHA-256 digests apply to the original downloads, before any changes to line endings.

| File | SHA-256 |
|---|---|
| `dialogues.jsonl` | `fadb0335ff0b39497330307a3cfb916d1eddec156fe4e53fb780581eab49eeb3` |
| `prefixes.jsonl` | `53c45d1884942693c4b073aedf2cec6a7e8444e02ce6dd73b32a0cc83c7c9992` |
| `index.csv` | `e1540fa4514f593b94036a4d9283922605ba316646525a4328e572bc9f6866b0` |
