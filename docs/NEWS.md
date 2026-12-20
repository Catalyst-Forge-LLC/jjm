# How long did the news queue take?

[Read the results](../site/pages/news.md) · [Inspect all 240 decisions](../site/static/benchmarks/news-decisions.csv) · [Frozen protocol](../trials/news-protocol.md) · [Raw times and predictions](../trials/news-results.json)

**Follow-up.** The [Wikinews study](WIKINEWS.md) kept the cutoff, matched the direct and routed inputs and checked all 240 decisions on a second source. The net gain in science and technology did not recur.

## The result

Using the same larger model for every headline took a median **68.885 seconds**. With JJM deciding when to ask it, the median was **37.725 seconds**. JJM matched 216 of 240 source categories, compared with 206 for the larger model alone. The small model alone matched 202 and took 0.556 seconds. All nine passes completed. The decisions for each approach were identical across its three passes.

| Choice | What ran | Larger model calls | Correct |
| --- | --- | ---: | ---: |
| Small model | JJM with TF-IDF and logistic regression | 0 | 202 |
| Larger model | AutoTrust JEV through the System One API | 240 | 206 |
| JJM chooses | Small model first, then JEV on passing scores below 0.70 | 89 | 216 |

We used the cutoff from the [public incident experiment](PUBLIC-INCIDENTS.md). Commit `9b8a280` recorded the [test plan](../trials/news-protocol.md) before scoring. No grid search, additional rules or data-dependent prompts. The earlier labeled pool benefits both small-model paths. Direct JEV used the four section names and question without a task-specific fit.

The 45.2% time reduction is `(median(direct) - median(routed)) / median(direct)`. Fitting once took 6.951 seconds including text rendering and saving the trained model. Charging that entire fit to one batch gives an estimated 24.209 seconds saved on this setup. Model loading, installation, labeling and human review are outside the comparison.

## Why the result changed

Of the 151 cases JJM kept with the small model, 13 corrected a direct JEV mistake and two introduced a mistake. Among the 89 referrals, JJM had one additional mistake compared with direct JEV. JJM passes the usual rendered state to JEV, while the direct program uses raw text. The two paths therefore differ in formatting as well as selection. This run cannot isolate the effect of each.

Relative to using the small model for everything, referrals fixed 18 errors and introduced four. If the goal is throughput alone, the small model wins by a wide margin. A new queue may change which approach is worth running.

## Where the models helped

**Follow-up analysis, December 20.** We grouped the [saved decisions](../site/static/benchmarks/news-decisions.csv) after scoring. This adds no new cases or calls. The small model’s score determined which headlines were sent. The groups differ by design.

| Headlines | Count | Small model correct | Direct JEV correct | Routed correct |
| --- | ---: | ---: | ---: | ---: |
| Kept with the small model | 151 | **146** | 135 | 146 |
| Sent to JEV | 89 | 56 | 71 | **70** |

The small model got eleven more right on the headlines it kept than direct JEV did. On the 89 it sent, JEV inside the router got fourteen more right than the small model. The remaining one-answer difference between direct and routed JEV on that group is a reason to test identical input formatting. It does not tell us what caused the difference.

| Reference section | Headlines | Small model correct | Direct JEV correct | Routed correct | Change vs direct |
| --- | ---: | ---: | ---: | ---: | ---: |
| Science and technology | 75 | 54 | 50 | 60 | +10 |
| Entertainment | 73 | 67 | 71 | 70 | −1 |
| Business | 55 | 51 | 52 | 53 | +1 |
| Health | 37 | 30 | 33 | 33 | 0 |

The ten-answer net gain concentrates in one section. Across the other 165 stories the two approaches each matched 156 labels. This is an exploratory breakdown. A queue with different topics could tell a different story. Freeze the section comparison before testing another source.

To verify both tables, run this Python snippet from the checkout. The first pair of rows groups by the route taken. The rest group by the reference label.

~~~python
import csv
from pathlib import Path

path = Path("site/static/benchmarks/news-decisions.csv")
with path.open(encoding="utf-8", newline="") as stream:
    rows = list(csv.DictReader(stream))
for field, values in [("asked_larger_model", ["no", "yes"]),
                      ("reference", ["technology", "entertainment", "business", "health"])]:
    for value in values:
        group = [r for r in rows if r[field] == value]
        hits = [sum(r[k] == r["reference"] for r in group)
                for k in ("small_model", "larger_model", "jjm")]
        print(value, len(group), *hits)
~~~

## Verify locally without inference

From the repository root, install the locked dependencies with uv. The [auditor](../trials/news_scores.py) reads the saved answers, counts fixes and regressions and compares repeated passes. It needs neither the dataset nor a server.

~~~sh
uv run python -m trials.news_scores
uv run python -m trials.news_scores --csv decisions.csv
~~~

The optional export requires a new output path. It checks that the three repeats agree on every answer and referral before producing one row per story. In the raw evidence, S means the small model, D means direct JEV and R means JJM routing. Each pair records the selected section and how many times JEV was called. Times are in nanoseconds. The code `technology` covers science and technology.

## Repeat the live measurement

1. Download Fabio Gasparetti’s [News Aggregator](https://doi.org/10.24432/C5F61C) from [UCI](https://archive.ics.uci.edu/static/public/359/news+aggregator.zip), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Save it as `news-uci.zip`. The runner checks the archive digest. Only headline text goes into model inputs. Our derived CSV retains UCI IDs and maps category codes to names. It adds predictions and referral decisions.
2. Set up the [pinned model](AUTOTRUST.md) on an authorized local server. Use an explicit private address if the server is on another machine. The runner sends titles to it. Set `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `OMP_NUM_THREADS` to `1` before launching.
3. Choose a fresh output filename. Run this from the checkout with Python 3.12.13 and scikit-learn 1.9.1 to match our software environment.

~~~sh
uv run --extra text python -m trials.news_timing --archive news-uci.zip --ollama http://127.0.0.1:11434 --out news-repeat.json
~~~

The [runner](../trials/news_timing.py) uses a temporary model directory. It samples by story after a time split, then orders the 240 examples identically for every pass. It warms each method once with an earlier title and rotates the serial order over three rounds. The experiment used a Windows client and a separate MacBook on a private connection. Direct calls checked the model pin before each batch. JJM's own checks on every referral were timed. A failed decision stops the experiment.

The router’s third run took 14.889 seconds, substantially less than 37.725 and 38.858 in the first two. The model server stayed warm. We did not control for server-side caching, network variance or changes in machine load. Three passes establish a repeatable set of decisions on this sample and leave uncertainty around elapsed time. A larger study should vary the order of stories, test new sources and compare colocated, concurrent and batched workloads.
