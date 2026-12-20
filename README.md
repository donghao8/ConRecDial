# ConRecDial

**A context-aware user simulation framework and dataset for conversational movie recommendation**

[Download the dataset and figures (ZIP)](https://github.com/donghao8/ConRecDial/archive/refs/heads/main.zip) · [Data guide](dataset/README.md) · [Framework](#how-conrecdial-works) · [Findings](#what-we-found)

**15,230 complete simulated dialogues** · **125,734 messages** · **8 viewing scenarios** · **6 types of requirements**

The de-identified dataset is available now. We will release the simulation, evaluation and visualization code after the paper is accepted.

## When should a recommender change its mind?

A couple has plans at 18:30. It is now 16:30. Does that rule out a 143-minute film? The recommender asks whether they need to finish before leaving. They say yes, so it suggests *The International* (118 minutes). Then the viewer says they can pause the film. *Man of Steel* (143 minutes) becomes the first choice again.

![Dialogue Explorer showing the viewer withdrawing the time limit at turn 5 and the recommender switching from The International to Man of Steel at turn 6](images/explorer.png)

*Dialogue Explorer, development record `v26_04839`, turn 6.* The right panel keeps the original 120-minute limit as a reference. The current request has no time limit. This distinction lets us trace which information the recommender used at each turn.

<details>
<summary>See the first recommendation at turn 4</summary>

![At turn 4, the grid shows 68 films within 120 minutes, 31 over the limit and one with unknown runtime](images/first-pick.png)

Of the 100 candidates, 68 had a documented runtime within the limit, 31 ran too long and one lacked reliable runtime information. After the viewer withdrew the limit, the recommender could consider all 100 again.

</details>

## How ConRecDial works

We examined 119,697 movie recommendation dialogues across seven datasets. In the two synthetic datasets, only 0.13% and 1.25% of conversations explicitly linked viewing circumstances to the choice of film. ConRecDial lets researchers vary what viewers need on a particular occasion and when they mention it, while keeping their rating histories fixed.

[![The ConRecDial framework connects rating histories and movie editions to a user simulator, a recommender and an independent evaluator. Two conversations illustrate runtime filtering and genre reranking.](images/framework.png)](images/framework.png)

*Figure 2 from the paper. The excerpts condense two separate development dialogues. [Open the full-size figure](images/framework.png).*

1. **Build the candidate pool.** For each request, the system uses past ratings to retrieve 100 unseen films, with one edition per film.
2. **Simulate the conversation.** A language model expresses the viewer's planned needs. The simulator checks the generated messages and decides when to ask about a film. The recommender learns the viewer's requirements through the conversation.
3. **Update the recommendation.** A confirmed runtime limit can exclude films. A genre preference changes their order. In the film-club example (`v26_13536`), asking for a thriller moves *Argento's Dracula* from third to first while all 100 films remain eligible.
4. **Evaluate the first decision.** For eligible requests, an independent evaluator fixes the viewer's preferred set before the first offer. Later feedback cannot change that reference.

## What we found

**A better top ten can still leave the first choice unsuitable.** On 950 held-out requests, retaining contextual requirements in training improved Hit@10 by 1.65 to 13.91 percentage points across four models. Among the 450 requests with hard constraints, the first choice met all documented requirements more often for three models and less often for one.

In a separate controlled development study, 287 requests had at least one verified match. Applying the disclosed hard constraints to the same candidates raised the share of compliant first choices from **49.76% to 100%**, averaging users equally. These results describe simulated decisions.

## Get the data

| Download | Records | Contents |
|---|---:|---|
| [Complete dialogues](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/dialogues.jsonl) | 15,230 | Messages, requirements, recommendations and responses |
| [Opening exchanges](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/prefixes.jsonl) | 70 | Requests that stopped before the first recommendation |
| [CSV index](https://github.com/donghao8/ConRecDial/raw/refs/heads/main/dataset/index.csv) | 15,300 | Record IDs, splits, scenarios, outcomes and file locations |

The [data guide](dataset/README.md) explains the splits, fields, privacy safeguards and limits of this release. The two examples in the figure are on lines **4,811** and **13,474** of `dialogues.jsonl`.
