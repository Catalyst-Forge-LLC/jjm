# When should JJM open the story, and which passage should it show?

Frozen before prediction on December 20, 2026. Use [the existing source and group rules](wiki-protocol.md) and the [new manifest](evidence-manifest.json). The earlier 4,595 group representatives through 2012 form the only training pool. Keep every group wholly in 2013–14, one latest representative per group. All 163 were excluded from training and both earlier test sets. Exclude groups crossing periods. The four-day minimum interval is shorter than the earlier two-year buffer. The later experiments informed the hypothesis, so this is a retrospective test on unused records. We inspected source quality, dates, group counts and tag mix before scoring.

## Frozen policy

Keep the same four sections, model pin, question, 0.70 boundary, JJM checks and earlier training settings. Fit one small TF-IDF model on earlier titles and a second on each earlier lead alone (title fallback if missing). The first two ranked title classes define competing hypotheses. For each story consider the first five distinct eligible lines from **that story only** in source order. Use the [previous prose filter](desk_data.py) per original line, including its heading and markup checks and 320-character maximum. Stop if the first candidate differs from the desk lead or the source, text, order, manifest or policy changes. Ignore answer fields, links as retrieval targets and all other stories. Store only source row, line identity, scores, decisions and checksums. Earlier and later articles can share wording. As a sensitivity check exclude test stories with a passage sharing at least 0.30 Jaccard similarity on five-word shingles with training or another test story. Never drop them from primary results.

For each candidate compute the **absolute difference** between the passage classifier's weights on the title’s two leading sections. Choose the largest difference, ties to the earliest source line. The passage can support either section. It cannot directly assign the final label. JEV always sees the title and at most one passage. The weights are uncalibrated.

| Code | Open body | Passage | Final answer |
| --- | --- | --- | --- |
| T | Never | None | JEV |
| L | Always | First | JEV |
| P | Always | Highest difference | JEV |
| F | Only if small title weight < 0.70 | First | JEV |
| A | Only if small title weight < 0.70 | Highest difference | JEV |
| R | Same as A | Same as A | JEV for open stories, small title answer otherwise |

**Primary comparison A against L.** Does selection save body reads and reduce modeled serial time without reducing matches? Secondary contrasts A vs T for overall benefit, P vs L and A vs F for passage choice, A vs P and F vs L for opening decisions, R vs A for avoiding JEV, and R vs L for the full tradeoff. Measure label matches, changes both ways, calls, source reads, chosen lines, queue coverage and time. Compare selective opening to 5,000 equally sized random opening sets using matched T and P (also T and L) decisions. Show gains foregone on skipped items and a hindsight ceiling. One extra control X after the six-method study chooses a candidate by minimum fingerprint of ["random-passage", source row, line] for every item and asks JEV. Use it to check if the ranker adds value beyond an arbitrary passage. No threshold tuning.

## Boundaries

Rotate passes TLPFAR, RAFPLT, PFTRLA, then X. Vary order by round with matched order within round, X uses first order. One BLAS/OpenMP thread. Warm the paths before timing on an earlier story. Hold a pinned private JEV server with no other model loaded. Stop on a failure, partial answer, non-pass, bad pin, version change or timeout. Record failed attempts separately. The serial clock covers in-memory lookup, candidate extraction, ranking, request preparation, checks, model transport, decision logging in memory and building the review queue. Verify the archive and manifest before any inference. Exclude file I/O for loading or saving results, initial verification, fitting, warm-up, evaluation against tags and between-pass server guards. A logical read is permission to access one body already in memory. No remote article fetch occurs. Include a sensitivity to extra fetch time. Keep human and machine savings separate.

Use first-round decisions for primary scores and three warm batch medians for machine time. Report per-pass variation, identical-input flips and paired 95% descriptive percentiles by resampling 163 groups with replacement 5,000 times. Seed all simulations at 20261220. Repeated runs are not new samples. The primary screen is exploratory, with one mismatch worth 0.61 percentage points.

Use [the previous review ordering and assumptions](desk-protocol.md) scaled to 16 reviews of 163, including three spot checks. Assume 15 seconds per inspection, 80% of queued misses fixed, 2% of correct reviews spoiled, 30 seconds per change, 180 seconds per remaining error. Estimate active labor and serial time assuming no overlap. Vary later repair cost, show zero and perfect review, fit and break-even sensitivity. Assume no additional manual effort to source text. No reviewer measurements or publication actions.

Source by Wikinews contributors via [MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/), [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). We grouped stories, mapped tags, extracted and hashed passages. Inputs can be related and historical text may have changed since the publication date.
