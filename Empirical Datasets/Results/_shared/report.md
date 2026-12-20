# Context annotation results

Each dataset's denominator N counts records with a resolved label and an eligible task. Initial parse failures equal the configured sample size minus the number of records that entered the merge. The remaining exclusions cover unresolved adjudications and ineligible tasks.

| Dataset | Submitted | Initial parse failures | Merged | Unresolved | Ineligible task | Eligible N |
|---|---:|---:|---:|---:|---:|---:|
| Reddit-Movie | 18,076 | 0 | 18,076 | 0 | 1,624 | 16,452 |
| PEARL | 57,277 | 72 | 57,205 | 0 | 1 | 57,204 |
| DistillRecDial | 21,039 | 1 | 21,038 | 0 | 45 | 20,993 |
| ReDial | 11,348 | 2 | 11,346 | 0 | 295 | 11,051 |
| INSPIRED | 999 | 0 | 999 | 0 | 16 | 983 |
| OpenDialKG | 13,802 | 16 | 13,786 | 0 | 9,888 | 3,898 |
| GoRecDial | 9,120 | 0 | 9,120 | 0 | 4 | 9,116 |
| Amazon-Movies-and-TV | 100,000 | 10 | 99,990 | 2 | 0 | 99,988 |

## Types of context in reviews

N includes all resolved REVIEW records. B indicates a reason for choosing or buying a title, E a specific experience or plan, and H habitual use.

| Dataset | N | B | B/N | E | E/N | H | H/N | (B+E+H)/N |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Amazon-Movies-and-TV | 99,988 | 5,189 | 5.19% | 4,580 | 4.58% | 1,596 | 1.60% | 11.37% |

## Context disclosure and its connection to title selection in dialogues

N includes all resolved MOVIE, TV and MIX records in each dataset. S counts dialogues in which the user describes a specific situation. L counts the subset of S in which the user explicitly connects that situation to a viewing choice. T counts dialogues that mention only timing. All three rates use N as the denominator.

| Dataset | N | S | S/N | L | L/N | T | T/N | Positive labels − S − T |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Reddit-Movie | 16,452 | 2,742 | 16.67% | 1,255 | 7.63% | 182 | 1.11% | +22 |
| PEARL | 57,204 | 108 | 0.19% | 73 | 0.13% | 65 | 0.11% | +1 |
| DistillRecDial | 20,993 | 549 | 2.62% | 262 | 1.25% | 22 | 0.10% | +9 |
| ReDial | 11,051 | 1,070 | 9.68% | 315 | 2.85% | 460 | 4.16% | +7 |
| INSPIRED | 983 | 158 | 16.07% | 48 | 4.88% | 64 | 6.51% | +0 |
| OpenDialKG | 3,898 | 74 | 1.90% | 17 | 0.44% | 94 | 2.41% | +9 |
| GoRecDial | 9,116 | 240 | 2.63% | 34 | 0.37% | 339 | 3.72% | -2 |

## Overall context prevalence and initial agreement

C is the share of eligible records with a positive final binary label. The binary labels and detailed categories occasionally differ, so the report shows both counts. Initial agreement is the share of merged records for which both judges gave the same binary decision without requesting review.

| Dataset | Positive labels | C | Wilson 95% confidence interval | Initial agreement | Sent for adjudication |
|---|---:|---:|---:|---:|---:|
| Reddit-Movie | 2,946 | 17.91% | 17.33%–18.50% | 89.20% | 1,952 |
| PEARL | 174 | 0.30% | 0.26%–0.35% | 99.58% | 241 |
| DistillRecDial | 580 | 2.76% | 2.55%–2.99% | 96.24% | 792 |
| ReDial | 1,537 | 13.91% | 13.28%–14.57% | 89.98% | 1,137 |
| INSPIRED | 222 | 22.58% | 20.08%–25.30% | 83.88% | 161 |
| OpenDialKG | 177 | 4.54% | 3.93%–5.24% | 98.75% | 172 |
| GoRecDial | 577 | 6.33% | 5.85%–6.85% | 93.18% | 622 |
| Amazon-Movies-and-TV | 11,365 | 11.37% | 11.17%–11.56% | 87.88% | 12,116 |

See the [summary table](summary.csv) for task, category and disclosure source counts.
