# JJM field guide

**Every model wants to answer your question. JJM helps you decide which model should.**

A team has a thousand messages to sort. A small model trained on past decisions can handle much of that work quickly. A larger model can help with unfamiliar messages. How do you tell which messages to send, and whether the extra work paid off?

Just Judgment Machine lets a developer try that decision on past records, inspect the mistakes, then run the same policy locally. You define the possible answers, evidence and checks. Your application owns the next action.

**Handoff · December 20, 2026** · Local alpha · Apache 2.0 · Python package `jjm-engine` at `0.1.0.dev0` · Last measured implementation and site snapshot `3671990`. The routing work is committed locally. This snapshot makes no assumption about what is on the public site or package index.

## Pick up the work

| If you have… | Start here |
| --- | --- |
| Two minutes | Read the comparison below and the [one-minute story](MESSAGING.md#the-one-minute-story). |
| Ten minutes | Read [what changed our minds](LESSONS.md) and try the small demo below. |
| A development session | Start with [the next experiment](ROADMAP.md#next-experiment) and the [routing contract](ROUTING.md#read-a-decision). |
| A skeptical reviewer | Share the [timing study](NEWS.md), [per-story decisions](../site/static/benchmarks/news-decisions.csv) and [controls on a second task](PUBLIC-INCIDENTS.md#controls-that-change-the-pitch). |
| A release to prepare | Use the [release checklist](ROADMAP.md#release-checklist) and [claims guide](MESSAGING.md#what-we-can-say). |

## What we know

All three sets below used the same routing cutoff. A small model trained for the task answered first. On passing scores strictly below 0.70, JJM asked AutoTrust JEV. Counts are matches to the recorded labels. Each row is a different sample.

| Task | Small model only | Larger model only | JJM chooses | Larger model calls with JJM |
| --- | ---: | ---: | ---: | ---: |
| [240 news headlines](NEWS.md) | 202 | 206 | **216** | 89 of 240 |
| [253 service updates](PUBLIC-INCIDENTS.md) | 224 | 244 | **244** | 58 of 253 |
| [89 harder updates from other providers](PUBLIC-INCIDENTS.md#public-records-and-split) | 48 | 50 | **54** | 58 of 89 |

Only the news experiment timed all three approaches. The median warm batch took **37.7 seconds with JJM versus 68.9 with the larger model alone**. The small model alone took **0.56 seconds**. Training took 6.95 seconds once. The time saved depends on what you would otherwise run. Across the two service studies we counted calls. We did not measure staff time, financial savings or energy use.

The most useful finding is [where each model helped](NEWS.md#where-the-models-helped). The small model did better on the 151 headlines it kept. The larger model did better on the 89 it received. The question for the next experiment is whether this pattern holds on a new source with a different mix of topics.

## What exists today

| Need | Working path | Important boundary |
| --- | --- | --- |
| Get one answer from a set | [`evaluate`](../README.md#what-it-does) | The caller supplies a snapshot, criteria and requirements. Model output is a normalized weight. |
| Learn from prior decisions | [`fit`, promotion and scoped acceptance](../README.md#fitted-head-route) | Training, serving a model and accepting its validation report are separate decisions. |
| See how a policy would behave | [`route --preview`](ROUTING.md#measure-a-batch) | The first model runs. Preview leaves would-be referrals on hold and never starts the second profile. |
| Send eligible cases to another model | [`route` and `route_batch`](ROUTING.md#python) | Two distinct real profiles, one criterion, one shared timeout per item. A failed requirement stops that path. |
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
* [Wording](ASSERTIONS.md) → [90 paired claims](PAIRED.md) → [24 log claims](LOG-TRIAL.md) → [36 handoff claims](INCIDENT-TRIAL.md) → [public updates](PUBLIC-INCIDENTS.md) → [timed news](NEWS.md). These answer different questions. Never pool the scores.
* [Roadmap](ROADMAP.md) separates proposals from measured features. [Messaging](MESSAGING.md) keeps examples and claims tied to the evidence. [Build backlog](../TODO.md) tracks implementation work.

## Maintain this handoff

After each consequential run, add a dated entry to the experiment log, link the frozen protocol and outcome files, and state what changed the next decision. Update the summary, any affected site claim and its regression check together. Preserve null results, count regressions and label simulations. Keep personal correspondence and private working notes outside tracked documents. The local folder `docs/local/` is ignored by Git and should be excluded from any shared archive.
