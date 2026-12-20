# Does routing save work after review? · December 20, 2026

Freeze this before scoring. Use all 105 later English Wikinews title groups left over from the [previous split](wiki-protocol.md). The prior 240 never enter fit, tuning or this test. We know the tag mix and examined extract quality before scoring. No predictions have been collected on the 105. One miss is 0.95 percentage points. The full remainder supports an exploratory screen for large effects. It cannot establish equivalence or general productivity.

## Change what the model knows

A headline can hide the subject of the story. Instead of changing the cutoff, give both stages the first usable passage from the same source. The question, section descriptions, pinned model and strict 0.70 cutoff stay fixed. The [manifest](desk-manifest.json) binds the source archive, earlier pool, prior sample, row IDs, dates, tags, title hashes and excerpt hashes. Stop before fitting if they change. A known authoritative tag would make the task a lookup. Hide it from every method.

The source is [MegaRhyme’s English Wikinews dataset](https://www.megarhyme.com/blog/wikinews-dataset/), by Wikinews contributors under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). Reuse the frozen archive and earlier 4,595 group representatives from the title experiment. Filtering and mapping are unchanged. Labels come from community tags, not independent fact checks. Word overlap groups may miss related reports.

**Prevent answer leakage.** A raw prefix can give away the answer. Fourteen of the 105 first lines name a target section. The [extractor](desk_data.py) uses only article text, decodes entities twice and takes the first line of at least 60 characters and ten words. Skip using the excerpt if that line looks like markup, a glued heading, a link or a credit. Limit it to 320 characters at a word boundary. Five test records and 286 training records fall back to just the title. Keep these rows. Never send categories, links to the article, model answers or metadata as inputs. Verify final decisions against the separately frozen reference. Article prose can still strongly signal its topic. Restrict deployment to sources where the additional text is available and authorized.

## Timed alternatives

| Input | Small only | JEV through JJM on all | Live JJM route |
| --- | --- | --- | --- |
| Title | S | H | R |
| Title plus available excerpt | C | E | L |

Use matched JJM envelopes and per-call model checks throughout. Fit separate CPU profiles on the corresponding inputs with unchanged TF-IDF settings and internal holdout. No search. Choose the question and model digest from the prior experiment. Use the designated private Ollama endpoint. Warm each path once with an earlier record. Run SHRCEL, LERCHS and RLSHEC in that order. Hash order varies by round and stays the same within it. Stop on any failure, hold, late result, changing server version, other loaded model or incomplete decision. Preserve failed passes and report restarts. Do not substitute timing from a different method.

Measure each whole serial loop including inference, checks, transport and row capture. Exclude archive preparation, extraction, fitting, warm-up, building the review queue, file output and evaluation against tags. Show fit separately. One BLAS and OpenMP thread, no client prediction cache. The server stays warm and resource contention can vary. Measure completion time by the difference of batch medians. Use pass one for paired accuracy and review counts. Show variation in all three. No pooling of repeated answers.

## Review policy and labor scenarios

The primary contrast is **L versus H**, with R versus H isolating today's headline routing and L versus R isolating the change in evidence. E tests whether reading more helps JEV alone. Count fixes, regressions and mistakes left outside review. Treat every tag miss equally. Report a paired 95% descriptive interval for the difference in label matches by resampling the 105 groups with replacement 5,000 times, seed 20261220. A candidate warrants further testing if it needs less expected human time at the default rates, is faster including machine time and adds no more than two errors before review. This is a pilot rule, not authorization to use it on live work.

Inspect **ten items** per method. Rank by smallest final top-two weight gap, ties by ascending source row. Slots five and ten are spot checks from the upper half of gaps (largest 52), ordered by the SHA-256 fingerprint of the JSON pair ["spot", row ID]. Skip duplicates. Continue in this pattern for other budgets until exhausted, filling from the ordinary ranking. Never use reference labels to select a queue. Also report pure gap ranking, random expected coverage and a secondary replay ranking disagreements between title-only and richer small classifiers first and then gap. That extra classifier has a cost. No speed claim for replay.

No human timings are available. **All human costs are scenarios.** Start with 15 seconds per inspection, a successful correction on 80% of queued errors, a 2% risk of changing a correct answer to a mistake, 30 seconds per change in either direction, and 180 seconds for each remaining error including newly introduced errors. Expected active work is inspection + changes + downstream repair. Serial completion adds the median timed batch. A reused classifier incurs no further fit. Show the effect of paying the full fit separately. Compare zero review and error-free review, vary downstream cost from zero to ten minutes, and solve the break-even time. No staff time, cost, release safety or rate of true corrections is measured by a label match. Keep later human observations separate.

Preserve the paired decision evidence without article text, offline audit, assumptions and failure cases. Avoid optimizing on these same records after the fact.
