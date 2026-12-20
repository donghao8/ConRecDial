# ConRecDial

**A context-aware user simulation framework and dataset for conversational movie recommendation**

### [▶ Open Dialogue Explorer online](https://donghao8.github.io/ConRecDial/)

Replay a conversation in your browser, step through changing requirements and compare the recommended films. No download, installation or sign-in required. The interface opens in English and also supports Chinese.

[Dataset](dataset/README.md) · [Viewer guide](Visualization/README.md) · [Empirical study](Empirical%20Datasets/README.md) · [Framework](#how-conrecdial-works) · [Download ZIP](https://github.com/donghao8/ConRecDial/archive/refs/heads/main.zip)

**15,230 complete simulated dialogues** · **125,734 messages** · **8 viewing scenarios** · **6 types of requirements**

This release includes the **de-identified dataset, bilingual visualization code, empirical study scripts and aggregate results**. We will release the user simulator, recommender and simulation harness after the paper is accepted.

## When should a recommender change its mind?

A couple has plans at 18:30. It is now 16:30. Does that rule out a 143-minute film? The recommender asks whether they need to finish before leaving. They say yes, so it suggests *The International* (118 minutes). Then the viewer says they can pause the film. *Man of Steel* (143 minutes) becomes the first choice again.

[![Open the replay at turn 6, when the recommender switches from The International to Man of Steel](images/explorer.png)](https://donghao8.github.io/ConRecDial/?case=v26_04839&step=6)

*Dialogue Explorer, development record `v26_04839`.* Compare [turn 4 with the two-hour limit](https://donghao8.github.io/ConRecDial/?case=v26_04839&step=4) and [turn 6 after the viewer withdraws it](https://donghao8.github.io/ConRecDial/?case=v26_04839&step=6). The right panel keeps the original 120-minute limit as a reference.

<details>
<summary>See the first recommendation at turn 4</summary>

![At turn 4, the grid shows 68 films within 120 minutes, 31 over the limit and one with unknown runtime](images/first-pick.png)

Of the 100 candidates, 68 had a documented runtime within the limit, 31 ran too long and one lacked reliable runtime information. After the viewer withdrew the limit, the recommender could consider all 100 again.

</details>

## Explore the collection

In the [online viewer](https://donghao8.github.io/ConRecDial/), open **Library** to search 15,300 records or choose a featured example. The [film club](https://donghao8.github.io/ConRecDial/?case=v26_13536&step=4) shows how a genre preference changes the order of candidates. In the [corrected runtime example](https://donghao8.github.io/ConRecDial/?case=v26_00058&step=6), the viewer shortens the time limit from 120 to 90 minutes. Select **JSON** to save the conversation through the current turn.

<details>
<summary>Use the viewer offline</summary>

For full-text search, [download the standalone reader](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/browse.html) and open the saved HTML file in a browser. Search for a film or a phrase, filter the collection and save individual records.

For the turn-by-turn view above, extract the ZIP and run the following command from the repository root with Python 3.11 or later. Replay works offline with the standard library.

```bash
python -B -X utf8 Visualization/server.py --open
```

The [viewer guide](Visualization/README.md) explains the candidate grid, timeline and JSON export. On Windows, you can also double-click [launch.cmd](Visualization/launch.cmd).

</details>

## How ConRecDial works

We examined 119,697 movie recommendation dialogues across seven datasets. In the two synthetic datasets, only 0.13% of PEARL conversations and 1.25% of DistillRecDial conversations explicitly linked viewing circumstances to the choice of film. ConRecDial lets researchers vary what viewers need on a particular occasion and when they mention it, while keeping their rating histories fixed.

[![The ConRecDial framework connects rating histories and movie editions to a user simulator, a recommender and an independent evaluator. Two conversations illustrate runtime filtering and genre reranking.](images/framework.png)](images/framework.png)

*Figure 2 from the paper. The excerpts condense two separate development dialogues. [Open the full-size figure](images/framework.png).*

1. **Build the candidate pool.** For each request, the system uses past ratings to retrieve 100 unseen films, with one edition per film.
2. **Simulate the conversation.** A language model expresses the viewer's planned needs. The simulator checks the generated messages and decides when to ask about a film. The recommender learns the viewer's requirements through the conversation.
3. **Update the recommendation.** A confirmed runtime limit can exclude films. A genre preference changes their order. In the film-club example (`v26_13536`), asking for a thriller moves *Argento's Dracula* from third to first while all 100 films remain eligible.
4. **Evaluate the first decision.** For eligible requests, an independent evaluator fixes the viewer's preferred set before the first offer. Later feedback cannot change that reference.

## What we found

**A better top ten can still leave the first choice unsuitable.** On 950 held-out requests, retaining contextual requirements in training improved Hit@10 by 1.65 to 13.91 percentage points across four models. Among the 450 requests with hard constraints, the first choice met all documented requirements more often for three models and less often for one.

In a separate controlled development study, 287 requests had at least one verified match. Applying the disclosed hard constraints to the same candidates raised the share of compliant first choices from **49.76% to 100%**, averaging users equally. These results describe simulated decisions.

## Reproduce the empirical study

The [empirical study](Empirical%20Datasets/README.md) measures how people describe viewing situations across seven dialogue datasets and 99,988 eligible movie reviews. The [report](Empirical%20Datasets/Results/_shared/report.md) and [summary table](Empirical%20Datasets/Results/_shared/summary.csv) give the denominators and rates for each dataset.

Run this check from the repository root to recompute the tables from the released counts. It works offline and requires no API key.

```bash
python -B -X utf8 "Empirical Datasets/scripts/analyze.py" --check
```

The [replication guide](Empirical%20Datasets/README.md#download-the-datasets) covers source downloads and reannotation. The check above covers the context annotation study only. The separate simulation and ranking experiments require additional research resources.

## Get the data

| Download | Records | Contents |
|---|---:|---|
| [Complete dialogues](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/dialogues.jsonl) | 15,230 | Messages, requirements, recommendations and responses |
| [Opening exchanges](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/prefixes.jsonl) | 70 | Requests that stopped before the first recommendation |
| [CSV index](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/index.csv) | 15,300 | Record IDs, splits, scenarios, outcomes and file locations |

The [data guide](dataset/README.md) explains the splits, fields, privacy safeguards and limits of this release. The two examples in the figure are on lines **4,811** and **13,474** of `dialogues.jsonl`.
