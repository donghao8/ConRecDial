# ConRecDial

**A context-aware user simulation framework and dataset for conversational movie recommendation**

A viewer asks for a comedy, then mentions that the last train leaves in 90 minutes. Should the recommender keep its first suggestion, ask a follow-up question, or choose a shorter film?

ConRecDial studies when people share viewing constraints and how those constraints affect what they choose. We analyze seven recommendation dialogue datasets and one movie review dataset. In controlled simulations, we keep a viewer’s history fixed and vary the viewing conditions or when the viewer mentions them. This lets us trace changes in the recommendations, the questions viewers ask, and the films they accept.

## Release status

**We will make the full ConRecDial code and datasets publicly available once all experiments are complete.** This initial release contains the empirical analysis and the visualization tool. Third-party datasets remain subject to their providers’ terms. The [data guide](Empirical%20Datasets/README.md#download-the-datasets) links to the original sources.

## Try the current release

Run the commands below from the repository root with Python 3.12. Both examples work offline without API keys.

### Reproduce the empirical tables

```bash
python -B "Empirical Datasets/scripts/analyze.py" --check
```

The script checks all eight datasets against the [results report](Empirical%20Datasets/Results/_shared/report.md) and [summary table](Empirical%20Datasets/Results/_shared/summary.csv). The public files contain counts of label combinations with no user identifiers, dialogue text, or review excerpts. See the [empirical study](Empirical%20Datasets/README.md) for the annotation criteria and replication steps.

### Explore a dialogue

```bash
python -B "DialogueAgent/Visualization/server.py" --demo
```

Open [Dialogue Explorer](http://127.0.0.1:8212/) and step through a fictional example to see how a runtime limit changes the recommendation. This example illustrates the interface and is excluded from the research results. The [viewer guide](DialogueAgent/Visualization/README.md) describes the additional inputs needed for experimental replay and live simulation.
