# Which decisions should a person see first?

Suppose 3,080 tickets arrived overnight and a team can open 308. A model with 95.78% accuracy still misroutes 130. The operational question is how many of those mistakes the team will actually see.

JJM offers two local commands for this job. `replay` measures what would happen to labeled examples. `queue` picks lines from a real batch without needing labels. Neither command executes actions, promotes a head, updates a policy or writes a review decision.

For a second model to handle low-scoring decisions, use [intelligent routing](ROUTING.md). Its preview shows exactly which rows would leave the first model. The review budgets below rank work for a person.

## Try the small example

Use Python 3.10+ and uv from the repository root. This fits a CPU classifier using eight invented tickets and the example artifact store under `runs/tfidf`. The fit command promotes this example head there. Use a separate profile and artifact directory if you already rely on a head in that store.

~~~sh
uv sync --locked --extra text
uv run jjm --profiles examples/tfidf/profile.json fit \
    --profile route-text --criterion examples/tfidf/criterion.json \
    --examples examples/tfidf/examples.jsonl --promote
uv run jjm --profiles examples/tfidf/profile.json evaluate \
    --request examples/tfidf/request.json
uv run jjm --profiles examples/tfidf/profile.json replay \
    --request examples/tfidf/request.json \
    --examples examples/tfidf/replay.jsonl --review-percent 10
uv run jjm --profiles examples/tfidf/profile.json queue \
    --request examples/tfidf/request.json \
    --examples examples/tfidf/replay.jsonl --review-percent 10
~~~

The first prediction selects technical support. The next two commands use ten different tickets. In the measured run the closest call was correct. At 10%, the sole mistake stayed outside review. Replace `--review-percent 10` with `--curve` on **replay** to inspect every whole percentage. Tiny examples demonstrate the mechanics. Review quality depends on how well a score ranks your errors.

## Use your own queue

Use a real deployment profile. Pick a single fixed criterion, a scope and the requirements in your request. Provide one JSON object per line in UTF-8. Here is one labeled row.

~~~json
{"state":{"observed_at":"2026-10-09T16:00:00Z","content":{"ticket":"The app freezes on login."}},"label":"technical"}
~~~

* Each state replaces the entire example state. Supply the actual observation time. Missing IDs default to the file line, revision to `1`, evidence to an empty list. Missing required evidence can trigger a hold. Age checks use the clock at evaluation time.
* The label must be an outcome ID for replay. Keep labels outside the state. Queue accepts a missing label and ignores any label supplied. Request criteria, scope, checks and profile come from the template.
* Use disjoint fit, threshold selection and final evaluation data. Group near duplicates, customers or related records before splitting. The tool cannot establish independence for you.
* CLI input paths may be `-` for stdin, one at a time. Input is validated in memory before evaluation. Use bounded files and keep the file unchanged while consuming line numbers. Results are for this batch only.
* A report includes gate counts, reason counts, config, criterion and policy digests, plus the promoted artifact ID if available. The runner rejects changes in the reported configuration or scored artifact mid-run. Exit 2 means invalid input. Exit 3 includes execution failures, any rejects or a batch without passes. Inspect the JSON before consuming results. A hold can coexist with exit 0.

### A batch is ready now

1. Keep the existing `hold_lines` and `reject_lines` separate. Investigate those first according to your own policy. A reject can be an execution failure. A hold may have no prediction.
2. Read `review_lines` in order. They are **one-based physical JSONL line numbers**, including skipped blank lines in the numbering. They identify additional reviews among cases that already passed. No ticket text or user identifiers are printed in the queue.
3. The budget is a percentage of passes, rounded down. If ten cases are already held and 90 pass, 10% allows at most nine additional reviews. The ranking uses the smallest gap between the top two weights. An exact tie crossing the boundary stays together outside the queue, even if that leaves slots unused. Empty selections are possible.
4. Keep normal action and approval paths in the application. The list grants no permission to act. Sample some unflagged cases too, so confident mistakes can still surface.

### Decisions arrive individually

Use replay on a separate validation queue to get a `candidate_min_margin` for a review percentage. This midpoint is available only for a separable interior boundary. The command never changes the requirement. Copy it to `requirements.min_margin` in a **new** test template, preserving stronger existing checks. Replay a separate test queue at 0% additional review. Inspect scored holds, errors among scored holds, unscored holds, rejects, and errors among passes. Changing distributions can change workload. Check the cutoff again before deploying.

A remaining accuracy of `null` means no cases remain. The random reference is the expectation for a uniform sample of the same actual size. Neither margin nor a normalized weight is a calibrated probability. Review counts measure exposure to errors. A human may still miss an error or introduce one.

## The Banking77 run

We grouped [PolyAI Banking77](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data) intents into [eight teams](../trials/routing/data.py) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This is a derived task. The 400 validation rows came from the official training pool, leaving 9,603 examples for JJM's fit procedure including its internal holdout. The official 3,080 test messages had already appeared in earlier studies. Only evaluation used the test labels. Fitting and fixed-threshold selection used the training pool.

| Method | Sent to review | Errors in review | Errors outside review |
| --- | ---: | ---: | ---: |
| Batch, 5% | 154 | 64 | 66 |
| Batch, 10% | 308 | 92 | 38 |
| Batch, 20% | 616 | 117 | 13 |
| Fixed threshold from validation | 275 | 85 | 45 |

At 10% the *batch* contains 70.8% of all mistakes in the review set. A random sample of 308 would contain 13 in expectation. The other 2,772 decisions were 98.63% correct. In the separate *fixed* run, a validation budget of 40 out of 400 produced a minimum margin of 0.3191555671818906. That rule held 8.9% of test messages and exposed 65.4% of errors. Both replays used the integrated TF-IDF backend. The earlier raw-text baseline used a different input representation. No runtime accuracy advantage or general review rate follows from this study.

## Reproduce the full comparison

Place the pinned [train.csv](https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/train.csv) and [test.csv](https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/test.csv) under `data/banking77/`. The loader verifies both file hashes. Use the [frozen split](../benchmarks/jjm-laya-local-benchmark/results/gpu-full-20261015/split.json). The trial fits to a temporary store. The measured environment used Python 3.12.13, scikit-learn 1.9.1 and one BLAS and OpenMP thread.

~~~sh
uv sync --locked --extra text
uv run python -m trials.routing.review
~~~

[Full aggregate report](../site/static/review-curve.json) · [Trial source](../trials/routing/review.py) · [CPU example](../examples/tfidf/README.md)
