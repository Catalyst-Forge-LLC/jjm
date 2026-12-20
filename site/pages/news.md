---
title: "Sorting 240 headlines"
description: "We timed three ways to sort the same headlines. See what changed in speed and accuracy and where each approach made mistakes."
order: 3
---

Imagine a news desk with 240 headlines to sort into business, science and technology, entertainment or health. Should the larger model read every one?

**JJM finished 31 seconds sooner than the larger model alone and got 10 more right.** It asked the larger model about 89 headlines. The small model handled the other 151 on its own.

| Approach | Time | Correct | Accuracy |
| --- | ---: | ---: | ---: |
| Larger model | 68.9 s | 206 | 85.8% |
| **JJM chooses** | **37.7 s** | **216** | **90.0%** |
| Small model | 0.56 s | 202 | 84.2% |

These are the middle times from three runs per approach. The small model was fastest. Asking for help on the less certain cases brought its score up by 14. A team that can tolerate more errors might prefer the small model alone.

## Which answers changed?

Compared with asking the larger model every time, JJM fixed **13 mistakes** and introduced **3**. All 13 gains came from headlines the small model handled alone. Two new errors came from that same group. The third came from a headline that went to the larger model with JJM’s standard input heading.

Compared with the small model alone, asking for help fixed 18 mistakes and introduced 4. JJM still missed 24 headlines. The scores measure agreement with the categories in the source data.

[Download the 240 decisions as a CSV](/benchmarks/news-decisions.csv). Each row shows the original UCI record number, the reference category, all three answers and whether JJM asked the larger model. The file contains no headline text.

## Does the time saving include setup?

Training the small model once took **6.95 seconds**. Adding that to the middle batch time gives 44.7 seconds, about 24 seconds less than using the larger model alone. That’s an estimate for the first batch with the software and larger model already loaded. Later batches can reuse the small model.

## All nine timings

Each result shows elapsed seconds for the same 240 headlines, processed one at a time.

| Run | Larger model | JJM chooses | Small model |
| --- | ---: | ---: | ---: |
| 1 | 69.633 | 37.725 | 0.575 |
| 2 | 68.885 | 38.858 | 0.536 |
| 3 | 62.509 | 14.889 | 0.556 |

Every method repeated its own answers and call counts across runs. Times varied, especially the third JJM run. We did not isolate the cause. Even the slowest JJM run finished sooner than the fastest run using the larger model alone. The **45% reduction** uses each method’s median. We rotated the order across runs so each method went first, second and last once.

This measures processing time on one setup. Other machines, network conditions, workloads or ways of batching requests can change the result.

## What ran where?

The small model learned word patterns from earlier headlines using TF-IDF and logistic regression. It ran on the processor of the Windows computer running JJM. AutoTrust JEV, the larger model, ran through Ollama on a MacBook over a private connection. No cloud inference was involved.

The small model picked a section first. If its highest score fell below 0.70 and the decision passed its checks, JJM asked JEV. We kept the cutoff from the [service update study](/log-checks.html#public). The score is a ranking signal. It does not predict the percentage of answers that will be correct.

The clock included decisions, checks and round trips between the two computers. Direct JEV received raw titles and had its model version checked before each batch. The router included its regular heading in front of each title it sent and checked JEV’s version on each referral. Both used the same question, four options and JEV version. Input preparation, warm-up, writing files and checking against labels were outside the timer. We warmed each approach with one earlier headline. We did not cache answers in JJM or reset the model server between passes.

## Where the headlines came from

We used Fabio Gasparetti’s [News Aggregator](https://doi.org/10.24432/C5F61C) from the UCI Machine Learning Repository, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We removed repeated titles, grouped headlines by story and split at July 1, 2014. The earlier pool contained 23,008 titles from 5,822 stories. The small model learned from 18,406 titles, with 4,602 set aside for validation.

We chose 240 of 1,383 later stories by a fixed ordering of story identifiers, taking one title per story. No story ID appeared on both sides of the split. Similar topics can recur and we cannot rule out a model having encountered these public headlines during earlier training.

[Read the frozen plan](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/trials/news-protocol.md) · [View the measurements](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/trials/news-results.json) · [Run the comparison](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/NEWS.md)

[See how JJM chooses](/routing) · [Compare service updates](/log-checks.html#public) · [Try a sample report](/bike-shop.html)
