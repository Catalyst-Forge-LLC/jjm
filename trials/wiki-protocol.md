# Wikinews transfer test · December 20, 2026

Does the [earlier news result](../docs/NEWS.md) carry over when both paths give the larger model the same input? Freeze this protocol, [manifest](wiki-manifest.json), [selector](wiki_data.py) and [runner](wiki_timing.py) before scoring. Preserve the UCI experiment separately.

## Decision

The primary comparison is the live 0.70 route R against direct JEV on the same rendered title H. Report first-round change in correct labels per 100 and relative difference in median whole-batch time over three rounds. For this exploratory screening decision, continue investigating this cutoff only if median R is faster and the lower end of the paired 95% bootstrap interval for R minus H is above −5 percentage points. A five-point loss would mean twelve additional misses per 240. It is a research limit, not a team's authorization to release errors. Count every mismatch equally. No human review or real queue is assumed.

Use 240 titles to match the prior experiment's scale and call budget. One change is 0.42 points. At worst a single proportion has roughly ±6.3 points of sampling uncertainty under independent sampling. Small differences and section results can remain inconclusive. Do not add cases or change cutoffs to resolve an inconvenient result.

## Source and evidence boundary

Use [MegaRhyme's English Wikinews snapshot](https://www.megarhyme.com/blog/wikinews-dataset/) from Wikimedia dumps, by Wikinews contributors, [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). Download [the archive](https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip). Use only the JSON member named in the selector. Changes consist of filtering, grouping, mapping tags and deriving hashes and decisions. Keep all article text out of Git. Article categories are community tags, with no independent verification of each label.

* Check the complete archive digest, then number the 21,403 entries from one in file order. Keep exactly one target tag from economy and business, science and technology, culture and entertainment, health. Map to the original business, technology, entertainment, health options respectively. Ignore non-target tags. Exclude missing dates and empty titles. Keep the first normalized title in file order after case folding and replacing non-word runs with a space.
* Group related titles using connected components of the word overlap rule in the selector. Require at least two shared distinct words and Jaccard similarity ≥0.5, or three shared words within 21 days, after the frozen exclusions. Keep only groups wholly before 2013 for training or wholly from 2015 onward for testing. Leave the two-year buffer unused. Within each group take the most recent date, breaking ties by lowest source row. This proxy can miss paraphrases and merge unrelated reports. Articles lack authoritative incident or revision IDs. The original UCI study covered 2014.
* Fit on the earlier 4,595 representatives with JJM's usual internal holdout. No tuning. Select the first 240 of 345 later representatives in SHA-256 order of the selector's JSON sample key. No balancing. The [manifest](wiki-manifest.json) records IDs, dates, reference labels and title hashes separately from the model output. Rebuild it before inference. Fail closed on any mismatch, including missing or superseded input. Dates are day-resolution archive metadata. This is an as-of-snapshot check, with no claim that the archive reflects current events.
* Only titles are model inputs. Do not use article bodies, dates, categories, explanatory text, record IDs or one model's answers as evidence for another. A lookup of a known tag is authoritative. This task assumes that tag is hidden. No model verdict can approve a missing record.

## Comparisons and timing

Reuse the original question, answer descriptions, fitted TF-IDF profile and pinned AutoTrust JEV. Check its digest before each inference, including direct controls. Use an explicitly designated private Ollama server, keep other models off it, check server version and availability around each pass and use one BLAS/OpenMP thread. Stop on any unavailable, rejected, held, invalid or late result. Retain partial evidence separately and disclose any restart. Never omit a slow record or overwrite a run.

| Code | Path |
| --- | --- |
| S | JJM small classifier alone |
| H | Direct JEV, identical rendered title and transport to JJM |
| R | Production route, small model first and JEV only on a passing top weight strictly below 0.70 |
| D | Direct JEV, raw title |
| J | JJM with JEV on every row |

Warm each path using one earlier title. Run SHRD, HRSJ, RSH sequentially on the same machine pair. Permute by round using the selector's fixed hash order, shared across paths in each round. D and J are single-pass controls. Time full warm serial loops including checks, network, decisions and row capture with a monotonic clock. Exclude setup, warm-up, between-pass probes, file output and analysis. Record training and warm-up separately. No application result cache. The server may cache prompts. Record all batch times, individual latencies and nearest-rank p95. Do not extrapolate to colocated, concurrent, energy or human costs.

## Analysis fixed before scoring

* Report every round, changes between repeats, fixes and regressions, errors, calls and coverage. Count stories once for the primary analysis. Check the 58 science and technology stories versus the other 182, each individual section, and the kept and referred subsets. The hypothesis is a larger advantage in technology than elsewhere. These subgroup comparisons are descriptive.
* Include the training majority and direct raw and rendered JEV outputs with the same referral rule in replay. Contrast actual referrals with 5,000 random subsets of equal size using S and H. No simulated time estimates. Resample paired per-story differences with replacement 5,000 times for the central 95% interval. Use separate Python random generators seeded 20261220. Report actual R independently even when replay disagrees.
* Treat lost matches as consequential in the account of results. Explain at least one regression if observed. Do not infer permission, freshness, factual truth, financial savings or reviewer productivity from a classification match.
