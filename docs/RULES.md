# Can JJM turn recurring mistakes into reusable rules?

[Change review and repair costs](../site/static/rules-costs.html) · [3,910 paired decisions](../site/static/benchmarks/rules-decisions.csv) · [Study plan](../trials/rules-protocol.md) · [Full results](../trials/rules-report.json)

**JJM found recurring ambiguities. The useful exceptions depended on which model made the original decision.** Our stronger model, AutoTrust JEV, repeatedly mixed up politics and crime. Its eight proposed word rules failed the historical screen. Applying them anyway would have fixed two errors and introduced thirteen. Keep JEV’s title answer and existing checks as the baseline.

The small classifier had a different problem. It often put stories in politics even when the first paragraph strongly suggested a different section. An exploratory screen selected four exceptions. They fixed 30 mistakes on 391 held-out stories, introduced three and saved an estimated **54m 07s** on the first batch after accounting for discovery, approval, review and corrections. The small model still required far more correction work than JEV.

**No person has approved these rules.** The screens model two possible editorial policies. All review sheets start pending. No profile, routing default or production decision changed.

## What happened on the same 391 stories

First-batch totals assume historical labels are available and historical predictions have to be computed. They include the cost of inspecting every proposed rule, including the ones declined. Subsequent batches reuse the same decisions about rules. Human work is modeled throughout. Section accuracy measures agreement with one archive tag.

| Model and policy | Raw matches | Raw accuracy | Errors inside / outside 39 checks | Expected accuracy after checks | First batch | Each later batch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| JEV, no rules | 365 | 93.35% | 12 / 14 | 95.67% | 68m 21s | 68m 21s |
| JEV, strict screen | 365 | 93.35% | 12 / 14 | 95.67% | 85m 58s | 68m 21s |
| JEV, apply all eight | 354 | 90.54% | 16 / 21 | 93.69% | 110m 41s | 93m 04s |
| Small, no rules | 301 | 76.98% | 20 / 70 | 80.98% | 241m 06s | 241m 06s |
| Small, strict screen | 301 | 76.98% | 20 / 70 | 80.98% | 249m 21s | 241m 06s |
| Small, apply all eight | 328 | 83.89% | 11 / 52 | 85.99% | 186m 59s | 178m 45s |
| **Small, exploratory four** | **328** | **83.89%** | **11 / 52** | **85.99%** | **186m 59s** | **178m 45s** |

The **primary comparison failed**. The strict screen enabled zero proposals for either model. Its alert-only control had no triggers to prioritize. JEV lost 17m 37s in setup with no recurring benefit. Reusing existing decision logs cuts that cost to 8m 06s. Even the alternative screen found no JEV rule to accept. No repeated batch recovers that investment under these assumptions.

## Which rules held up?

JEV made 51 mistakes in discovery. Politics versus crime accounted for 30, with disagreements in both directions. The same pair accounted for 28 of the next 42 misses. **That is a recurring question worth asking an editor.** The specific word patterns were much less stable. For example, moving a politics story to crime when its lead mentioned “prison” fixed three matches and spoiled one in discovery. It fixed none and spoiled three in validation. It did not trigger on the test stories.

The miner examined 37,011 distinct conditions on JEV and 47,583 on the smaller model. Of these, 62 and 464 passed the discovery filters. That many chances to find a coincidence make an independent check essential. The eight JEV proposals together changed 15 test decisions. They fixed two, spoiled 13, and introduced seven mistakes outside review.

On the small model, 106 of the 141 discovery misses were filed as politics. [The exploratory alternative](../trials/rules-sensitivity.md) kept the minimum evidence requirements and allowed at least three validation fixes per loss. We specified this alternative **after** seeing the small model's validation counts and **before** opening test results. Four drafts qualified. Each starts from a politics answer.

| Draft | Proposed exception | Validation fixes / losses | Test triggers | Test fixes / losses |
| --- | --- | ---: | ---: | ---: |
| R02 | Gap below 0.50 and a crime word in the lead → crime | 23 / 3 | 15 | 12 / 1 |
| R06 | Two distinct crime words in the lead → crime | 16 / 5 | 11 | 10 / 1 |
| R07 | Gap below 0.50 and a crime word in the title → crime | 17 / 4 | 7 | 5 / 1 |
| R08 | Gap below 0.50 and a sports word in the lead → sports | 38 / 2 | 21 | 19 / 1 |

Individual effects overlap. The four proposals opened 222 bodies, matched 36 stories, disagreed with one another on three and changed 33 answers. They fixed 30 and spoiled three. Of those changes, **20 fixes and two new mistakes** were outside the review queue. Applying all eight small-model proposals achieved the same aggregate score through different decisions. It fixed 32, spoiled five, changed two misses to other misses and left four new mistakes outside review. The two policies disagreed on 20 stories. The narrower policy had fewer harmful changes here.

## One explicit editorial instruction

[This follow-up](../trials/rules-pair-protocol.md) was frozen after seeing the historical confusion counts and before examining test outcomes. JJM found the leading section pair. The assistant wrote the following instruction from historical examples. No editor supplied or approved it.

> For Politics and conflicts versus Crime and law, file by the main event. Prefer Crime and law for a specific offense or legal proceeding, even involving a politician. Prefer Politics and conflicts for government policy, protests or organized hostilities, even if police or prisons are involved. Other sections remain available.

Whenever the top two original choices were politics and crime, we tested two fresh reads of exactly the same title, one with the usual question and one with that instruction appended. We alternated which went first by a fixed hash. All four sections remained possible. **198 of 391** stories qualified. Each simulated path pays for one second read per eligible story. Neither path pays for the research control on the other path.

| JEV path | Calls | Raw matches | Errors in / out | Expected accuracy after review | Warm machine | Human per batch | Ongoing total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original titles | 391 | 365 | 12 / 14 | 95.67% | 162.32 s | 65m 38s | 68m 21s |
| Repeat unchanged | 589 | 364 | 13 / 14 | 95.62% | 231.77 s | 66m 34s | 70m 26s |
| Editorial instruction | 589 | 366 | 12 / 13 | 95.92% | 289.88 s | 62m 38s | 67m 28s |

Compared with the original titles, the instruction corrected five decisions, spoiled four and changed one miss to another. One fix and no new errors fell outside review. Compared with the unchanged repeat it gained six and lost four. The instruction helped with a foreign ministry confirming a bookseller’s arrest, but moved a challenge to an expulsion order away from the archive's politics tag. A court decision can reasonably fit both sections.

One fewer later repair saves three modeled human minutes. Extra machine work consumes 127.56 seconds, leaving **52.44 seconds per batch**. That is a small margin on a single run. Counting historical predictions and one minute to consider this policy, the first batch takes **78m 00s**. The first cheaper batch is 13 if the observed effect repeats. With existing logs, the first batch takes 68m 28s and the second recovers the cost. These projections treat the explicit policy as a separate experiment. If an editor also inspects the eight declined JEV drafts first, add 8m 06s once, sharing the historical logs. The combined process would need 22 batches to break even before charging for writing the policy.

We did not measure drafting time. With fresh historical predictions, ten batches still fall short of break-even by about 107 seconds even if drafting were free. With existing logs, ten batches leave about 7m 44s for drafting. The timing calculator covers the mined rules. This separate [instruction comparison](../trials/rules-pair-report.json) records the additional calls and costs.

## How we priced the work

We inspected the 39 smallest original gaps, with ties broken by archive ID. Keeping the same queue makes it possible to tell whether a rule saved a correction that a person would otherwise have made. The alert control alone could move a story forward. No draft passed its strict screen, so alert order stayed unchanged.

* **Initial review.** One minute per proposal, accepted or declined. The strict screen and the four-rule alternative both pay eight minutes. No rule review is charged to the baseline. Historical tags are assumed available without new labeling work.
* **Per article.** Each check takes 15 seconds. Reviewers fix 80% of queued errors and spoil 2% of correct reviews. Each change costs 30 seconds. Every outstanding error then costs three minutes to repair. Accuracy is expected agreement after checks and before later repair. The serial total adds all human and machine seconds without overlap.
* **Worked example.** Small-model human time drops from 14,464.8 to 10,722.6 seconds per batch. Checking stays at 585 seconds. Editing falls from 491.4 to 280.8 seconds, and later repairs from 13,388.4 to 9,856.8 seconds. After 480 seconds for rule approval, 14.59 seconds for historical scoring and discovery, and 0.30 seconds of extra warm machine time, the first batch saves 3,247.3 seconds.
* **Sensitivity.** At 30 seconds per draft the small model saves about 58 minutes on the first batch, at three minutes it saves about 38. If a remaining mistake costs only one minute to fix, ongoing savings drop from 62.36 minutes to 23.13 minutes. No review increases that estimate to 81 minutes at the original repair cost. Doubling the checks drops it to 47.88 minutes. These projections assume the same section mix, error rates, rules and review behavior.
* **Measurement boundary.** The classifier times include one warm request per title. We timed rule generation, lazy lead extraction, matching and queue construction separately. All story data were already in memory. Additional retrieval, common model fitting, startup, file access, transcript preparation, continued rule maintenance and human drafting are excluded. The small model fitted 4,137 records after the internal holdout in 4.03 seconds and warmed in 1.74 seconds. JEV used 1,389 historical calls (571.40 seconds), 391 test calls (162.32 seconds), 396 follow-up calls and two warm-ups (58.36 and 1.17 seconds). All 2,178 requests completed on the private pinned model. No manual-only workflow was timed.

### Uncertainty and decision

The intervals below are descriptive 95% paired bootstrap intervals across 5,000 resamples of test stories, seed 20261220. Each story keeps its review membership. We do not refit models or change proposals between draws. Human minutes saved exclude one-time approvals and machine time.

| Policy vs its own original titles | Raw difference in percentage points | Post-review difference in points | Ongoing human minutes saved |
| --- | ---: | ---: | ---: |
| JEV, all eight | −2.81 [−4.86, −1.02] | −1.97 [−3.46, −0.77] | −24.72 [−42.51, −9.93] |
| Small, exploratory four | +6.91 [+4.35, +9.72] | +5.02 [+2.83, +7.41] | +62.37 [+36.30, +90.51] |
| JEV, explicit instruction | +0.26 [−1.28, +1.79] | +0.26 [−0.18, +0.91] | +3.00 [−4.44, +11.79] |

The JEV instruction is too uncertain to adopt from this result. The small classifier improved substantially relative to its own baseline, yet 52 errors still escaped review, against 14 for plain JEV. The practical next test is for two editors to resolve the recurring category boundary independently. Record acceptable alternatives and their consequences, then test those decisions on new material with real review times. On this task keep the plain JEV baseline.

## Where the rules came from

The [plan](../trials/rules-protocol.md) was committed before collecting predictions. We reused the [previous section question](VERIFY.md) and grouping safeguards. Groups had to belong wholly to one period. One latest article represented each group. The early years supplied historical data, including records used for training in the previous study. No previous test row entered this test.

| Stage | Years | Articles | Use |
| --- | --- | ---: | --- |
| Prior examples | Through 2008 | 5,172 | Word associations and small classifier fit |
| Discovery | 2009–10 | 700 | Find recurring mistakes in a fixed hash sample |
| Validation | 2011–13 | 689 | Check each frozen proposal independently |
| Test | 2014, 2015, 2018 | 391 | Evaluate without tuning |

The test included 158 politics, 96 crime, 65 disasters and 72 sports stories. The previous study used the intervening years. One test article lacked an eligible lead and stayed in the sample. None of the 390 eligible test leads reached 30% Jaccard overlap in five-word sequences with another test lead or the 6,542 eligible earlier leads. Grouping cannot rule out related reporting or pretraining exposure.

The [miner](../trials/rules_mine.py) looks for a model’s recurring confusion between two sections. It searches individual headline and lead words, associations with a section, the runner-up and combinations with a gap below 0.50 between the original top two weights. A section word must appear in at least five early articles, with at least 70% assigned to that section. Each article votes once per word. The lead is the first eligible prose line, capped at 320 characters. A word association is a statistical clue. Its meaning can shift over time.

A draft needs at least two discovery fixes, more fixes than losses and at least half its triggers fixed. Rank by net fixes, more fixes, fewer triggers and a stable condition order. Require each new draft to cover another fix. Keep at most eight per model. The [screen](../trials/rules_draft.py) requires at least two validation fixes, a majority of triggers fixed and no spoiled matches. A rule that changes one wrong section to another counts as neither a fix nor a loss. Every rule reads the original decision, so rules cannot trigger each other. If two matching drafts recommend different sections the original stands.

## Reviewing a rule privately

The offline review sheets show **only discovery and validation**. A reviewer can inspect the exact conditions, section word lists and examples, including original matches which the proposal would have spoiled. Every decision starts pending. Approve, reject, defer or leave pending, then download `decisions.json` to retain the choices before closing the page. The file also contains any notes. Keep it local. The replay checks the model, proposal digest and ordered IDs. Only explicit approvals change the retrospective prediction, and the replay does not write to JJM’s profiles or activate anything. This is an offline experiment, with no identity verification or production approval service.

Use the [pinned archive](https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip) as `wikinews.zip` and an existing local `runs/` directory. Generate each review sheet at an unused path. To evaluate a decision file, use the same model that produced the sheet. The personal comparison retains the one-minute-per-proposal assumption even for pending decisions. It omits notes from results.

~~~sh
uv run python -m trials.rules_draft --archive wikinews.zip --model jev --review runs/jev-review.html
uv run python -m trials.rules_draft --archive wikinews.zip --model cpu --review runs/cpu-review.html
uv run python -m trials.rules_scores --model jev --archive wikinews.zip --decisions runs/decisions.json --report runs/my-results.json
~~~

For the separate [editorial question](../trials/rules-pair.json), create a sheet and replay an exported decision using its own command. The review examples and pair counts come from earlier stories. They illustrate the question. Only the test results measure the proposed wording.

~~~sh
uv run python -m trials.rules_pair_scores --archive wikinews.zip --review runs/pair-review.html
uv run python -m trials.rules_pair_scores --decisions runs/decisions.json --report runs/my-pair.json
~~~

To rebuild the paired comparison without inference, run `uv run python -m trials.rules_pair_scores`. A fresh controlled reread on the recorded baseline requires the same server version and model, an unused output path and an authorized endpoint. For example, run `uv run python -m trials.rules_pair --archive wikinews.zip --ollama http://127.0.0.1:11434 --out pair-new.json`, then `uv run python -m trials.rules_pair_scores --pair pair-new.json`.

## Reproduce the measurements

The [frozen manifest](../trials/rules-manifest.json), [JEV title log](../trials/rules-jev.json), [small model log](../trials/rules-cpu.json), [JEV drafts](../trials/rules-jev-drafts.json), [small model drafts](../trials/rules-cpu-drafts.json) and measured [JEV](../trials/rules-jev-run.json) and [small model](../trials/rules-cpu-run.json) rule matches support scoring without a model or the archive. The CSV lists the original and final section, rule triggers, conflicts, body access and rank for each article and policy. Each story appears ten times across the two models.

~~~sh
uv run python -m trials.rules_scores
uv run python -m trials.rules_scores --report results.json --calculator costs.html --csv decisions.csv
~~~

With the archive, check input identities and overlapping prose, rebuild the drafts with the review commands above, then verify the applications.

~~~sh
uv run python -m trials.rules_data wikinews.zip --overlap
uv run python -m trials.rules_apply --archive wikinews.zip --model jev
uv run python -m trials.rules_apply --archive wikinews.zip --model cpu
~~~

For new measurements, set `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `OMP_NUM_THREADS` to 1. Use an authorized [private server](AUTOTRUST.md) with the pinned model. Only the JEV command sends title text. Use distinct output paths. Pass the new log to `rules_draft` with `--log` and `--out`, then use `rules_apply` with `--log`, `--draft` and `--out`. The default scoring CLI reads the committed study. Use `trials.rules_scores.study(manifest, materials)` with the parsed manifest and a dictionary mapping `jev` and `cpu` to (log, draft, run) triples to score new material separately.

~~~sh
uv run --extra text python -m trials.rules_local --archive wikinews.zip --out cpu-new.json
uv run python -m trials.rules_jev --archive wikinews.zip --ollama http://127.0.0.1:11434 --out jev-new.json
~~~

English Wikinews contributors via [MegaRhyme](https://www.megarhyme.com/blog/wikinews-dataset/), [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). We grouped articles, shortened leads, extracted word associations and computed section decisions. The local review sheets contain example headlines and selected leads. The public calculator and CSV contain derived records only.
