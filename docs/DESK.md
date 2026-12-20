# How much work is left after routing?

[Interactive calculator](../site/static/desk-costs.html) · [All decisions as CSV](../site/static/benchmarks/desk-decisions.csv) · [Protocol](../trials/desk-protocol.md) · [Manifest](../trials/desk-manifest.json) · [Timed runs](../trials/desk-results.json)

**Give the model a little more of the story.** On 105 previously unused Wikinews articles, adding a short excerpt raised the larger model’s score from 89 to 93 matching section tags. Routing with the same evidence matched 91, used 40% fewer larger-model calls and saved 13 seconds of machine time. Its two additional errors fell outside the review queue. At three minutes per later repair they cost **six extra minutes of human work**.

For a desk with excerpts already available and expensive mistakes, I would test the larger model on every article first. Keep routing as a candidate when capacity is scarce. The clocks and decisions below are measured. **Nobody timed human work.** The labor figures are scenarios, and matching an editor’s tag is an imperfect proxy for a decision worth correcting.

## One batch, six approaches

JEV is the larger AutoTrust model. The small model is a fitted TF-IDF classifier. JJM routed a story to JEV only when the small model’s top weight was below 0.70. All six paths used the JJM contract. The two always-JEV paths isolate the effect of selective routing with the same rendering and checks.

| Input and method | Tag matches / 105 | JEV calls | Errors inside / outside 10 reviews | Median machine time | Estimated human time | Estimated serial total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S · Title, small only | 61 | 0 | 7 / 37 | 0.27 s | 120m 43s | 120m 43s |
| H · Title, always JEV | 89 | 105 | 6 / 10 | 28.50 s | 38m 47s | 39m 15s |
| R · Title, routed | 88 | 76 | 6 / 11 | 12.07 s | 41m 47s | 41m 59s |
| C · With excerpt, small only | 75 | 0 | 5 / 25 | 0.69 s | 82m 51s | 82m 52s |
| E · With excerpt, always JEV | **93** | 105 | 6 / 6 | 25.21 s | **26m 47s** | **27m 12s** |
| L · With excerpt, routed | 91 | 63 | 6 / 8 | 12.22 s | 32m 47s | 32m 59s |

The prespecified comparison, **L against H**, changes both routing and input. It clears the pilot screen of lower modeled human and serial time with at most two extra mistakes. It saves six minutes of human time and 6m 16s in serial work. Four decisions improved and two got worse, a gain of 1.90 percentage points with a descriptive paired 95% interval of −2.86 to +6.67 points. That range includes a loss. The result warrants another test.

* **Change just the input.** E gained four matches over H with zero losses (+3.81 points, interval +0.95 to +7.62), worth 12 modeled minutes. L gained five and lost two against R, saving nine modeled minutes and 13 calls. The small model alone gained 18 and lost four.
* **Change just the routing.** On titles, R saved 16.42 seconds but lost one match against H. On excerpts, L saved 12.99 seconds but lost two against E. Neither routed method gained any matches over the corresponding always-JEV method. On this sample, every live route agreed with selecting between that round’s standalone predictions.
* **Account for getting the excerpt.** These runs assume article text is already on hand. If a person must fetch or prepare it, an extra 720 seconds per batch (6.86 seconds per article on average) would use up E’s modeled labor advantage over H. For L against H the allowance is 360 seconds (3.43 per article).

## What a reviewer would have to do

For each method, we selected the eight articles with the smallest gaps between the top two scores. Two spot checks from the upper half of gaps completed the queue. Ranks use only model output and a fixed order for spot checks. The ten stories can differ between methods. A high weight is no guarantee of correctness.

The default scenario allows **15 seconds per inspection, 30 seconds per change and 180 seconds per error still present after review**. A reviewer fixes 80% of mistakes in the queue and spoils 2% of initially correct decisions in it. A missed error’s cost is its expected later work, including the chance nobody ever repairs it. Treat all mistakes equally here. The [cost model](../trials/desk_cost.py) charges inspection, successful and harmful changes, and later repairs once each. Serial time adds machine time with no overlap and assumes a reusable fit.

For example, L put six of 14 errors in the queue. Ten inspections take 150 seconds. Expect 4.8 fixes and 0.08 harmful changes, costing 146.4 seconds. That leaves 14 − 4.8 + 0.08 = 9.28 errors on average, costing 1,670.4 seconds to repair. Total human work is 1,966.8 seconds. The fractional counts represent expectations.

| Human scenario at 3 minutes per later error | H | R | E | L |
| --- | ---: | ---: | ---: | ---: |
| Skip initial review | 48m | 51m | 36m | 42m |
| Review ten, default rates | 38m 47s | 41m 47s | 26m 47s | 32m 47s |
| Fix all queued mistakes, introduce none | 35m 30s | 38m 30s | 23m 30s | 29m 30s |

**What if people sort everything by hand today?** Compare their average time per article, including corrections at the same final quality, to 15.30 seconds for E, 18.73 for L, 22.16 for H or 23.87 for R. For example, a hypothetical 20 seconds per article means 35 minutes of manual work. E would save 8m 13s and L would save 2m 13s. R would add 6m 47s. These thresholds assume nobody waits on inference. The calculator updates them as the rates change.

**When is review itself worthwhile?** All four JEV paths had six mistakes in ten inspections. Default review costs 296.4 seconds and prevents an expected 4.72 later errors. It pays back at 62.8 seconds per later error. At three minutes it saves 9m 13s per batch. At 30 seconds it adds 2m 35s. A real desk may require independent review regardless of time.

**When is routing worthwhile?** The same review workload cancels out in these comparisons. With input held fixed, the router breaks even on serial time at **16.42 seconds per additional miss on titles** and **6.49 seconds with excerpts**. Above those costs, the extra repairs take longer than the machine time saved. If training is charged entirely to this batch, the thresholds fall to 14.54 and 2.50 seconds respectively. If machine work overlaps human work, count only the part that blocks a person.

| Assumed later repair | R vs H, serial time saved | L vs E, serial time saved | L vs H, serial time saved |
| --- | ---: | ---: | ---: |
| 0 s | +16 s | +13 s | +16 s |
| 30 s | −14 s | −47 s | +1m 16s |
| 60 s | −44 s | −1m 47s | +2m 16s |
| 3 min | −2m 44s | −5m 47s | +6m 16s |
| 10 min | −9m 44s | −19m 47s | +20m 16s |

The review ranking matters. Taking the ten closest calls without spot checks would have put eight errors in H and R and seven in E and L. Prioritizing disagreement between the two small classifiers before sorting by gap found only three in H and R and two in E and L. Random selection would average 1.52, 1.62, 1.14 and 1.33 errors in H, R, E and L respectively. These are replays. Spot checks still let a team discover confident mistakes.

## Where the evidence helped and hurt

* **Row 20207.** A headline described a ten-ton ice cube melting in a Seattle park. The excerpt identified a temporary art installation. Both JEV paths switched from technology to entertainment when they saw the excerpt, matching the source.
* **Rows 19832 and 20229.** Two obituaries carried the health tag. Both small classifiers chose entertainment. The title-only weights of 0.665 and 0.315 sent the stories to JEV, which matched both tags. With excerpts the weights rose to 0.730 and 0.742. JJM kept both answers. Their review ranks were 29 and 42. An alert on disagreement between the two classifiers would miss both.
* **Row 19754.** A different obituary accounted for the one loss on titles alone. This time an excerpt brought the small model’s weight down from 0.711 to 0.512, triggering a useful referral. A future study should ask editors how to handle stories that fit several sections and record acceptable alternatives before scoring.

### Does agreement add anything?

After seeing those errors, we tried keeping a local answer only when **both small classifiers agree and both independently reach 0.70**. Otherwise JEV sees the richer input. The [follow-up plan](../trials/gate-protocol.md) fixed a control before we collected [new excerpt predictions](../trials/gate-results.json) on the earlier 240 articles. That control keeps the same number of stories, choosing the highest scores from the richer small model alone.

| Selection | Matches / 105 | JEV calls / 105 | Matches / earlier 240 | JEV calls / 240 |
| --- | ---: | ---: | ---: | ---: |
| JEV on every excerpt input | 93 | 105 | 223 | 240 |
| Excerpt classifier at 0.70 | 91 | 63 | 221 | 142 |
| Both classifiers agree and clear 0.70 | 93 | 82 | 222 | 173 |
| Highest excerpt scores at equal volume | 93 | 82 | 222 | 173 |

The two equal-volume policies exchanged five stories per side on the 105 and fourteen per side on the 240. They produced identical final answers within each sample. Both still lost row 21179, a business disruption caused by ransomware that the archive tagged technology. Agreement showed **no extra gain at equal call count**. The 105 suggested the rule and the earlier 240 already had known title outcomes. These are exploratory replays with no independent confirmation or routing timings. A real two-classifier path would pay for both classifiers.

## Measurement record

The [plan](../trials/desk-protocol.md) and sample were frozen at `a960a5d` before scoring. We used the remaining 105 later title groups from [the same chronological split](WIKINEWS.md#what-the-archive-can-establish), without reusing the first 240 in training, tuning or the primary test. The new set has 35 entertainment, 26 health, 24 technology and 20 business tags. The two fits each used 3,677 of 4,595 earlier group representatives through 2012 with 918 set aside internally. The years 2013 and 2014 form a gap. Test groups start in 2015. Related events can slip through title grouping. Public text may have appeared in model training.

We mapped tags, grouped titles and extracted passages from [MegaRhyme’s English Wikinews archive](https://www.megarhyme.com/blog/wikinews-dataset/), by Wikinews contributors under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). Fourteen initial lines on the new sample named a section. The [extractor](../trials/desk_data.py) skips short headings and rejects suspect fragments. It uses at most 320 characters of prose. Five new articles and 286 earlier records fell back to titles alone. The manifest checks the frozen source, membership and input fingerprints. The models received no tag fields, record dates or reference answers. Natural prose can give strong topic clues. Where an authoritative current tag exists, look it up directly.

| Warm serial seconds | Round 1 | Round 2 | Round 3 | Per-item p95 across runs |
| --- | ---: | ---: | ---: | ---: |
| S | 0.27 | 0.21 | 0.42 | 4 ms |
| H | 40.92 | 20.00 | 28.50 | 468 ms |
| R | 12.07 | 22.76 | 10.08 | 355 ms |
| C | 0.87 | 0.69 | 0.62 | 12 ms |
| E | 61.07 | 17.51 | 25.21 | 680 ms |
| L | 12.22 | 8.67 | 21.01 | 532 ms |

All 18 passes completed on the first attempt. Across 1,890 recorded decisions there were 1,047 JEV inferences. Choices, queue error totals and call counts were stable across three runs. Counts use round one. Paired intervals resample the same 105 groups with replacement 5,000 times using seed 20261220. Sparse changes make these descriptive intervals fragile. Repeated runs add timing observations only.

The [runner](../trials/desk_run.py) rotated method order and used the same story order within each round. The Windows client used Python 3.12.13 and scikit-learn 1.9.1 with BLAS and OpenMP limited to one thread. The designated Mac served pinned AutoTrust JEV via Ollama 0.40.24 on a private network. Serial batches include checks per inference, transport and decision capture. They exclude source preparation, extraction, fitting, warm-up, queue building, output and scoring. Fit took 1.88 seconds on titles and 7.98 with excerpts. The combined warm-up took 9.85 seconds. The client did not cache predictions. Server reuse, network load and contention can vary. H beat R on time in round two. No speed, cost or staffing guarantee follows from the medians.

## Reproduce or vary the assumptions

From the repository root the first two commands use saved evidence only. The third creates new files at unused paths. Open the HTML offline. Choose **Routing with excerpts** for the same-input comparison. The CSV has one row per article, method and round, including the final answer, tag, score gap, call count, review rank and elapsed nanoseconds.

~~~sh
uv run python -m trials.desk_scores
uv run python -m trials.desk_gate
uv run python -m trials.desk_scores --calculator desk.html --csv decisions.csv
~~~

For a fresh run use [the pinned archive](https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip) as `wikinews.zip`. Set `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `OMP_NUM_THREADS` to 1. The first two commands check the input and replay fingerprints offline. The command with `--ollama` sends public titles and excerpts to a designated [AutoTrust server](AUTOTRUST.md). Use a new destination for each attempt. To repeat the exploratory collection, use `trials.desk_gate` with the same three flags and a separate filename.

~~~sh
uv run python -m trials.desk_data wikinews.zip
uv run python -m trials.desk_gate --archive wikinews.zip
uv run --extra text python -m trials.desk_run --archive wikinews.zip --ollama http://127.0.0.1:11434 --out repeat.json
uv run python -m trials.desk_scores repeat.json
~~~

### Optional blind timing exercise

~~~sh
uv run python -m trials.desk_review make --archive wikinews.zip --out runs/desk-review.html
uv run python -m trials.desk_review read runs/observations.json
~~~

Open the local HTML, choose a section or defer, and save the response download as `runs/observations.json` before using the second command. Keep the exercise and downloads out of the site and Git. The timer starts on request, pauses on tab switches and records interruptions. A second pass measures changes to a person’s earlier choices. It cannot tell us how often someone would catch a model error or how long a later repair takes. No participant results are included. The [next study](ROADMAP.md#next-experiment) needs independent judgments and actual repair times.
