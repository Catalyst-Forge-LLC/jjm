# Can JJM predict which evidence will change an answer?

[Try the time calculator](../site/static/verify-costs.html) · [Inspect 1,188 paired decisions](../site/static/benchmarks/verify-decisions.csv) · [Study plan](../trials/verify-protocol.md) · [Complete results](../trials/verify-report.json)

**JJM found the stories where a passage could change JEV's mind. It struggled to predict whether the change would help.** On 198 held-out stories, the model trained to anticipate a switch put all nine changeable stories in its top 20. Its chosen passages fixed two mistakes and introduced three. The model trained to predict a net improvement fixed none and introduced one.

**Keep the title baseline for this task.** The planned combination of predicted gain and learned review risk missed its target. It took an estimated **26m 49s** per batch, 1m 17s longer than titles with the previous review queue. It matched 189 tags before review against 190 for titles. After 20 reviews we estimate 191.88 matches against 192.06. It did beat the [previous passage selector](EVIDENCE.md) with the previous queue by 59 seconds. The plan required an improvement over both.

These numbers describe the research harness. No change was made to JJM’s default routing. Machine operations were timed. **All human times, error rates during review and consequences are scenarios.** We have no measured human-only baseline.

## Where a second opinion helped

One story, archive row **20997**, described a basketball player's death in a helicopter crash. JEV chose sports from the title. The change predictor chose line 3 about the crash, which moved JEV to the archive's disasters section. The gain predictor chose line 5 about a basketball trip and kept sports. On that answer the learned review model put the article **126th** in line. Simply checking the narrowest gaps put it **eighth**, within the 20 available checks.

The opposite happened on **20979**, a citizenship ruling. Both learned selectors chose the opening paragraph about the judge. JEV switched from the archive's politics tag to crime and law. Each of the four other passages preserved the match. A changed answer can signal that two editorial categories fit the same event.

Open the [local viewer described below](#audit-the-result) to compare lines and scores. These examples illustrate agreement with one archive tag. They cannot establish how an editor would resolve the ambiguity.

## Accuracy and completion time

The same 198 answers per method feed each review queue. The table uses the earlier mixed queue throughout, then changes the queue on the final two lines. Errors inside and outside the queue are counted before any person acts. The last column adds machine and human time with no overlap.

| Evidence and queue | Bodies opened | JEV calls | Raw matches | Errors in / out | Expected matches after review | Machine | Human | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T · Titles, mixed | 0 | 198 | 190 | 3 / 5 | 192.06 | 80.39 s | 24m 11s | 25m 32s |
| A · Previous selector, mixed | 45 | 198 | 190 | 2 / 6 | 191.24 | 92.51 s | 26m 16s | 27m 48s |
| M · Close calls and leads, mixed | 20 | 218 | 188 | 4 / 6 | 190.88 | 92.45 s | 28m 07s | 29m 40s |
| D · Strongest challenge, mixed | 198 | 218 | 188 | 4 / 6 | 190.88 | 100.84 s | 28m 07s | 29m 48s |
| C · Predicted change, mixed | 198 | 218 | 189 | 3 / 6 | 191.06 | 101.53 s | 27m 11s | 28m 53s |
| G · Predicted gain, mixed | 198 | 218 | 189 | 4 / 5 | 191.88 | 102.02 s | 25m 07s | 26m 49s |
| **G · Predicted gain, learned risk** | **198** | **218** | **189** | **4 / 5** | **191.88** | **102.02 s** | **25m 07s** | **26m 49s** |
| G · Predicted gain, smallest gaps | 198 | 218 | 189 | 5 / 4 | 192.70 | 102.02 s | 23m 03s | 24m 45s |

**How to read the totals.** We kept the [desk study assumptions](DESK.md). Each of 20 reviews takes 15 seconds. Reviewers fix 80% of queued errors and spoil 2% of correct reviews. Any change takes another 30 seconds. Each error still present after review costs three minutes later. The fractional match counts are expectations before those later repairs.

For G with risk, 4 errors inside the queue yield 3.20 expected fixes, while the 16 correct decisions incur 0.32 new errors. That leaves 6.12 errors, including five outside the queue. Human work is **300 seconds checking + 105.6 seconds changing + 1,101.6 seconds repairing**. For T with mixed, the corresponding figures are 300, 82.2 and 1,069.2 seconds. Of the 77.4 extra seconds for G, 55.8 are human and 21.6 are machine time.

## Which evidence was useful?

The early selector A opens a story when the small title classifier's top weight is below 0.70. It chooses the passage that most separates the small classifier's two favorite sections. JEV makes one decision. All other methods start from JEV's title answer. M requests the lead on the 20 closest calls. D, C and G score every eligible passage locally, take the best per story and reread the top 20 stories. D favors the strongest rival to the original choice, C the highest chance of a switch, and G the estimated probability of a fix minus that of a loss. The second answer replaces the first.

The full experiment collected independent answers for all **894** title-plus-passage pairs. Each policy could see only the JEV answers it requested. A passage changed an answer on **17 pairs** (1.90%). Four were fixes (0.45% of pairs), ten spoiled a match and three switched between misses. The other 877 had no effect. The four fixes belonged to just **two of the eight** title misses. Even perfect hindsight could only raise 190 to 192. More paragraphs from the same story could not resolve the other six within the tested set.

| Policy | Passages sent | Fixed | Spoiled | Wrong to wrong | Unchanged | Switch AUC | Fix AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 45 | 1 | 1 | 0 | 43 | — | — |
| M | 20 | 2 | 4 | 1 | 13 | — | — |
| D | 20 | 1 | 3 | 0 | 16 | 0.900 | 0.924 |
| C | 20 | 2 | 3 | 0 | 15 | 0.990 | 0.987 |
| G | 20 | 0 | 1 | 1 | 18 | 0.182 | 0.245 |

AUC asks how often a pair with the event outranks a pair without it, giving half credit for ties. These are descriptive ranks across all candidates. The 894 pairs share 198 stories. C's high rank for fixes rests on four pairs. It also identified harmful switches. Across 20 random stories with one random passage each, the expected number of switches was 0.46 and the expected number of matches was 189.84.

The choice of passage mattered even **on the exact 20 stories chosen by G**. The first available line gave 189 matches across the batch. Uniform random lines averaged 189.77. D's strongest challenge gave 191, C's choice gave 190, and G's gave 189. G had selected both fixable stories, then preferred less useful evidence in each. The 191 is a diagnostic comparison on that particular subset. D choosing its own stories got 188.

## Which decisions should a person check?

Holding G's nine mistakes fixed, random reviews would include **0.91** mistakes on average. The mixed queue takes the 16 smallest gaps between the two highest final weights plus four wider-gap spot checks. Risk estimates error from the first and final weights, gaps, change flag, gap shift and final section. Value combines risk with expected time avoided, including the chance of spoiling a correct answer.

| Order on G | Errors in / out | Priority reviews | Priority errors in / out | Total at 3 min per miss | Total at 15 min per priority miss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mixed | 4 / 5 | 1 | 0 / 2 | 26m 49s | 51m 04s |
| Smallest gap | 5 / 4 | 2 | 0 / 2 | 24m 45s | 49m 14s |
| Learned risk | 4 / 5 | 2 | 0 / 2 | 26m 49s | 51m 18s |
| Expected minutes saved | 4 / 5 | 13 | 1 / 1 | 26m 49s | 44m 06s |

At a flat cost, checking the smallest gaps on G saved 2m 04s over learned risk and **47 seconds** over titles with mixed review. It put one more mistake in front of the reviewer than G with risk. On T, mixed, gap and risk each found three. The risk model also overestimated how many G decisions were wrong, predicting 15.55 against nine observed. One additional queued error is enough to change the recommendation on this small sample.

**Consequences were supplied to the model.** We designated 40 stories for simulated front-page placement by a fixed fingerprint independent of answers and tags. Once given that flag, value traded one ordinary error for a priority error inside the queue. It saved **7m 12s** over risk in this scenario, with the same expected final accuracy. This tests allocation under known costs. It does not show that JJM can discover which mistakes matter in a newsroom.

Two [exploratory checks](../trials/verify-explore.json) came after the primary comparison. They do not change the decision to keep the baseline.

1. **Would that time saving survive a different front page?** Across 5,000 seeded assignments of 40 priority stories, value was faster in 1,991 (39.8%). It saved 1m 33s on average but the median was **2m 24s slower**. Occasional large savings pulled up the mean. The middle 95% ranged from losing 4m 43s to saving 19m 35s.
2. **Could a likely switch trigger review without changing the answer?** Retain the title answers and send the 20 stories C would have reread to a person. All nine stories where any passage changed the answer appeared in those 20. Yet those reviews caught the same three title errors as mixed review and missed the same five. Local screening added 9.36 seconds, bringing the estimated total to 25m 41s. Reproduce both checks with `uv run python -m trials.verify_explore`. Its selection timer runs afresh.

## How much confidence to place in the result

| First path compared with second | Raw difference in percentage points | Expected post-review difference in points | Human minutes saved |
| --- | ---: | ---: | ---: |
| G risk vs T mixed | −0.51 [−1.52, 0.00] | −0.09 [−1.26, +1.11] | −0.93 [−6.50, +4.63] |
| G risk vs A mixed | −0.51 [−2.02, +1.01] | +0.32 [−1.18, +1.93] | +1.14 [−7.54, +9.85] |
| G risk vs C risk | 0.00 [−2.02, +2.02] | 0.00 [−1.36, +1.30] | 0.00 [−7.51, +6.79] |
| G risk vs G mixed | Same answers | 0.00 [−1.20, +1.20] | 0.00 [−5.42, +5.25] |
| G risk vs G gap | Same answers | −0.41 [−1.25, +0.03] | −2.07 [−6.36, +0.96] |
| G value vs G risk, higher priority cost | Same answers | 0.00 [−1.19, +1.19] | +7.20 [−8.06, +32.14] |

Brackets give descriptive 95% intervals over 5,000 paired resamples of stories, seed 20261220. A story keeps its decision and review membership, so review counts vary across draws. Models, queue ordering, timings and reviewer assumptions are held fixed. None of these comparisons establishes a repeatable labor saving.

* **No inspection.** Charging for every remaining mistake later gives T 25m 20s and G 28m 42s. Under perfect review of the original 20 (all errors fixed and no spoils), T mixed takes 22m 50s and G risk 23m 42s.
* **Repair cost.** With no later repair charge, G risk still takes 45 seconds more than T mixed. At one minute per residual error it takes 56 seconds more. At ten minutes the difference reaches 2m 33s. Against A mixed, G risk starts saving time at about 88 seconds per residual error.
* **Reading delay.** The text was already in memory. A one-second fetch charge per opened article adds 198 seconds to G and none to T. It would erase even G gap's 47-second advantage. The break-even delay there is about 0.24 seconds per story.
* **What to try next.** For the six title misses no candidate fixed, have a second editor independently record all acceptable sections and the consequences of misfiling. Then test a small set of explicit editorial rules on fresh cases. For example, should a death in transit be filed by cause or by the subject's profession? Measure time to retrieve, verify and correct, including later rework. This would test whether ambiguity in the task itself limits accuracy.

## Measuring the machine work

Primary times add the actual JEV request durations, in-memory extraction, required local scoring, selection and review ranking. The policy timer constructs all four rankings, even for the simple paths. It was under 0.04 seconds per batch. JEV took 92.63 seconds on G. Local scoring took 9.17 seconds and extraction 0.18 seconds. The six estimates reuse paired calls collected in different orders. They exclude research alternatives, initial data checks, fitting, warm-up and file I/O.

**Live confirmation.** A separate G run started from fresh title requests and issued only 20 chosen rereads. None of 198 title choices changed, although 76 weight vectors varied. All 20 selected passages, 198 final decisions and 20 risk review memberships matched the replay. The warm batch took **110.26 seconds** end to end, including 86.10 seconds on titles and 12.27 on reread requests. With the same review assumptions the live total is **26m 57s**. This checks one batch on this machine. It does not measure a typical production latency.

The complete measurement used **2,356 JEV calls**. Calibration used 1,043 (583.40 seconds), test alternatives 1,092 (620.43 seconds), confirmation 218, and warm-up three (53.98 and 0.38 seconds across the two runs). All calls completed. The full local feature passes took 6.96 and 9.35 seconds after 25.24 seconds of initial fitting and 5.53 seconds of local warm-up. Fitting the three logistic models took 0.79 seconds. Confirmation refitted the local classifiers in 28.58 seconds and warmed them in 5.69 seconds. One earlier local setup attempt stopped before training because it included the demo profile. The corrected collector selects the two intended classifiers explicitly.

The run used Python 3.12.13, scikit-learn 1.9.1, one BLAS/OpenMP thread, the pinned AutoTrust JEV digest recorded in the grid and Ollama 0.40.24 on a private server. The calibration coefficients matched an independent calculation made before the test passage passes finished.

## What the models knew

The four sections cover politics and conflicts, crime and law, disasters and accidents, and sports. We formed related-title groups across the archive, excluded groups containing a previous target section or an ineligible record, and kept one latest article from groups wholly inside one period. Only groups with unambiguous membership in the four new sections qualified. This changes the question and the mix of stories from [the earlier experiment](EVIDENCE.md). Scores across the two studies cannot measure improvement.

| Purpose | Period | Politics | Crime | Disasters | Sports | Articles |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Train local text models | Through 2013 | 3,629 | 1,599 | 1,305 | 839 | 7,372 |
| Learn JEV behavior | 2016–17 | 66 | 42 | 21 | 60 | 189 |
| Test once | 2019–22 | 98 | 40 | 46 | 14 | 198 |

* The small TF-IDF classifiers use unigrams and bigrams. The title model fitted 5,897 examples after its internal holdout. The passage model used the first eligible line or the title when missing, dropped four rows with duplicate inputs and fitted 5,894 after holdout. Each test candidate was scored locally as passage text alone.
* Each independent JEV request saw a title or a title and one passage from the same story. We allowed the first five distinct eligible lines, each capped at 320 characters, with checks for heading fragments and markup. JEV saw the four options and no tags, previous answer or ranking information. All 198 test stories had a passage. One calibration story had only its title.
* [Three logistic models](../trials/verify_policy.py) learned on the earlier period. A switch was rare. Among 854 calibration passages, six gained a match, four lost one, two changed between misses and 842 kept the title answer. The review model saw 73 misses in 1,043 calibration decisions, counting titles and alternatives. The same story can contribute several decisions. There are few useful changes to learn from and the section mix shifts sharply.
* Under the [overlap check](../trials/verify_overlap.py), none of the 894 test passages shared at least 30% of the union of five-word sequences with any of the 32,459 earlier passages. Two pairs within the test set crossed that threshold. The four articles cover separate animal deaths and separate announcements about troops leaving Afghanistan. We retained all four as planned. Related reporting, shared prose and possible pretraining exposure limit independence.
* A match means agreement with a Wikinews category. A real editor could accept another section. We did not ask people to classify these stories, judge the severity of errors or time their work.

## Audit the result

The [plan](../trials/verify-protocol.md) was frozen in `ebb37c4` before measurements. The [manifest](../trials/verify-manifest.json) records the selection rules, ordered label choices, line numbers and fingerprints. The [JEV calls](../trials/verify-grid.json), [local predictions](../trials/verify-local.json), [coefficients and timings](../trials/verify-models.json) and [live repeat](../trials/verify-confirm.json) are sufficient to rebuild the [analysis](../trials/verify-report.json) without a server. Use new output paths.

~~~sh
uv run python -m trials.verify_scores
uv run python -m trials.verify_scores --report report.json --csv decisions.csv --calculator costs.html
~~~

The CSV has six rows per article. A zero line means JEV received only the title for its final answer. The title column gives the common comparison even for A, which made no separate title call. A rank of 1 is first in line. Selection scores for D, C and G are on different scales. The calculator changes costs and review depth while preserving the original orders.

To inspect actual passages, place the [pinned archive](https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip) at `wikinews.zip`. Use an existing local `runs/` directory for the viewer. It holds headlines and excerpts, including all unselected alternatives. Keep it out of the public site.

~~~sh
uv run python -m trials.verify_data wikinews.zip
uv run python -m trials.verify_overlap wikinews.zip
uv run python -m trials.verify_scores --archive wikinews.zip --cases runs/verify-cases.html
~~~

For a new measurement, use an authorized [private server](AUTOTRUST.md) with the pinned model. The live commands transmit public titles and passages. Set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to 1. Record new files for every attempt.

~~~sh
uv run --extra text python -m trials.verify_local --archive wikinews.zip --out local.json
uv run python -m trials.verify_grid --archive wikinews.zip --ollama http://127.0.0.1:11434 --out grid.json
uv run --extra text python -m trials.verify_fit --grid grid.json --local local.json --out models.json
uv run --extra text python -m trials.verify_confirm --archive wikinews.zip --ollama http://127.0.0.1:11434 --models models.json --out confirm.json
uv run python -m trials.verify_scores --grid grid.json --local local.json --models models.json --confirm confirm.json
~~~

Source material by English Wikinews contributors via [MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/), licensed under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). We grouped stories, filtered and shortened prose, fingerprinted inputs and scored against archive categories. The project files contain derived records. The separate local viewer includes text.
