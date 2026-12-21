# Can JJM learn which corrections to reuse?

[Change the costs and follow each block](../site/static/feedback-costs.html) · [Block data](../site/static/benchmarks/feedback-blocks.csv) · [Study plan](../trials/feedback-protocol.md) · [Scores](../trials/feedback-report.json) · [Later uses](../trials/feedback-reuse.json)

**Keep the current router.** On 1,143 fresh UCI stories, learning from corrections raised routed accuracy before review from 87.31% to 87.43%. After review it slipped from 90.93% to 90.88% and the work took an estimated **22.10 minutes longer**. Roughly half of the proposed rules never changed a later answer.

The small model was our primary test because [earlier rules](RULES.md) helped it on Wikinews. Here it also lost time. The exception was AutoTrust JEV on its own. Learning with safeguards saved an estimated **13.23 minutes** and gained one percentage point after review. Without feedback from later repairs, the saving disappeared. Even the fastest JEV policy needed about an hour more than routing without rules.

We measured model and rule processing. We simulated reviewers, approvals, reversals and repair effort. Accuracy means agreement with one archive section. There were no human sign-offs, changes to model weights or production policy changes.

## Two equally convincing proposals

In the first simulated history for routed JJM, these rules both had two supporting corrections in two different blocks, two prior matches and zero observed losses.

* **Business → Science and technology when the title contains “cars”.** A correction from review in block 2 and a later repair of a block 1 decision were available by the end of block 3. The rule fixed two more answers in blocks 5 and 6. Only one of them was in the review queue.
* **Entertainment → Science and technology when the title contains “record”.** Reviewers made those corrections in blocks 4 and 6. After promotion, the rule spoiled two correct answers in blocks 8 and 10. Both were outside review. The first repair came back at the end of block 10, too late to prevent the second error. JJM withdrew the rule then.

The second rule appeared in 161 of the 200 histories and was withdrawn in all 161. The first appeared in all 200 and was withdrawn in seven. These examples illustrate the mechanism. Looking back at these outcomes to pick which words to allow would invalidate a fresh test. The [local history](#reproduce-the-study) separates the evidence visible at proposal time from later results.

## What changed on the same coverage

Each strategy covers all 1,143 headlines. Each model has a fixed queue of 114 checks across its strategies. Counts and times are means over 200 simulated histories. **After checks** is measured before downstream repairs. **Total** adds measured warm processing to modeled human work without overlap. Comparisons use unrounded values.

| Model and policy | Raw | After checks | Errors inside / outside checks before review | Human min | Machine sec | Total min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Small, no rules | 83.29% | 86.89% | 53 / 138 | 499.71 | 4.94 | 499.79 |
| Small, guarded | 83.33% | 86.83% | 51.37 / 139.12 | 522.05 | 5.20 | 522.14 |
| JEV, no rules | 84.51% | 88.21% | 54 / 123 | 455.16 | 450.36 | 462.67 |
| JEV, guarded | 85.90% | 89.21% | 48.87 / 112.30 | 441.93 | 450.60 | 449.44 |
| Routed, no rules | 87.31% | 90.93% | 53 / 92 | 361.48 | 172.91 | 364.36 |
| Routed, guarded | 87.43% | 90.88% | 50.80 / 92.89 | 383.57 | 173.14 | 386.46 |

**Where the routed time went.** Checks cost 28.50 minutes either way. Immediate edits went from 43.70 to 42.00, saving 0.85 minutes. The rules fixed 4.95 answers outside review and spoiled 5.85 there. Within review they fixed 4.21 and spoiled 2.01, where the reviewer could often catch the errors anyway. Overall, remaining errors rose from 103.71 to 104.20, adding 1.47 minutes of later work. Reviewing 17.85 proposals and 7.26 withdrawals added 21.48 minutes. Extra processing took about a quarter of a second.

**Where JEV gained.** Guarded rules fixed 23.95 answers and spoiled 8.12. Outside review the split was 15.22 fixed and 4.52 spoiled. Remaining errors fell from 134.79 to 123.33. The avoided repair work saved 34.37 minutes, enough to pay for rule oversight. JEV still made more errors than the router.

## What was worth reusing?

The [retrospective analysis](../trials/feedback_reuse.py) groups each promoted rule by the raw decisions it later changed during that history. “Unused” includes rules which never got a chance to act before the stream ended. “Even” means at least one use with equal numbers of fixes and losses, including a move from one wrong section to another. Shared decisions count toward each participating rule here. Accuracy, time and total changes count each story once.

| Guarded | Proposed | Unused | More fixes | Even | More losses | Withdrawn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | 19.00 | 12.86 | 2.82 | 1.00 | 2.33 | 3.38 |
| JEV | 18.80 | 8.16 | 5.72 | 0.79 | 4.13 | 8.87 |
| Routed | 17.85 | 8.99 | 3.96 | 0.28 | 4.62 | 7.26 |

A withdrawal depends on an observed reversal. A helpful rule can make one mistake and be withdrawn. A harmful rule can remain active when evidence arrives too late. For example, JEV without withdrawals fixed more mistakes but also introduced 17.71 new errors outside review compared with 4.52 under the guarded policy.

## Is it worth continuing to learn?

Each entry gives accuracy after review and total minutes. All rules start empty. Eager accepts a candidate with just one correction. Checked requires repeated support and keeps accepted rules. Guarded adds withdrawal after a single observed return to the original answer. Limited feeds back immediate checks only. Frozen learns like guarded through block 11 and then stops updating.

| Policy | Small | JEV | Routed |
| --- | ---: | ---: | ---: |
| No rules | 86.89% · 499.79 | 88.21% · 462.67 | 90.93% · 364.36 |
| Eager | 65.96% · 1,245.14 | 68.91% · 1,144.47 | 64.35% · 1,298.25 |
| Checked | 86.54% · 530.97 | 89.78% · 424.46 | 90.78% · 385.14 |
| Guarded | 86.83% · 522.14 | 89.21% · 449.44 | 90.88% · 386.46 |
| Limited | 86.73% · 511.56 | 88.29% · 470.82 | 91.04% · 373.96 |
| Frozen | 87.02% · 503.61 | 88.90% · 446.65 | 90.74% · 377.53 |

* **One correction is weak evidence.** Eager could promote a broad instruction such as switching to the runner-up section. For the small classifier it changed about 388 answers, fixed 56 and lost 308. The rest moved between wrong answers.
* **Delayed feedback mattered most for JEV.** Guarded saved 13.23 minutes compared with JEV alone. With only immediate feedback, the same screen added 8.16 minutes. Keeping all repeatedly supported rules saved 38.21 minutes against JEV alone, with more unreviewed harm. This was a secondary comparison.
* **The cheapest extra accuracy for routed JJM was still expensive.** Immediate feedback alone yielded the highest mean score, 91.04%, about 1.34 extra matches over no rules at 9.60 more minutes. It saved time in only 18 of 200 histories.

To isolate the value of continued updates, compare only the **last 593 stories**. All first 550 decisions and feedback histories already agree for these two policies. The frozen arm still logs later repairs and pays for them. It ignores their labels and leaves all rules in place.

| Model | Continue updating, after checks | Freeze, after checks | Continue, min | Freeze, min |
| --- | ---: | ---: | ---: | ---: |
| Small | 86.16% | 86.53% | 284.08 | 265.56 |
| JEV | 90.50% | 89.90% | 212.41 | 209.63 |
| Routed | 92.11% | 91.83% | 182.33 | 173.40 |

Continued updating bought a little accuracy on two paths. It cost more on all three. No path satisfied the requirement to improve both second-period accuracy and time. The primary guarded strategy also failed its separate test for better agreement after checks, fewer unreviewed mistakes and savings in both human and total time.

## How much hangs on the scenario?

We paired reviewer behavior by story and seed. The table shows the central 95% of the paired differences across those histories and the count that saved time at the default repair cost. Positive numbers favor guarded over no rules. The last three columns change only the price of repairing each remaining error.

| Model | After checks, points | Minutes saved | Faster histories | Mean saved at 1 min | At 3 min | At 10 min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | −0.35 to +0.09 | −32.00 to −16.00 | 0/200 | −20.81 | −22.34 | −27.70 |
| JEV | +0.26 to +1.57 | −13.50 to +33.50 | 140/200 | −9.68 | +13.23 | +93.41 |
| Routed | −0.35 to +0.26 | −32.50 to −11.50 | 0/200 | −21.12 | −22.10 | −25.53 |

JEV’s guarded rules broke even at about **111 seconds per later repair**. Checked JEV broke even at 52 seconds. These are conditional thresholds on the same stories. The ranges capture reviewer randomness only. No one timed actual human work. No comparison with a fully manual desk was made.

## How the experiment works

1. **Start with unseen story groups.** The [previous study](RULES.md) had a labeled history for discovering exceptions. Here we used a new stream from [UCI](NEWS.md) to observe learning over more blocks. The protocol was fixed at `e7df681` before measuring new predictions. We reused the earlier split, excluded the original 240 test stories, removed duplicate titles, checked that whole story groups stayed on one side of July 1, 2014 UTC, and sorted one title per remaining story by timestamp and record ID. July 1 through August 28 contained 329 business, 273 science and technology, 319 entertainment and 222 health stories. Distinct story IDs can still cover related events.
2. **Hold predictions fixed.** The small model used 23,008 earlier titles from 5,822 stories, with 18,406 in the fit itself. We measured one warm title pass per model. The routed replay uses the small answer and substitutes JEV below 0.70 top weight, charging 426 of the 1,143 JEV calls in addition to all small-model calls. This estimates processing time from paired measurements. Live router latency and between-run prediction variability remain unmeasured.
3. **Decide first.** Lock 22 blocks of 50 and a final 43, one block at a time. Check the smallest original top-two gaps, five per full block and four at the end. Use the same random draws for a story and seed across policies. A simulated reviewer fixes a checked mistake with probability 0.80 and spoils a correct answer with probability 0.02 by switching to the highest-ranked other option. Review decisions become visible only at block end. Return the correct label for each residual error after two more full blocks, replacing that story’s earlier vote. Charge for remaining errors even if their labels arrive too late. Ignore unreviewed silent successes as labels. A rule agreeing with its own unchanged output earns no new supporting vote.
4. **Nominate from observed corrections.** The [learner](../trials/feedback_learn.py) uses fixed templates involving the original section, runner-up, title words, related cues and an optional gap below 0.50. A cue needs five earlier stories and 70% agreement on a section. The learner tracks every trigger, including unlabeled ones. Checked and guarded need supporting changes from at least two distinct story blocks, fixes on at least half the triggers and at least three fixes per observed loss. Rank by observed fixes minus losses, then more fixes, fewer matches and stable rule order. Each eligible block can submit one new proposal, effective next block. Conflicting targets keep the original answer. Rules never cascade or return after withdrawal.
5. **Pay for the work.** Simulate acceptance of every submitted proposal at 60 seconds each and inspection of each withdrawal at 30 seconds. Allow 15 seconds per check, another 30 per edit, and 180 for each downstream repair. Machine time includes the title calls, queue construction, feature preparation where used, matching and rule updates. Exclude archive I/O, reviewer simulation, research scoring and idle calendar time. The one-time small-model fit took 8.46 seconds. Warm-ups took 2.74 seconds for the small model and 65.79 seconds for JEV. They are separate from warm totals.

The scenario assumes every residual error is eventually found and repaired correctly. Real errors can stay invisible, approval can be selective, and topic assignments can be defensible in multiple sections. Learning changes which errors people see. The weaker and stronger models made different mistakes across different sources. Comparing the size of the gain here with the earlier Wikinews gain cannot isolate the effect of a learning method.

## Next test

Skipping the fee for every unused routed rule would save 8.99 minutes, still leaving a 13.11 minute penalty with decisions held fixed. A better test would also ask whether a candidate helps where reviewers usually miss errors.

**Wait for a new match before asking for approval.** Keep a proposed rule silent until a later headline would use it. Then show the editor the new case, the supporting edits and the strongest earlier counterexample. Test whether asking once at that moment beats immediate approval and ordinary review on a fresh time period. Count the time to decline a rule, merge overlapping proposals, and check new errors outside the queue. Keep the original router as the control.

## Reproduce the study

From the JJM checkout, the saved predictions, word features and histories are sufficient to score the experiment offline. Use new output paths. The full verification replays all 3,600 histories and compares the decisions and counts while retaining original timings. The reuse analysis separately replays the checked and guarded histories.

~~~sh
uv run python -m trials.feedback_scores
uv run python -m trials.feedback_scores --verify
uv run python -m trials.feedback_scores --report report.json --csv blocks.csv --viewer costs.html
uv run python -m trials.feedback_reuse --out reuse.json
~~~

The [small](../trials/feedback-cpu-stream.json), [JEV](../trials/feedback-jev-stream.json) and [routed](../trials/feedback-route-stream.json) records contain paired totals, block sums, rule frequencies and a complete seed-zero history for each policy. Each block’s `active` is its opening rule count. The whole-stream sum counts one unit per active rule per block. The CSV gives per-block means. The [calculator](../site/static/feedback-costs.html) shows cumulative results through a chosen block, using each story’s eventual repair cost even if its label returns later.

For a readable case history, use the [UCI archive](https://archive.ics.uci.edu/static/public/359/news+aggregator.zip) and an existing local output directory. The local HTML contains source titles. Open the routed history under “Support and withdrawal” to inspect the two examples above. Keep this file out of the site. The stored word hashes allow a dictionary lookup and should be treated as public data.

~~~sh
uv run python -m trials.feedback_data .scratch/news-uci.zip
uv run python -m trials.feedback_scores --archive .scratch/news-uci.zip --cases runs/feedback-cases-new.html
~~~

For new measurements, set `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `OMP_NUM_THREADS` to 1. Only the JEV collection command sends public headlines to the designated [private model server](AUTOTRUST.md). Use the pinned model. The small model, JEV and features each need one new file. Repeat the last command with `--model jev` and `--model route`, changing the output filename each time.

~~~sh
uv run python -m trials.feedback_features --archive .scratch/news-uci.zip --out features-new.json
uv run --extra text python -m trials.feedback_run --archive .scratch/news-uci.zip --model cpu --out cpu-new.json
uv run python -m trials.feedback_run --archive .scratch/news-uci.zip --model jev --ollama http://127.0.0.1:11434 --out jev-new.json
uv run python -m trials.feedback_stream --model cpu --features features-new.json --cpu cpu-new.json --jev jev-new.json --out cpu-stream-new.json
~~~

To score a separate set without overwriting the saved study, from the checkout run this snippet with `uv run python` after producing the three new streams.

~~~python
from pathlib import Path
from trials import feedback_scores as scores

records = {}
for name in scores.stream.MODELS:
    records[name] = scores.read(Path(f"{name}-stream-new.json"))
    inputs = scores.stream.inputs(name, Path("features-new.json"), Path("cpu-new.json"), Path("jev-new.json"))
    scores.audit(records[name], inputs)
report, data, table, examples = scores.produce(records)
scores.write_viewer(Path("new-comparison.html"), data)
scores.write(Path("new-blocks.csv"), table)
~~~

Data from Fabio Gasparetti, [News Aggregator](https://doi.org/10.24432/C5F61C), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We grouped and deduplicated stories, extracted title features and calculated decisions, review outcomes and timing scenarios.
