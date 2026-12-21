# Can JJM wait for a similar case before asking for approval?

[Explore costs over time](../site/static/recall-costs.html) · [322 block summaries](../site/static/benchmarks/recall-blocks.csv) · [Frozen plan](../trials/recall-protocol.md) · [Full results](../trials/recall-report.json)

**Yes. Waiting avoided 11 of roughly 20 approval requests on 1,125 June headlines.** It saved 11 minutes relative to immediate approval without changing a single decision. Both methods assumed acceptance. Compared with the original router, first-match approval still took **20.67 minutes longer** and reduced agreement after checks from 90.27% to 90.04%.

The more useful signal was **which individual case to check**. Asking someone to check a similar headline once saved an estimated 7.62 minutes over ordinary review in June and 18.72 minutes on the earlier July–August sample. Giving the same extra review budget to the closest model scores did slightly better in June and worse in July–August. Keep the current router and test memory as a way to prioritize reviews. Neither approval strategy improved both agreement and time over ordinary review.

These are retrospective replays. Model processing was measured. Human work, permission, follow-up repairs and any waiting are scenarios. The primary June test used a new time split and refit. The second window contains the exact stories that inspired the experiment.

## What JJM remembered about “space”

In the first June simulation an editor changed a technology answer to business on a headline about a Lockheed contract. A later repair did the same for another Lockheed contract headline. They had different archive story IDs and appeared in different blocks. Both mentioned **space**.

1. At the end of block 4, two corrections out of two matching headlines qualified a draft. It proposed sending technology headlines containing that word to business.
2. In block 7 the condition next matched. The headline was about astronauts and soccer. The simulated approver accepted the rule. It spoiled a correct decision and the ordinary review missed it.
3. In block 9, a story about an espresso machine for space landed in business too. It was outside the review queue. At the end of that block the first repair arrived, and JJM withdrew the rule.

Waiting saved nothing on this particular draft because it did recur. Both supporting edits concerned contracts with the same company. Different IDs and blocks did little to establish whether it would work beyond contract coverage. [Inspect the underlying cases locally](#reproduce-the-study).

## Where the time went

Results below average 200 paired reviewer histories per strategy on the same stories. **Raw** includes approved overrides. **After checks** includes human edits and precedes later repairs. **Human** includes checks, edits, downstream repairs, approvals, declines and withdrawals. **Total** adds measured processing without overlap. Differences use unrounded means.

### June · 1,125 stories

| Strategy | Raw | After checks | Checks | Remaining errors | Human min | Total min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary review | 86.58% | 90.27% | 112 | 109.52 | 378.40 | 382.00 |
| Immediate approval | 86.17% | 90.04% | 112 | 112.10 | 410.07 | 413.67 |
| First-match approval | 86.17% | 90.04% | 112 | 112.10 | 399.07 | 402.67 |
| Selective approval | 86.26% | 90.07% | 112 | 111.77 | 397.22 | 400.82 |
| Check each matching case | 86.58% | 90.70% | 129.03 | 104.67 | 370.77 | 374.37 |
| Same budget, random | 86.58% | 90.34% | 129.03 | 108.66 | 380.92 | 384.52 |
| Same budget, closest scores | 86.58% | 90.76% | 129.03 | 103.92 | 368.89 | 372.49 |

First-match approval fixed 3.67 original misses and spoiled 8.28 correct answers. Of the newly wrong answers, 3.09 fell outside review. The rule policy also averaged 6.34 withdrawals. The more selective screen declined 1.10 of 8.84 requests and still cost 18.82 minutes over ordinary review.

Checking matching cases instead added 17.03 inspections and 5.33 edits, costing 4.26 and 2.67 minutes respectively. Avoiding 4.85 downstream repairs saved 14.55 minutes. Of the extra items checked, 6.23 were originally wrong, compared with 7.21 for the next closest scores and 1.53 at random. Case memory finished faster than the closest scores in just 34 of 200 histories.

### July–August · 1,143 previous stories

| Strategy | Raw | After checks | Checks | Remaining errors | Human min | Total min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary review | 87.31% | 90.93% | 114 | 103.71 | 361.48 | 364.36 |
| Immediate approval | 87.43% | 90.88% | 114 | 104.20 | 383.57 | 386.46 |
| First-match approval | 87.43% | 90.88% | 114 | 104.20 | 374.58 | 377.47 |
| Selective approval | 87.48% | 90.95% | 114 | 103.48 | 369.20 | 372.09 |
| Check each matching case | 87.31% | 91.81% | 139.31 | 93.57 | 342.75 | 345.64 |
| Same budget, random | 87.31% | 91.06% | 139.31 | 102.22 | 364.54 | 367.42 |
| Same budget, closest scores | 87.31% | 91.44% | 139.31 | 97.83 | 353.48 | 356.36 |

The first-match policy fixed 9.16 mistakes and spoiled 7.85 correct answers, 5.85 outside review. Reviewers had to consider 7.26 withdrawals. Selective approval declined 3.18 of 7.36 requests. It recovered a little accuracy and still took 7.73 minutes longer than ordinary review.

Here the 25.31 extra case checks found 13.01 original errors. The next closest scores found 7.99 and random checks found 2.33. Using memory saved 10.72 minutes over checking the closest scores and won that comparison in all 200 histories. These stories led to the proposal for this study, so this favorable result needs an independent test.

## How much room is there for interruptions?

Waiting and immediate approval produced identical answers, feedback, drafts and withdrawals for every paired history. Waiting saved human and total time in all 200 histories in each period under the default scenario. Savings came from drafts that never triggered again. Several drafts can ask about one item, so requests may exceed interrupted cases.

| First-match approval | June | July–August |
| --- | ---: | ---: |
| Immediate requests → deferred requests | 19.81 → 8.81 | 17.85 → 8.86 |
| Distinct cases prompting a request | 8.03 | 7.81 |
| Of those, already in the ordinary queue | 5.44 | 3.87 |
| Mean blocks to first use among requests | 2.08 | 1.56 |
| Minutes saved vs immediate, no delay | 11.00 | 8.99 |
| With 30 s extra delay per request | 6.60 | 4.56 |
| With 120 s extra delay per request | −6.61 | −8.72 |
| Break-even delay per request | 75 s | 61 s |

### Cost of reviewing one case at a time

The default check is short. As a separate sensitivity, we charged extra time to read the precedent on **every** match, even when the story was already in the review queue. On average June displayed 42.59 examples but added only 17.03 checks. July–August displayed 35.07 examples and added 25.31 checks. This difference matters for what to show an editor.

| Minutes saved over ordinary review | June | July–August |
| --- | ---: | ---: |
| 3 min per repair, no additional reading time | 7.62 | 18.72 |
| 3 min per repair, 15 s extra reading per match | −3.02 | 9.96 |
| 3 min per repair, 30 s extra reading per match | −13.67 | 1.19 |
| 1 min per repair, no additional reading time | −2.08 | −1.56 |
| 10 min per repair, no additional reading time | 41.57 | 89.70 |

The saving disappeared above **10.7 extra seconds per example** in June and **32.0 seconds** in July–August under the three-minute repair scenario. With no extra reading charge the repair must cost at least about 86 seconds in June and 69 seconds in July–August to break even against ordinary review.

Across simulated reviewers, the central 95% of paired case-only savings against ordinary review ranged from 0.25 to 13.00 minutes in June and 8.75 to 26.25 minutes in July–August. The corresponding changes in accuracy after checks ranged from +0.09 to +0.62 and +0.61 to +1.14 percentage points. These ranges describe reviewer variability on two fixed datasets. They do not measure uncertainty on future news, or uncertainty in the assumed costs.

## How JJM remembers

The [plan](../trials/recall-protocol.md) was fixed at `600e145` before collecting predictions. This is an offline experiment with the original JJM router at the **0.70** threshold. The feedback mechanism lives under `trials/`. No model weights, production decisions or permissions changed.

* **Two separate test periods.** For the primary [June replay](../trials/recall-manifest.json), refit the small classifier and word associations from 18,528 titles in 4,697 groups strictly before June 1 UTC. The fit used 14,822 titles after internal holdout. Take one title per June story in recorded time order, breaking ties by ID. Deduplicate normalized titles globally and keep whole story groups on one side of each boundary. June contained 359 business, 283 science and technology, 305 entertainment and 178 health stories. June was in the training pool for previous studies. It is held out from the current fit. The July–August replay uses the [earlier study](FEEDBACK.md) and its original predictions, trained on the earlier pool including June. Start each stream with empty memory and keep results separate.
* **Decide before releasing feedback.** Group stories in blocks of 50 plus the remainder. Review roughly 10% per block with the smallest original difference between the top two weights. The same baseline checks apply to every strategy. A simulated reviewer corrects a checked miss 80% of the time and spoils a correct answer 2% of the time. The archive supplies the reference section. All review results enter memory after the block closes. A remaining error returns as a repair after two additional full blocks. Replace its earlier vote and pay the repair cost even if no decision can benefit. Unchecked successes provide no labels.
* **Store a candidate.** The [original guarded screen](../trials/feedback-protocol.md) tracks when an original section and a title condition recur. Conditions can include a word, the runner-up, a section cue or a narrow gap. Supporting corrections must come from at least two blocks, cover half of all prior triggers and outnumber known losses at least three to one. Rank by fixes minus losses, then more fixes, fewer exposures and a stable tie-break. Retain at most one new draft per nonfinal block. A suggested change cannot reinforce itself through mere confirmation.
* **Ask before the new decision.** Immediate and first-match approvals both assume acceptance. A dormant draft has no permission. When its exact condition next recurs, the [memory](../trials/recall_memory.py) can show the current case, prior supporting edits and known counterexamples. Waiting blocks that decision until permission arrives. The permission discloses no new label. Conflicting targets keep the original answer. A later observed return to the original answer retires the applied rule. Count overlapping requests separately and classify each item once.
* **Try two other uses of memory.** Selective approval requires the current runner-up to agree with the proposed destination and the evidence to still pass. It charges for a decline and never resubmits that draft. Case-only review uses the earliest matching draft with surviving support to flag an individual headline. It can show an example on a routine check or add one inspection to the block’s queue. Multiple matches still produce just one inspection. A case review never changes a machine answer or grants permission for future cases. It can produce a human edit, which becomes feedback.
* **Match the review budget.** In each history and block, give two controls precisely the number of extra inspections selected by case review before seeing any check outcomes. One picks remaining cases at random. One picks the next smallest margins. Both use the same original model scores. These controls isolate selection at the same workload. The experiment gives no improvement in reviewer skill from reading an example.

### How time is counted

Assume **15 seconds per check, 30 per edit, 180 per later repair, 60 per approval or decline and 30 per withdrawal**. Checking a story and deciding whether to permit a standing rule are separate tasks. The default first-match answer is available as soon as that policy inspection finishes. Extra waiting increases elapsed time only. A case-only review can join the ordinary queue, without a synchronous policy decision. The base scenario includes reading the example within the check. The calculator allows an extra reading price on every displayed example, including matches in the ordinary queue.

A serial total adds human work, warm processing and any waiting without overlap. It counts eventual repairs on the block that caused them. Accuracy is agreement with one archive tag after checks and before those repairs. The scenario assumes all remaining errors eventually come to light and are fixed correctly. Neither the simulated approval policy nor the editor model measures what real people would do. We did not measure a fully manual workflow.

### What we measured

We obtained one warm title pass per model in June. The small model took 3.39 seconds and AutoTrust JEV took 466.41 seconds for all 1,125 titles. The replay charged all small-model calls and 510 JEV calls selected by the threshold. June processing was 216.05 seconds with ordinary review and 216.32 with memory. The earlier July–August logs charged 426 JEV calls alongside the small model. Processing there took 172.92 seconds with ordinary review and 173.15 with memory.

Measured processing includes ranking, cue construction for memory strategies, matching, assembling evidence and updating memory. The random and closest-score comparisons receive their review budgets from the experiment. They incur no cost for generating that budget. It excludes file operations, simulated human responses and research scoring. Fit and warm-up were separate. June took 9.09 seconds to fit and 1.40 and 64.27 seconds to warm the small model and JEV respectively. July–August took 8.46 seconds to fit and 2.74 and 65.79 seconds for warm-up. Processing is estimated from measured calls under Python 3.12.13, scikit-learn 1.9.1 and the pinned AutoTrust model on Ollama 0.40.24. We did not measure wall time in a live routed desk.

During verification we corrected two reporting details before the final runs. The timeline now preserves fractional mean inspection counts. Matching cases already in the ordinary queue receive examples and incur optional reading time without a second inspection. Replaying July–August after this change preserved the decisions and check counts.

## What to try next

**Can memory find mistakes that confidence misses at a fixed review budget?** Keep the original queue size. Compare the closest scores alone against reserving a few slots for cases with earlier corrections. Show a short reason on demand and time how long someone actually reads it. Test whether corrections from distinct subjects or events carry more weight than two accounts of the same kind of contract. Record which mistakes the displaced checks would have caught. Declare the allocation and matching criteria before scoring a new source.

## Reproduce the study

The [June](../trials/recall-june.json) and [July–August](../trials/recall-repeat.json) files record per-history totals, counts by block, fingerprints of each history and a complete first example. Scoring uses saved predictions and needs no server. The full check repeats all 2,800 histories and compares the decisions, requests, counts and withdrawals. The previous study supplies a separate check of the original router and immediate-approval results. New timings cannot reproduce the original clocks exactly.

~~~sh
uv run python -m trials.recall_scores
uv run python -m trials.recall_scores --verify
uv run python -m trials.recall_scores --viewer timeline.html --csv blocks.csv --report scores.json
~~~

To inspect the evidence and outcomes for the first simulated reviewer history in each period, use the [original archive](https://archive.ics.uci.edu/static/public/359/news+aggregator.zip) in the ignored local directory. Choose an unused filename. The case history contains titles and stays out of the site. The public timeline and CSV use aggregates. The stored word hashes can be matched against known words.

~~~sh
uv run python -m trials.recall_data .scratch/news-uci.zip
uv run python -m trials.recall_scores --archive .scratch/news-uci.zip --cases runs/recall-cases-new.html
~~~

For a new measurement, set `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `OMP_NUM_THREADS` to 1. Only the JEV command sends public titles and the section task to an authorized [private server](AUTOTRUST.md) with the pinned model. The other window deliberately reuses its original model passes.

~~~sh
uv run --extra text python -m trials.feedback_run --june --model cpu --archive .scratch/news-uci.zip --out cpu-new.json
uv run python -m trials.feedback_run --june --model jev --archive .scratch/news-uci.zip --ollama http://127.0.0.1:11434 --out jev-new.json
uv run python -m trials.feedback_features --june --archive .scratch/news-uci.zip --out cues-new.json
uv run python -m trials.recall_stream --window june --cpu cpu-new.json --jev jev-new.json --features cues-new.json --out june-new.json
uv run python -m trials.recall_stream --window repeat --out repeat-new.json
~~~

The scoring CLI always reads the saved study. To check different files in Python, supply them explicitly.

~~~python
from pathlib import Path
from trials import recall_scores as scores

records = {}
for window in scores.stream.WINDOWS:
    records[window] = scores.read(Path(window+"-new.json"))
    material = scores.stream.inputs(window, Path("cpu-new.json"), Path("jev-new.json"), Path("cues-new.json"))
    scores.audit(records[window], window, material, full=True)
report, viewer, table, examples = scores.produce(records)
print(report["windows"]["june"]["means"])
~~~

Data derived from Fabio Gasparetti’s [News Aggregator](https://doi.org/10.24432/C5F61C), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We grouped and deduplicated titles, measured predictions and simulated reviews and approvals.
