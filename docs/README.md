# JJM field guide

**Every model wants to answer your question. JJM helps you decide which model should.**

A team has a thousand messages to sort. A small model trained on past decisions can handle much of that work quickly. A larger model can help with unfamiliar messages. How do you tell which messages to send, and whether the extra work paid off?

Just Judgment Machine lets a developer try that decision on past records, inspect the mistakes, then run the same policy locally. You define the possible answers, evidence and checks. Your application owns the next action.

**Handoff · December 20, 2026** · Local alpha · Apache 2.0 · Python package `jjm-engine` at `0.1.0.dev0` · Latest news experiment frozen at `683ab54` with the separate rereading comparison at `70a9c52`. The routing work is committed locally. This snapshot makes no assumption about what is on the public site or package index.

## Pick up the work

| If you have… | Start here |
| --- | --- |
| Two minutes | Read the comparison below and the [one-minute story](MESSAGING.md#the-one-minute-story). |
| Ten minutes | Read [what changed our minds](LESSONS.md) and try the small demo below. |
| A development session | Start with [the next experiment](ROADMAP.md#next-experiment) and the [routing contract](ROUTING.md#read-a-decision). |
| A skeptical reviewer | Compare [when to ask](RECALL.md), [learning from corrections](FEEDBACK.md), [proposed rules](RULES.md), [evidence and review priorities](VERIFY.md), [evidence selection](EVIDENCE.md), [all 19 passes](../site/static/benchmarks/evidence-decisions.csv), [review costs](DESK.md) and [controls on a second task](PUBLIC-INCIDENTS.md#controls-that-change-the-pitch). |
| A release to prepare | Use the [release checklist](ROADMAP.md#release-checklist) and [claims guide](MESSAGING.md#what-we-can-say). |

## What we know

The first four samples used the same routing cutoff. A small model trained for the task answered first. On passing scores strictly below 0.70, JJM asked AutoTrust JEV. Counts are matches to the recorded labels. Each row is a different sample.

| Task | Small model only | Larger model only | JJM chooses | Larger model calls with JJM |
| --- | ---: | ---: | ---: | ---: |
| [240 UCI headlines](NEWS.md) | 202 | 206 | **216** | 89 of 240 |
| [240 Wikinews headlines](WIKINEWS.md) | 160 | **217** | 216 | 163 of 240 |
| [253 service updates](PUBLIC-INCIDENTS.md) | 224 | 244 | **244** | 58 of 253 |
| [89 harder updates from other providers](PUBLIC-INCIDENTS.md#public-records-and-split) | 48 | 50 | **54** | 58 of 89 |

Both headline studies timed all three approaches. On UCI the median warm batch took **37.7 seconds with JJM versus 68.9 with the larger model alone**. The small model alone took **0.56 seconds**. Training took 6.95 seconds once. The time saved depends on what you would otherwise run. Across the two service studies we counted calls. We did not measure staff time, financial savings or energy use.

The [Wikinews](WIKINEWS.md) row shows first-round label matches. The median warm batch took 27.4 seconds with routing and 77.6 seconds with direct JEV. The two later rounds tied at 216, and the timing gap narrowed to 5.1 seconds in the last round. Direct JEV saw the same rendered title as JJM, while the earlier UCI baseline used raw titles. The [technology advantage](NEWS.md#where-the-models-helped) did not repeat. On the 163 referrals the larger model matched 56 more labels than the small model, but the classifier still kept six mistakes. The [review study](DESK.md) then used the remaining 105 Wikinews articles. Giving JEV an excerpt raised matches from 89 to 93. Routing with excerpts matched 91 and used 63 calls. It saved 13 seconds against JEV on the same evidence, while two extra misses fell outside review. At three minutes per later repair that adds six minutes of human work. [Compare assumptions](../site/static/desk-costs.html) or [time a blind exercise](DESK.md#optional-blind-timing-exercise). No human timings were collected.

On [163 stories from the previously unused years](EVIDENCE.md), JJM opened 114 articles, picked a passage from each and asked JEV about every story. It matched **147 tags** against 142 with every lead and 145 with only titles. Using JEV only for the 114 opened articles matched 146. The [calculator](../site/static/evidence-costs.html) shows when retrieval delay and corrections change the answer. This experiment lives in the trials directory.

The [verification experiment](VERIFY.md) tested 198 articles in four different sections. Only two of eight title misses could be fixed by the tested passages. Predicted gain with risk review took 26m 49s against 25m 32s for titles with mixed review, including assumed labor. [Change the assumptions](../site/static/verify-costs.html) or [inspect the queues](../site/static/benchmarks/verify-decisions.csv).

In [391 held-out stories](RULES.md), repeated errors suggested different rules for different classifiers. The small model benefited from four exploratory exceptions. The stronger model did better with none of its mined rules. [Replay the cost of approval](../site/static/rules-costs.html) or [review proposed exceptions privately](RULES.md#reviewing-a-rule-privately).

In [1,143 fresh UCI stories](FEEDBACK.md), JJM tracked corrections over time. Half the routed proposals never changed a later decision. Keeping the existing router saved an estimated 22 minutes over applying guarded rules. [Follow the decisions by block](../site/static/feedback-costs.html).

[Waiting for a similar headline](RECALL.md) cut rule requests from 19.8 to 8.8 in the June replay. Checking individual cases worked better than approving reusable exceptions. The same extra review budget spent on the closest model scores performed better in June and worse in July–August. [Change the cost of reading examples and waiting for approval](../site/static/recall-costs.html).

## What exists today

| Need | Working path | Important boundary |
| --- | --- | --- |
| Get one answer from a set | [`evaluate`](../README.md#what-it-does) | The caller supplies a snapshot, criteria and requirements. Model output is a normalized weight. |
| Learn from prior decisions | [`fit`, promotion and scoped acceptance](../README.md#fitted-head-route) | Training, serving a model and accepting its validation report are separate decisions. |
| See how a policy would behave | [`route --preview`](ROUTING.md#measure-a-batch) | The first model runs. Preview leaves would-be referrals on hold and never starts the second profile. |
| Send eligible cases to another model | [`route` and `route_batch`](ROUTING.md#python) | Two distinct real profiles, one criterion, one shared timeout per item. A failed requirement stops that path. |
| Verify source coverage | [Offline newsroom example](../examples/evidence/README.md) | The caller supplies the expected revisions independently of the draft. |
| Check a claim | [Assertions](ASSERTIONS.md), [cross-checks and exact checks](CHECKS.md) | A model can agree with another model’s mistake. Exact checks cover a limited grammar. |
| Prioritize human attention | [`replay` and `queue`](REPLAY.md) | The queue identifies cases to inspect. Only a real review can establish corrections. |
| Compare decisions in a browser | [`report`](REPORT.md) | Fit from a labeled CSV or use saved predictions. The HTML can contain sensitive labels and examples. |
| Connect the larger model | [AutoTrust JEV](AUTOTRUST.md) | Set an authorized endpoint and pin the model. A network profile can receive the complete rendered input. |

**Operational rule.** Consume the top-level selection on a route only when `status` is `pass`. A passing answer meets declared requirements and can still be wrong. A held answer needs attention. A rejected result is unusable. JJM takes no external action.

## A clean restart

Run from the repository root with Python 3.10+ and uv. The first run may install dependencies. No running model server is needed for these commands.

~~~sh
uv run --extra text python examples/routing/demo.py
uv run python -m trials.news_scores
uv run python -m trials.wiki_scores
uv run python -m trials.desk_scores
uv run python -m trials.desk_gate
uv run python -m trials.evidence_scores
uv run python -m trials.status_scores
uv run python -m trials.status_scores --stress
~~~

The [fictional demo](../examples/routing/demo.py) should show three small-model decisions, five potential referrals and zero calls to JEV on the measured setup. It uses 0.40 for illustration. One of two small-model mistakes would remain. The next commands recompute results from saved evidence. They do not rerun the models or remeasure the clock.

To generate a report that can be opened offline, run the following with the fictional bike-shop file. Keep private reports outside the website and Git.

~~~sh
uv run --extra text jjm report examples/bike-shop.csv --include-text
~~~

For the site, use the [local build instructions](../site/README.md). From the repository root with site dependencies installed, run `pnpm --dir site build` then `pnpm --dir site run preview --host 127.0.0.1 --port 4381`. Start at `/`, then `/news` for timings, `/routing` for setup and `/log-checks.html#public` for the service comparison.

## Where the evidence lives

* [Origin journal](../ORIGIN-JOURNAL.md) tells the story. [Experiment log](EXPERIMENT_LOG.md) preserves dated findings and earlier uncertainties. [Lessons](LESSONS.md) explains how they changed the product.
* [Original architecture brief](PHASE_1_BRIEF.md) and [spec pack](../specs/jjm-spec-pack/) preserve the starting commitments. Consult the current command guides and tests for live behavior.
* [Wording](ASSERTIONS.md) → [90 paired claims](PAIRED.md) → [24 log claims](LOG-TRIAL.md) → [36 handoff claims](INCIDENT-TRIAL.md) → [public updates](PUBLIC-INCIDENTS.md) → [timed news](NEWS.md) → [second source](WIKINEWS.md) → [review and repair](DESK.md) → [choosing evidence](EVIDENCE.md) → [prioritizing checks](VERIFY.md) → [reviewing reusable rules](RULES.md) → [learning from corrections](FEEDBACK.md) → [first-match approval](RECALL.md). These answer different questions. Never pool the scores.
* [Roadmap](ROADMAP.md) separates proposals from measured features. [Messaging](MESSAGING.md) keeps examples and claims tied to the evidence. [Build backlog](../TODO.md) tracks implementation work.

## Maintain this handoff

After each consequential run, add a dated entry to the experiment log, link the frozen protocol and outcome files, and state what changed the next decision. Update the summary, any affected site claim and its regression check together. Preserve null results, count regressions and label simulations. Keep personal correspondence and private working notes outside tracked documents. The local folder `docs/local/` is ignored by Git and should be excluded from any shared archive.
