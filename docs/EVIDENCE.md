# Can JJM decide when to read more?

[Change the time assumptions](../site/static/evidence-costs.html) · [Inspect the paired decisions](../site/static/benchmarks/evidence-decisions.csv) · [Frozen plan](../trials/evidence-protocol.md) · [Manifest](../trials/evidence-manifest.json) · [Recorded passes](../trials/evidence-results.json)

**On 163 fresh stories, JJM could skip 49 article bodies without changing a single answer.** The passage it chose mattered more than the number of articles it opened. Giving the larger model the opening paragraph every time matched 142 tags. Letting JJM select a passage on 114 stories matched 147. Titles alone matched 145.

With three minutes to repair a missed mistake, the selective approach saved **11m 3s per batch** against always sending the lead and **4m 8s** against titles alone. These totals combine measured machine time and **estimated human work** with no overlap. All human costs are scenarios. The gain over titles is only two stories. I would test selective passages against titles alone on a new desk before changing the default.

## How the selector works

1. **Start with the headline.** A small classifier fitted on earlier titles scores four possible sections. If its highest weight is at least 0.70, leave the article closed. Otherwise look for evidence in that story. The experiment assumes the caller already has permission to use the text.
2. **Look for a distinction.** Keep the two highest-scoring sections. A second small classifier, fitted on earlier opening passages, scores up to five eligible passages. Take the one whose weights for those two sections differ the most, whichever section it favors. Break ties by source order. The score measures separation. It cannot establish truth or relevance.
3. **Ask JEV.** In the main selective path, AutoTrust JEV receives the title and zero or one passage. It can pick any of the four sections. A separate routed path accepts the small model’s answer when the article stays closed. This lets us measure the effect of skipping a model call separately from skipping a body read.

This is a trial built on JJM’s existing evaluation contract. The [implementation](../trials/evidence_run.py) takes its evidence from one pinned archive. It does not search the web, retrieve unrelated articles, update a journal or change JJM's default routing.

## Results for the same 163 articles

| What JJM sent | Bodies opened | JEV calls | Matches | Errors inside / outside 16 reviews | Machine | Estimated labor | Serial total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T · Titles only | 0 | 163 | 145 | 7 / 11 | 57.30 s | 44m 38s | 45m 35s |
| L · Always send the lead | 163 | 163 | 142 | 8 / 13 | 56.54 s | 51m 34s | 52m 30s |
| P · Always rank passages | 163 | 163 | 147 | 5 / 11 | 70.11 s | 42m 46s | 43m 56s |
| F · Selectively send the lead | 114 | 163 | 142 | 8 / 13 | 63.49 s | 51m 34s | 52m 37s |
| A · Selectively rank passages | 114 | 163 | 147 | 6 / 10 | 45.12 s | 40m 42s | 41m 27s |
| R · Rank passages and route | 114 | 114 | 146 | 6 / 11 | 26.78 s | 43m 42s | 44m 9s |

The main comparison **A vs L** passed the planned screen. A opened 30% fewer bodies, finished sooner under the default scenario and gained six matches while losing one. The change was +3.07 percentage points, with a descriptive paired 95% interval from 0.00 to +6.13 points. Against titles alone it gained six and lost four, +1.23 points with an interval from −2.45 to +4.91. These are section matches to community tags. A label disagreement may warrant no correction at all.

### Did the right articles get opened?

Of the 18 title-only errors, 16 occurred among the 114 opened articles (14.0% error rate) and two among the 49 left closed (4.1%). The selector opened all six cases where a ranked passage fixed the title answer and all four where it spoiled one. On the other 49, even reading the ranked passage would have fixed neither miss. The opening rule found opportunities but could not distinguish helpful context from harmful context.

In 5,000 simulated sets of 114 random openings, with the same ranked passage available, JEV averaged **146.40** matches. The middle 95% ranged from 144 to 149. Our 147 sits inside that range. There is little evidence for a repeatable accuracy edge over random openings at equal volume. With hindsight, opening only where the selected passage helped would have produced 151 matches. No evaluated method had that information in advance.

### Did it pick the right passage?

A scored 509 candidate passages and selected a later line on 71 of its 114 reads. Asking for the lead on those same stories (F) matched 142 tags. Ranking passages (A) matched 147. Opening every story (P) changed the chosen line on 97 of 163 compared with the lead and also matched 147. The one-pass random-passage control X opened every story and matched 143 tags in 72.97 seconds. P gained six matches and lost two against X. The paired interval of −0.61 to +5.52 points makes the size of that advantage uncertain.

* **When a later paragraph helped.** On row 19328 the title suggested business or technology to the small model. The lead described a meeting in Geneva. Line 7 described relief from trade restrictions. The passage score gap was 0.911. JEV moved from technology to the archive’s business section.
* **When it hurt.** On row 19094, an obituary, the lead identified a stroke. The selected passage was a tribute. JEV changed from health to business, missing the archive tag. That mistake ranked fourth for review in A and eighth in P.
* **When confidence changed the work.** On row 19436, another obituary, JEV chose health in both A and P while the archive used entertainment. Adding a passage widened JEV’s top-two gap from 0.096 to 0.506. The mistake fell from 11th in the selective queue to 28th when every story was opened. With 16 slots, only A put it in front of the reviewer.

This helps explain why two methods with identical first-round answers had different modeled labor. A exposed one extra error in its 16 reviews compared with P. At these rates that one change is worth 124.2 seconds. The advantage depends on the queue and review budget. The archive also tags different obituaries differently. An editor’s acceptable alternatives matter.

### Should JJM skip JEV on confident titles?

R saved 49 JEV calls against A. Accepting the small model’s judgments corrected two of JEV’s mistakes and introduced three. Each path exposed six errors in review, so the additional miss costs the full three minutes in this scenario. With the same evidence, the serial break-even cost is 18.34 seconds per later error. Only R reduces JEV calls among these six approaches.

## How we counted time

Each method supplies the 13 narrowest final score gaps plus three deterministic spot checks from the wider half of gaps. The [review ordering](../trials/desk_scores.py) uses no answers from the archive. The 16 slots cover roughly the same proportion as the [earlier ten of 105 study](DESK.md).

* **Review.** Assume 15 seconds per inspection and 30 seconds per change. A reviewer fixes 80% of queued errors and turns 2% of correct reviews into mistakes.
* **Repair.** Each error left after review, including newly introduced errors, takes 180 seconds of expected later work. This is the cost averaged across all misses, including any that never get repaired.
* **Serial completion.** Add measured warm batch time to estimated labor. No overlap, extra retrieval delay or repeated training expense in the default scenario. Network time to the model is included. The article archive was already in memory.

For A the queue contained six errors and ten correct decisions. Expect 4.8 fixes and 0.2 harmful changes. That leaves 11.4 errors before later repairs. Inspections take 4 minutes, changes take 2m 30s and later repairs take 34m 12s, totaling **40m 42s**. The same policy without initial review would cost 48 minutes of labor. Perfect review of those 16 would cost 37 minutes. The default review breaks even at about 85 seconds per later mistake.

| Extra cost or assumption | A vs L, serial time saved | A vs T, serial time saved |
| --- | ---: | ---: |
| 30 s per later repair | +2m 39s | +1m 11s |
| 3 min per later repair | +11m 3s | +4m 8s |
| 10 min per later repair | +34m 34s | +12m 24s |
| 3 min repairs plus 2 s per fetch | +12m 41s | +20s |
| 3 min repairs and both fits charged once | +10m 55s | +4m 0s |
| Skip review, 3 min repairs | +15m 11s | +6m 12s |
| Perfect review of 16, 3 min repairs | +10m 11s | +3m 42s |

For A to beat title-only JEV, each extra body fetch must add less than 2.18 seconds on average, using the default repair assumptions. A person manually finding 114 excerpts could easily consume that allowance. At the same final quality, compare A's 14.98 seconds of estimated labor per article with a desk’s own manual time. No actual manual baseline is available here.

## A second look at uncertain titles

The [secondary replay](../trials/evidence-reread-protocol.md) asks how results change if JEV requests more context after scoring a title. We specified this comparison while the run was underway, before looking at outcomes. Take the tightest JEV score gaps or the lowest small-model weights. Compare both at the same opening budgets. The main path spends one JEV call per article. Asking JEV to read again costs another call for each article reopened.

| Bodies opened | Input on reread | JEV-first matches | Small-model trigger matches | Random mean matches | Estimated JEV-first serial total |
| ---: | --- | ---: | ---: | ---: | ---: |
| 16 | Lead | 143 | 144 | 144.71 | 51m 39s |
| 16 | Ranked | 147 | 144 | 145.21 | 45m 53s |
| 114 | Lead | 142 | 142 | 142.87 | 53m 02s |
| 114 | Ranked | 147 | 147 | 146.40 | 44m 26s |

**Reading only 16 stories twice** with ranked passages also matched 147 tags. It used 179 JEV calls and left only four mistakes in the review queue, so more mistakes needed expensive later repair. At 45m 53s it lost to A under the default assumptions. With 98 fewer reads it would become faster than A if each extra read cost more than about 2.71 seconds. At that point titles alone would already be faster than either. This is worth retesting if reading the article itself is expensive and quality takes priority over speed.

These are simulated decisions using saved T, L and P responses. The serial estimate for JEV-first uses the median of three paired sums, each a title pass plus the additional row times from its round. T’s queue cost stands in for the rebuilt queue. Sorting, warm state and changed call order could affect a live run. Random controls estimate accuracy only. No main-study results were tuned using these replays.

## What repeated and what changed

All six methods repeated every final choice across all three rounds. No answer changed on the 423 inputs that went to JEV more than once with identical title and passage. The order for review did change. For A, six, six and seven mistakes appeared in the first 16 slots. The corresponding labor estimates were 40m 42s, 40m 42s and 38m 38s. P exposed five, six and six. The two-minute labor difference between A and P disappeared in the second round. For T the estimates varied from 44m 38s to 46m 42s. The machine times also fluctuated. Small timing gaps alone are weak grounds for choosing a policy.

| Serial seconds | Round 1 | Round 2 | Round 3 | Matches in each round | Errors in review | p95 time per item |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| T | 61.92 | 57.30 | 51.45 | 145 / 145 / 145 | 7 / 6 / 6 | 474 ms |
| L | 90.17 | 44.58 | 56.54 | 142 / 142 / 142 | 8 / 8 / 8 | 631 ms |
| P | 90.69 | 60.56 | 70.11 | 147 / 147 / 147 | 5 / 6 / 6 | 698 ms |
| F | 67.90 | 55.41 | 63.49 | 142 / 142 / 142 | 8 / 8 / 8 | 635 ms |
| A | 65.86 | 31.21 | 45.12 | 147 / 147 / 147 | 6 / 6 / 7 | 603 ms |
| R | 26.78 | 19.62 | 41.86 | 146 / 146 / 146 | 6 / 6 / 6 | 566 ms |

The [runner](../trials/evidence_run.py) rotated the six methods and varied article order across rounds. Within a round each method saw the same article order. All 19 passes completed on the first attempt. Together they produced 3,097 decisions and 2,950 measured JEV calls, including X. The controls used the same pinned AutoTrust model, render format, JJM checks and private network. The client ran Windows, Python 3.12.13 and scikit-learn 1.9.1 with single-thread BLAS and OpenMP limits. Ollama 0.40.24 ran on the designated private Mac. The client did not cache predictions. Network load, other machine activity and server reuse were uncontrolled.

The clock covers lookup, extraction, passage scoring, request construction, model validation, inference, transport, recording in memory and ranking for review. Median time spent on title checks and passage selection in A was 3.40 seconds. Fit took 1.81 seconds for the small title classifier and 6.02 seconds for the passage classifier. A, P and R use both fits, F only the first. Warming the paths together took 66.66 seconds with the server initially unloaded. Initial verification, archive loading, fit, warm-up, between-pass server checks, file output and scoring against archive tags are separate from the warm timings. A one-off cold batch can take substantially longer.

## Source and limits

The [protocol and manifest](../trials/evidence-protocol.md) were committed at `683ab54`, before scoring. We used English Wikinews articles by Wikinews contributors via [MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/), [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). We mapped tags, grouped titles, extracted short passages and derived scores and hashes. A matching tag is evidence of agreement with an archived editorial choice. It is a weak measure of whether a reader would consider the choice correct.

* **Split.** Each small model trained on 3,677 of 4,595 earlier representatives through 2012. The internal holdout was 918. The passage fit used the title when no usable lead existed. All 163 test groups lie wholly within 2013–14, the gap excluded from both earlier studies. This leaves only four days between the last training and first test records. The 345 representatives from 2015 onward stayed out of fitting and scoring. The earlier research on later groups informed this retrospective experiment. Future generalization is uncertain.
* **Inputs.** The sample contains 52 entertainment, 48 technology, 40 business and 23 health articles. Twenty initial lines were section headings. The [extractor](../trials/evidence_data.py) skips headings and suspicious markup, keeps distinct usable prose lines and limits each to 320 characters. It recovered the same first eligible passage as the earlier desk extractor on every story. There were 720 candidates. Three articles had only one. The archive, article identities, dates, tags and ordered passage hashes were checked separately. Labels and dates stayed outside the model text. The local archive is historical. The trial cannot establish what evidence was current on the publication date.
* **Overlap.** The [wording check](../trials/evidence_overlap.py) found no normalized exact duplicates between test and training or distinct test stories. Three pairs shared at least 30% of their combined distinct five-word sequences. Removing the five affected test rows left 142 matches for A, 137 for L and 140 for T out of 158. The primary comparison retains all 163. Related reports can escape the checks. The larger model may have seen public stories in training.
* **Uncertainty.** Use first-round choices and review rankings, medians of three warm passes for machine time, and paired percentile intervals using 5,000 resamples of the 163 groups. The small number of changes limits precision. Repeated passes are repeated observations of the same articles. X is a separate one-pass check. Report simulated comparisons separately.

## Reproduce

These commands use the saved decisions only. The second command writes new files to unused paths.

~~~sh
uv run python -m trials.evidence_scores
uv run python -m trials.evidence_scores --csv comparisons.csv --calculator costs.html
~~~

The CSV maps each source row to its method, round, tag, prediction, top-two title hypotheses where used, passage line and fingerprint when opened, review rank and elapsed time. The JSON log also preserves the per-passage differences. Authoritative line numbers refer to one-based lines of the archived article body.

Use [the pinned archive](https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip) as `wikinews.zip` for the following offline checks. The third command creates a local HTML file with the headlines and shortened passages. Open it to compare the chosen evidence and the missed opportunities. Keep it under the ignored `runs/` directory and out of the public site.

~~~sh
uv run python -m trials.evidence_data wikinews.zip
uv run python -m trials.evidence_overlap wikinews.zip
uv run python -m trials.evidence_viewer --archive wikinews.zip --out runs/evidence-cases.html
~~~

For fresh measurements, set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to 1. Select an authorized [private server](AUTOTRUST.md). The live command transmits public titles and passages to that server. Choose a new output path and retain the original records.

~~~sh
uv run --extra text python -m trials.evidence_run --archive wikinews.zip --ollama http://127.0.0.1:11434 --out repeat.json
uv run python -m trials.evidence_scores repeat.json
~~~
