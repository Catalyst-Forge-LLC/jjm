# Can the same cutoff work on a second news source?

[Protocol](../trials/wiki-protocol.md) · [Frozen sample](../trials/wiki-manifest.json) · [All decisions](../site/static/benchmarks/wikinews-decisions.csv) · [Timings and responses](../trials/wiki-results.json)

**The ten extra matches on [UCI](NEWS.md) did not repeat.** On 240 English Wikinews headlines, JJM matched 216 community labels. Asking AutoTrust JEV about every headline with the same input matched 217 in the first round. Routing used 163 JEV calls and kept 77 headlines with the small classifier. Median warm time fell from **77.6 to 27.4 seconds**, but the advantage ranged from 5.1 to 55.4 seconds across paired rounds. The two later rounds tied on label matches.

## What the extra call bought

The larger model helped most on the 163 titles selected for referral. It matched 145 labels there, while the small model matched 89. The classifier kept six errors among its 77 decisions. A person seeing only referrals would have missed all six.

| First round | Titles | Small model | Direct JEV, same input | Routed |
| --- | ---: | ---: | ---: | ---: |
| Kept by classifier | 77 | 71 | 72 | 71 |
| Sent to JEV | 163 | 89 | 145 | 145 |
| All | 240 | 160 | 217 | 216 |

In the first round, routing changed eight answers relative to direct JEV. **Three mistakes were fixed and four were introduced.** On the eighth, both answers missed the tag. Compared with the small model, routing corrected 61 and introduced five. The earlier pool's most common label, business, would match 49.

* **A reason to keep the small model.** Archive row 20294 concerned the purchase of an art collection. JEV selected business. The small model kept entertainment at 0.704, matching the source.
* **A reason to reconsider routing.** The small model kept row 20298, an obituary of a confectionery inventor, under entertainment at 0.921. JEV selected the archive’s business tag. A desk that must send these stories to its business editor would need a fallback even for high weights.
* **One headline gave different answers.** For row 21302, about research on Ebola antibodies, the classifier kept technology at 0.884. The source tagged it health. Direct JEV matched health in the first rendered pass but chose technology on raw input and again on the second rendered pass. A single clean comparison could make that look like a formatting effect. Repetition shows that formatting alone cannot explain all the variation.

### Did technology carry the gain again?

| Source tag | Titles | Referred | Small | Direct JEV | Routed | Change vs direct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Science and technology | 58 | 32 | 40 | 56 | 55 | −1 |
| Culture and entertainment | 76 | 45 | 58 | 61 | 64 | +3 |
| Economy and business | 49 | 35 | 41 | 49 | 48 | −1 |
| Health | 57 | 51 | 21 | 51 | 49 | −2 |
| All except science and technology | 182 | 131 | 120 | 161 | 161 | 0 |

Science and technology accounted for all ten net gains in the earlier experiment. Here the route lost one in that section and broke even across the rest. All three new gains came from culture and entertainment. These are small subgroups. Different source tags, eras, fitted classifiers and direct inputs prevent attributing the change to the source alone.

## The decision we set in advance

We [froze the comparison](../trials/wiki-protocol.md) at `ea76318`. The primary result is first-round routed agreement minus direct agreement on identically rendered inputs. The difference was **−0.42 percentage points**, with a central 95% paired bootstrap interval of **−2.50 to +1.67 points** over 5,000 resamples. That range includes gains and losses. It assumes independent groups and does not capture changing workloads or disputed labels.

The exploratory rule required a faster median warm batch and a lower interval endpoint above −5 points. The run cleared both conditions. The median difference was 50.237 seconds (64.7% of direct time), even though the route eliminated only 32.1% of calls. That disparity and the shrinking direct times make the percentage a poor forecast for another setup. The result justifies testing the rule further, with no evidence here that it improves accuracy. The five-point limit was a research choice. A real queue needs an explicit error budget and costs by error type.

## Timings

| Path | Run 1 (s) | Run 2 (s) | Run 3 (s) | Median (s) | p95 (ms) | Correct per run | JEV calls per run |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| H · Direct, matched | 95.942 | 77.617 | 32.466 | 77.617 | 462.1 | 217, 216, 216 | 240 |
| R · JJM chooses | 51.976 | 22.263 | 27.380 | 27.380 | 372.2 | 216, 216, 216 | 163 |
| S · Small only | 0.973 | 0.488 | 0.825 | 0.825 | 4.7 | 160, 160, 160 | 0 |
| D · Direct, raw | 93.254 | — | — | — | 480.0 | 216 | 240 |
| J · JJM with JEV on all | — | 37.621 | — | — | 296.7 | 216 | 240 |

Values in the run columns are seconds per 240-item serial batch. Per-title p95 pools the timed records for each method and uses the nearest rank. All 2,640 decisions completed across 11 passes, with no holds, rejections or restarts. These are still just 240 test titles. S and R repeated all choices and weights. H changed one choice, row 21302. Rounds two and three each had three fixes and three regressions against H. Training took **3.303 seconds** once, including rendering and saving the classifier. Warming all five paths with one earlier title took 62.683 seconds in total. Neither time is included in the table.

The Windows client used Python 3.12.13 and scikit-learn 1.9.1, with BLAS and OpenMP thread limits set to one. JEV ran through Ollama 0.40.24 on the designated MacBook over a private network. The [runner](../trials/wiki_timing.py) used a clean export of `ea76318`, the same pinned model, transport and per-inference version check on each JEV path. Labels, article text beyond the title and dates stayed out of model inputs. Inference counts exclude tag checks, which are included in the clock.

We changed title order each round, kept it identical across methods within a round and rotated the three main paths. H immediately preceded R in the first two rounds. R ran first in the third. JJM did not cache answers. The server stayed warm and could reuse work. Network and machine load were uncontrolled. These measurements cannot establish staff time saved, energy use or performance under concurrency.

## Controls

* **Rendering.** The raw direct control D matched 216 labels. Five choices differed from H in the first round. On the second round, asking JEV through JJM on every row (J) reproduced every H choice. Both returned 216 matches. Single passes do not establish the time cost of the wrapper.
* **Routing.** On the 163 referrals, R agreed with the corresponding H result in each round. Applying the same selection mask to saved S and H predictions reproduced every live R answer. Substituting D in round one also gave 216 matches, with different individual answers. A team can implement the same rule independently.

* In a replay with 5,000 random sets of 163 referrals, the small classifier plus rendered JEV averaged **198.63** matches. The middle 95% ranged from **192 to 205**. The actual routing policy selected more useful cases on this sample. These are simulated counts with no timings.
* If the label is available and authoritative, read it directly. This experiment hid the label and measured agreement with it. An unexpected tag can reflect editorial judgment or missing context.

## What the archive can establish

We used [MegaRhyme’s snapshot of English Wikinews](https://www.megarhyme.com/blog/wikinews-dataset/), by Wikinews contributors, [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). We mapped tags, filtered records, grouped titles and derived identifiers, hashes and model decisions. Of 21,403 records, 14,977 had no target tag, 829 had multiple target tags and two eligible entries lacked a usable title or date. We excluded 188 titles in groups crossing periods or using the buffer and 467 additional group members.

We selected 4,595 titles from groups dated through 2012. JJM trained the classifier on 3,677 and held out 918. The two-year gap kept 2013 and 2014 out. We took 240 of 345 later representatives from 2015 onward by fixed hash order, without balancing categories. We reused the routing policy and trained a new small model on this archive alone. Word overlap can merge different events or miss paraphrases. Public titles could have appeared in JEV's training.

A check after scoring found that health grew from 661 of 4,595 earlier titles (14.4%) to 57 of 240 (23.8%). Of those 57, 38 dated from 2020–22. The small model matched 11 of those 38 versus 35 for direct JEV in round one. Time, subjects and editorial conventions can all change together.

**Source checks precede judgment.** The application used an independently saved manifest to check archive version, sample membership, title hashes, dates, labels and order before inference. This verifies the historical snapshot. It cannot tell whether an article was subsequently corrected. The [fictional newsroom walkthrough](../examples/evidence/README.md) exercises that separate case. A current revision index can catch a missing correction even when a draft accurately quotes an obsolete source.

## Reproduce

With the locked dependencies, the offline audit below checks the manifest fingerprint, schedule, row order, coverage, cutoff and timings. It needs neither the archive nor a model server. The optional CSV command needs an unused filename.

~~~sh
uv run python -m trials.wiki_scores
uv run python -m trials.wiki_scores --csv decisions.csv
~~~

The CSV names the one-based JSON archive row, reference category, single-pass direct raw and JJM-all controls, then the small, direct rendered and routed answers, primary weight and referral flag for each round. The raw file stores each timed row as `[archive row, choice, JEV calls, primary weight or null, elapsed nanoseconds]`. Repeated passes are repeated observations of the same titles.

For a fresh measurement, download [the pinned archive](https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip) as `wikinews.zip`. Set `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `OMP_NUM_THREADS` to 1. Verify the sample offline first. The final command sends public titles to an explicitly selected [AutoTrust server](AUTOTRUST.md). Replace loopback only with a designated private endpoint. Keep the recorded results intact.

~~~sh
uv run python -m trials.wiki_data wikinews.zip
uv run --extra text python -m trials.wiki_timing --archive wikinews.zip --ollama http://127.0.0.1:11434 --out repeat.json
uv run python -m trials.wiki_scores repeat.json
~~~
