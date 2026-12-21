---
title: "Two news sources, one routing rule"
description: "Compare two news sources and estimate how long review and corrections would take with and without article excerpts."
order: 3
---

We tested two sets of 240 headlines. The same rule asked the larger model about 89 titles on UCI and 163 on Wikinews. The advantage in correct answers appeared only on the first set.

## How did the router do on UCI?

**JJM finished 31 seconds sooner than the larger model alone and got 10 more right.** It asked the larger model about 89 headlines. The small model handled the other 151 on its own.

| Approach | Time | Correct | Accuracy |
| --- | ---: | ---: | ---: |
| Larger model | 68.9 s | 206 | 85.8% |
| **JJM chooses** | **37.7 s** | **216** | **90.0%** |
| Small model | 0.56 s | 202 | 84.2% |

These are the middle times from three runs per approach. The small model was fastest. Asking for help on the less certain cases brought its score up by 14. A team that can tolerate more errors might prefer the small model alone.

## What happened on a second source?

We kept the same 0.70 cutoff and trained the small model on earlier English Wikinews titles. This time we gave JEV the same input and checked its version before every call in both paths.

| On 240 Wikinews titles | Median time | Correct | JEV calls |
| --- | ---: | ---: | ---: |
| Larger model, same input | 77.6 s | 217 | 240 |
| JJM chooses | 27.4 s | 216 | 163 |
| Small model | 0.82 s | 160 | 0 |

The table shows first-round label matches and median warm batch times. Fitting once took 3.30 seconds. JJM matched 216 labels in all three runs. The larger model matched 217, 216 and 216. The time saved ranged from 5.1 to 55.4 seconds across rounds.

In the first round three wrong answers became right and four right answers became wrong. A headline about Ebola antibodies stayed with the small model at a score of 0.884. It chose technology. The archive tagged it health, and JEV initially agreed. JEV changed its answer on a later pass. The cutoff is worth testing on the errors your team cares about.

The ten extra matches on the original sample came from science and technology. On Wikinews, JJM matched 55 of 58 in that section and JEV matched 56. They each matched 161 of the other 182. The sections came from community tags, and the model had fewer earlier titles to learn from.

[Compare all 240 decisions](/benchmarks/wikinews-decisions.csv) · [Read the protocol, all timings and limitations](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/WIKINEWS.md) · [English Wikinews contributors via MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/) · [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/)

## Does routing save an editor time?

We held back another 105 Wikinews articles. This time we also tested giving each model a short excerpt from the story. **Adding context helped more than routing.** One headline about melting ice made sense as an arts story once the model could read about the installation.

| On 105 more articles | Machine time | Matching tags | JEV calls | Estimated human time |
| --- | ---: | ---: | ---: | ---: |
| H · Titles to JEV | 28.5 s | 89 | 105 | 38m 47s |
| R · JJM routes titles | 12.1 s | 88 | 76 | 41m 47s |
| E · Titles and excerpts to JEV | 25.2 s | 93 | 105 | 26m 47s |
| L · JJM routes titles and excerpts | 12.2 s | 91 | 63 | 32m 47s |

Machine time is the median of three warm runs per approach. Five articles had no usable excerpt. With the same richer input, routing saved 13 seconds and made two additional mistakes. Both fell outside the review queue. **If a later repair takes more than 6.5 seconds**, the extra work outweighs the machine time saved on this batch.

Human times are scenarios. Each ten-item queue above included six mistakes. We allowed 15 seconds per inspection and 30 per change, assuming reviewers fix 80% of queued errors and introduce mistakes on 2% of initially correct reviews. Each error left takes three minutes to repair. We have no measured staff times.

[Change the assumptions in the calculator](/desk-costs.html) · [Download all 18 passes](/benchmarks/desk-decisions.csv)

The CSV includes S and C for the small model alone on titles and on titles with excerpts. Review rank 1 is first in line. Source and license are the same as for the Wikinews sample above.

## Can JJM choose the useful part of a story?

On 163 different Wikinews articles from 2013–14, JJM opened 114 stories and left 49 closed. **Choosing a passage matched five more section tags than always sending the opening paragraph.** Against titles alone the difference was two. Both gains are small enough to warrant another test.

A small model named the two most likely sections for each headline. When its top weight fell below 0.70, JJM looked for a passage that distinguished those sections. It considered up to five passages from the same article. On a story about sanctions, the lead described a meeting. A later paragraph explained restrictions on trade. Showing that paragraph moved the larger model from technology to the archive’s business tag. On an obituary, choosing a tribute over the cause of death cost a match.

| Evidence sent | Reads | JEV calls | Matches / 163 | Estimated human time | Total with machine time |
| --- | ---: | ---: | ---: | ---: | ---: |
| T · Titles only | 0 | 163 | 145 | 44m 38s | 45m 35s |
| L · Every lead | 163 | 163 | 142 | 51m 34s | 52m 30s |
| F · Lead if uncertain | 114 | 163 | 142 | 51m 34s | 52m 37s |
| P · Rank on every story | 163 | 163 | 147 | 42m 46s | 43m 56s |
| A · Rank if uncertain | 114 | 163 | 147 | 40m 42s | 41m 27s |
| R · Rank and route | 114 | 114 | 146 | 43m 42s | 44m 9s |

R kept the small model’s answer on closed stories. All other methods asked JEV about every title. A and P gave the same answers in the first round. Their review queues differed. A put one more mistake within the 16 reviews, worth about two minutes of estimated labor. That advantage disappeared in round two. With the same number of articles opened at random and ranked passages, the average was 146.4 matches. JJM scored 147. The strongest result here is that the choice of passage mattered. The trigger for opening the article still needs testing.

The same review rates and unit costs from the 105-article study apply here. Counts use the first run. Serial totals combine estimated labor with median warm machine time across three rounds. The article bodies were in memory. The calculator lets you add a delay for getting each story.

[Compare evidence and review costs](/evidence-costs.html) · [Download all 3,097 decisions](/benchmarks/evidence-decisions.csv)

The CSV includes one extra comparison, X, which picked one passage per story by a fixed random ordering. Each line number refers to the archived article. Source text is excluded. Derived from [English Wikinews contributors via MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/) under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/).

## When should a person check?

On 198 different Wikinews articles, we tried to predict which passages might change an answer. The top 20 stories included all nine where any tested passage could move JEV. Accepting the selected passages fixed two mistakes and introduced three. A separate model tried to predict which changes would help. It fixed none and introduced one.

| Method | Raw matches | Errors in 20 reviews | Expected accuracy after review | Estimated total |
| --- | ---: | ---: | ---: | ---: |
| Titles with close calls and spot checks | 190 | 3 of 8 | 97.00% | 25m 32s |
| Predicted gain with learned risk | 189 | 4 of 9 | 96.91% | 26m 49s |
| Same answers with closest calls first | 189 | 5 of 9 | 97.32% | 24m 45s |

One extra error inside the queue changed the result. The planned combination of predicted gain and risk took 77 seconds longer than the title baseline. It screened every body and made 20 extra calls. A live repeat selected the same passages, final answers and review set.

The totals combine timed operations and assumed human work with no overlap. Allow 15 seconds to check, 30 seconds to change an answer, 80% of reviewed errors fixed, 2% of correct reviews spoiled and three minutes per remaining error. Accuracy counts matches to archive tags before later repairs. Sections and years differ from the earlier studies.

[Try 24 combinations and change the repair costs](/verify-costs.html) · [Download 1,188 article decisions](/benchmarks/verify-decisions.csv)

The calculator can assign 15 minutes per missed priority story. Priority is simulated. The CSV contains section decisions, original line numbers and queue positions. Derived from [English Wikinews contributors via MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/) under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/).

## Can reviewers reuse a correction?

We tried turning recurring disagreements into proposed exceptions. We used 700 earlier articles for discovery, 689 for validation and 391 new articles for testing. Each classifier generated eight proposals. A strict screen rejected them all. One exploratory policy kept four small-model rules that had fixed at least three cases per spoiled answer in validation and met minimum evidence requirements.

| Method | Raw matches | Expected accuracy after 39 checks | Estimated first batch | Later batch |
| --- | ---: | ---: | ---: | ---: |
| AutoTrust JEV alone | 365 | 95.67% | 68m 21s | 68m 21s |
| JEV, inspect and decline all eight | 365 | 95.67% | 85m 58s | 68m 21s |
| JEV, apply all eight | 354 | 93.69% | 110m 41s | 93m 04s |
| Small classifier alone | 301 | 80.98% | 241m 06s | 241m 06s |
| Small classifier, exploratory four | 328 | 85.99% | 186m 59s | 178m 45s |

The four exceptions saved an estimated 54 minutes against the small classifier alone. Two new mistakes fell outside the review queue. JEV alone still needed much less repair work. A separate assistant-drafted instruction for the politics and crime categories improved JEV by just one match. We would keep the stronger model's original policy.

The first batch pays for computing historical decisions and checking every proposal once at a minute each. The estimates use the same review and repair assumptions above. Human approvals and labor are simulated. No proposal is active.

[Compare approval costs and reuse](/rules-costs.html) · [Inspect all 3,910 decisions](/benchmarks/rules-decisions.csv)

The calculator covers the mined rules and review alerts for both models. The separate editorial instruction was a follow-up. Derived from [English Wikinews contributors via MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/) under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/).

## Does learning from corrections save time?

**The original router finished fastest.** We saved 1,143 other UCI stories for a chronological test. We let JJM see simulated edits after each block and return corrected labels two full blocks later for remaining errors. The learner could propose one rule at a time. Each needed corrections from different blocks and had to cover at least half of all earlier matches, with at least three fixes per known loss. In the guarded version, one observed return to the original answer withdrew the rule.

| Title strategy | Before checks | After checks | Human minutes | Total minutes |
| --- | ---: | ---: | ---: | ---: |
| Small model | 83.29% | 86.89% | 499.71 | 499.79 |
| Small model with guarded rules | 83.33% | 86.83% | 522.05 | 522.14 |
| AutoTrust JEV | 84.51% | 88.21% | 455.16 | 462.67 |
| JEV with guarded rules | 85.90% | 89.21% | 441.93 | 449.44 |
| JJM routing | 87.31% | 90.93% | 361.48 | 364.36 |
| JJM routing with guarded rules | 87.43% | 90.88% | 383.57 | 386.46 |

Half of the router’s proposed rules never changed a later decision. Outside review, the rules corrected about five mistakes and introduced nearly six. Paying for proposals and withdrawals added another 21 minutes. On JEV alone the same approach prevented enough repairs to save 13 minutes. When we withheld the later corrections and only fed back immediate reviews, JEV lost that saving.

These are averages across 200 simulations of the same stories. Each run checks 114 headlines at 15 seconds each, allows 30 seconds per edit and charges three minutes for each error still present after review. We assume a reviewer fixes 80% of checked errors, spoils 2% of correct answers, accepts every proposed rule at one minute each and reviews withdrawals at 30 seconds each. Serial totals add measured warm processing to modeled labor. Routing reuses timed predictions from each model. No rule is active.

[Compare all six strategies over time](/feedback-costs.html) · [Download results by block](/benchmarks/feedback-blocks.csv)

Derived from Fabio Gasparetti’s [News Aggregator](https://doi.org/10.24432/C5F61C) in the UCI Machine Learning Repository under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original 240 UCI stories below were excluded.

## Can approval wait until the next match?

**Yes.** In a separate replay of 1,125 June headlines, waiting for a similar case cut the average number of rule inspections from 19.8 to 8.8. The reviewer always approved in this comparison. Both policies changed exactly the same decisions. Waiting saved **11 minutes** over immediate approval, yet still took 21 minutes longer than keeping the original router.

One draft grew out of two Lockheed contract stories. It suggested moving technology headlines mentioning “space” to business. When the condition next matched, the story concerned astronauts playing soccer. Another was about coffee in space. Accepting that proposal spoiled both decisions in the first simulation.

| Strategy for the June replay | After checks | Total minutes |
| --- | ---: | ---: |
| Ordinary review | 90.27% | 382.00 |
| Approve every draft immediately | 90.04% | 413.67 |
| Approve at first match | 90.04% | 402.67 |
| Check matching cases individually | 90.70% | 374.37 |
| Spend the same extra checks on close calls | 90.76% | 372.49 |
| Spend the same extra checks at random | 90.34% | 384.52 |

Reviewing individual matches also helped on the earlier July–August sample of 1,143 stories. There, it beat the closest scores by nearly 11 minutes. The better way to spend extra checks depended on the period. An extra 11 seconds to read each example would erase June’s savings against ordinary review.

We refit the small model using only stories before June. June stories had served as training data in earlier studies. Each period has 200 simulated histories, using the same review and correction costs as above. These serial totals include model processing, human work and repairs, with no added delay before an approval. No rule was deployed.

[Compare the two periods, including reading and waiting time](/recall-costs.html) · [Download block results](/benchmarks/recall-blocks.csv)

Derived from Fabio Gasparetti’s [News Aggregator](https://doi.org/10.24432/C5F61C), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Which answers changed on UCI?

Compared with asking the larger model every time, JJM fixed **13 mistakes** and introduced **3**. All 13 gains came from headlines the small model handled alone. Two new errors came from that same group. The third came from a headline that went to the larger model with JJM’s standard input heading.

Compared with the small model alone, asking for help fixed 18 mistakes and introduced 4. JJM still missed 24 headlines. The scores measure agreement with the categories in the source data.

[Download the 240 decisions as a CSV](/benchmarks/news-decisions.csv). Each row shows the original UCI record number, the reference category, all three answers and whether JJM asked the larger model. The file contains no headline text.

## Does the UCI time saving include setup?

Training the small model once took **6.95 seconds**. Adding that to the middle batch time gives 44.7 seconds, about 24 seconds less than using the larger model alone. That’s an estimate for the first batch with the software and larger model already loaded. Later batches can reuse the small model.

## All nine UCI timings

Each result shows elapsed seconds for the same 240 headlines, processed one at a time.

| Run | Larger model | JJM chooses | Small model |
| --- | ---: | ---: | ---: |
| 1 | 69.633 | 37.725 | 0.575 |
| 2 | 68.885 | 38.858 | 0.536 |
| 3 | 62.509 | 14.889 | 0.556 |

Every method repeated its own answers and call counts across runs. Times varied, especially the third JJM run. We did not isolate the cause. Even the slowest JJM run finished sooner than the fastest run using the larger model alone. The **45% reduction** uses each method’s median. We rotated the order across runs so each method went first, second and last once.

This measures processing time on one setup. Other machines, network conditions, workloads or ways of batching requests can change the result.

## How we measured the UCI run

The small model learned word patterns from earlier headlines using TF-IDF and logistic regression. It ran on the processor of the Windows computer running JJM. AutoTrust JEV, the larger model, ran through Ollama on a MacBook over a private connection. No cloud inference was involved.

The small model picked a section first. If its highest score fell below 0.70 and the decision passed its checks, JJM asked JEV. We kept the cutoff from the [service update study](/log-checks.html#public). The score is a ranking signal. It does not predict the percentage of answers that will be correct.

The clock included decisions, checks and round trips between the two computers. Direct JEV received raw titles and had its model version checked before each batch. The router included its regular heading in front of each title it sent and checked JEV’s version on each referral. Both used the same question, four options and JEV version. Input preparation, warm-up, writing files and checking against labels were outside the timer. We warmed each approach with one earlier headline. We did not cache answers in JJM or reset the model server between passes.

## Where the UCI headlines came from

We used Fabio Gasparetti’s [News Aggregator](https://doi.org/10.24432/C5F61C) from the UCI Machine Learning Repository, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We removed repeated titles, grouped headlines by story and split at July 1, 2014. The earlier pool contained 23,008 titles from 5,822 stories. The small model learned from 18,406 titles, with 4,602 set aside for validation.

We chose 240 of 1,383 later stories by a fixed ordering of story identifiers, taking one title per story. No story ID appeared on both sides of the split. Similar topics can recur and we cannot rule out a model having encountered these public headlines during earlier training.

[Read the frozen plan](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/trials/news-protocol.md) · [View the measurements](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/trials/news-results.json) · [Run the comparison](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/NEWS.md)

[See how JJM chooses](/routing) · [Compare service updates](/log-checks.html#public) · [Try a sample report](/bike-shop.html)
