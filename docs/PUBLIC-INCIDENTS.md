# How often does an incident update need JEV?

[Explore the public tests](../site/static/log-checks.html#public) · [Frozen plan](../trials/status-protocol.md) · [Transfer test](../trials/status-external-protocol.md) · [Live routing example](../trials/status_route.py)

Imagine importing an archive where incident bulletins have lost their phase tags. A small classifier can handle familiar wording. The application can ask AutoTrust JEV about the rest. We tested this by hiding provider metadata, making a four-way choice from the unedited text, then comparing the result to the published phase. Use the provider’s tag directly when it exists.

[Set up the same CPU-first policy](ROUTING.md) with `jjm route`. The original trial runner below remains available as an independent implementation.

## The result worth repeating

| Live setup | First 253 updates | JEV calls | 89 updates from new providers | JEV calls |
| --- | ---: | ---: | ---: | ---: |
| Direct AutoTrust JEV | 244 correct | 253 | 50 correct | 89 |
| JJM + JEV on every update | 244 | 253 | 46 | 89 |
| CPU classifier alone | 224 | 0 | 48 | 0 |
| JJM, CPU first with a 0.70 cutoff | **244** | **58** | **54** | **58** |
| Keyword rule, added after inspecting coverage | 232 | 0 | 41 | 0 |

The CPU model selected an answer when its largest weight reached 0.70. The example application explicitly called JEV only on a hold caused solely by falling below that threshold. Other holds and rejections stop the example. The trial runner implemented that policy explicitly. We chose 0.70 before scoring as an operating point, without a calibration claim.

The first run saved **195 of 253 JEV calls** (77.1%). Compared with direct JEV, two wrong answers became right and two right answers became wrong. Excluding Twilio, both matched 39 of 45 labels with 27 versus 45 JEV calls. On the harder sample it saved **31 of 89 calls** (34.8%), fixed 11 mistakes and introduced seven. Neither sample demonstrates equivalent accuracy in general. We verified the 0.70 policy with fresh live calls. Every selected label and JEV call count matched the replay. Calls count inferences, excluding tag checks. Neither latency nor energy was measured.

The harder sample shows why we count changes on every update. Compared with direct JEV, the CPU corrected ten mistakes and introduced four on the 31 updates it kept. On the 58 referrals, JEV with the JJM heading corrected one more mistake and introduced three. Together those changes account for the increase from 50 to 54 matches.

## From the experiment to the command

We ran [`route_batch`](ROUTING.md#python) against the same 342 records with the same CPU classifier and JEV profile. Preview identified 58 referrals on each set with zero JEV calls. Live routing reproduced the trial's selected answer and JEV call count for every record. This checks implementation parity on existing data. We have two test sets, 253 and 89.

The trial used a score hold to trigger its custom code. The supported command puts that cutoff in `--below 0.70` and leaves `min_top_mass` unset. An actual hold always stops the command. Keep the distinction when reproducing the comparison.

## Does a second opinion improve review?

For this separate question we ran JEV on every update. JJM held a decision whenever the CPU peer disagreed. Direct JEV got an equal number of review slots, ordered by smallest gap between its two highest weights. The table counts mistakes left outside review. A hold does not fix an answer.

| Policy | First set · missed / reviews | New providers · missed / reviews |
| --- | ---: | ---: |
| Direct JEV, score gap | 2 / 31 | 5 / 56 |
| JJM + JEV, disagreement | 2 / 31 | 10 / 56 |
| Direct JEV, lowest winning score | 2 / 31 | 6 / 56 |
| JJM input, score gap only | 1 / 31 | 5 / 56 |
| CPU alone, score gap | 13 / 31 | 8 / 56 |
| Direct JEV with the same CPU peer | 2 / 31 | 8 / 55 |
| Direct JEV, fixed 20% budget | 1 / 50 | 29 / 17 |
| JJM + JEV, disagreements first at 20% | 0 / 50 | 31 / 17 |
| Direct JEV + CPU, disagreements first at 20% | 0 / 50 | 27 / 17 |

The primary review comparison tied on the first set. Score ranking did better on the second. The equal-budget difference in misses per 100 updates (direct minus JJM) ranged from −1.59 to +1.30 in the middle 95% of 5,000 paired resamples of entire incidents on the first set, and −11.24 to 0.00 on the second. Each draw recalculated the hold count and rebuilt the direct queue. This descriptive check cannot account for common templates across incidents or represent a new provider.

## Controls that change the pitch

* Direct JEV and JJM used the same pinned model, instructions and options. Direct JEV got the raw bulletin. JJM added its standard state header. The first set had no verdict changes. On the harder set six changed, with four fewer matches in total. Check how your data is rendered.
* Giving direct JEV the same CPU-first policy in replay produced **244 and 56** matches with 58 JEV calls on each set. At the alternate 0.90 cutoff JJM matched 244 and 46 with 219 and 88 calls. Direct fallback matched 244 and 50. A team can build a comparable router outside JJM.
* Averaging the JJM and CPU weights in replay matched **59 of 89** on the harder test, up from 50 for direct JEV. The blend fixed 19 mistakes and added ten. Using direct JEV with the same CPU scores also matched 59. On the first set those blends matched 244 and 245, respectively. Blends require JEV for every record. These are exploratory results.
* For the keyword baseline, choose the sole distinct phase word if present and otherwise the most frequent training label, investigating. On the first set 230 bulletins had one distinct phase word, two had multiple and 21 had none. On the 23 without a unique word, direct JEV matched 16, the CPU-first route 17 and the keyword baseline four.

The practical reason to adopt JJM is a common interface for fitting a small local model, enforcing acceptance conditions, recording the reason for each hold and replaying alternatives on your own labels. Direct JEV is simpler if you have no prior labels, need just one verdict or already run a comparable policy. Keep trivial rules in the benchmark.

## Public records and split

On December 20, 2026 we captured public feeds from [GitHub](https://www.githubstatus.com/api), [Cloudflare](https://www.cloudflarestatus.com/api), [Twilio](https://status.twilio.com/api), [Reddit](https://www.redditstatus.com/api) and [OpenAI](https://status.openai.com/api/v2/incidents.json). Providers assign the phases investigating, identified, monitoring and resolved. The task measures agreement with their editorial decisions. A single bulletin can lack context.

We froze the [snapshot hashes](../trials/status-manifest.json), split, prompt and scoring plan at `cf00daa` before inference. Of 1,039 updates from 225 incidents we excluded 69 from incidents crossing the December 12 UTC cutoff and 317 repeated texts. Deduplication collapsed case and whitespace. The earlier 400 examples from 135 incidents comprised 320 fit and 80 internal validation rows. The 253 later updates came from 64 separate incidents across Twilio (208), OpenAI (22), Cloudflare (16) and GitHub (7). Reddit supplied earlier examples only. No incident IDs, timestamps, provider fields, answer keys or hand-built time and quantity rules entered inference. Text itself can contain clues.

After noticing the literal phase words we froze [a second sample](../trials/status-external.json) at `40053ad` before evaluating it. We retained one update per incident with no explicit phase word, deduplicated against the earlier sets, capped at 20 incidents per provider. These came from [Discord](https://discordstatus.com/api) (17), [Dropbox](https://status.dropbox.com/api) (20), [npm](https://status.npmjs.org/api) (8), [Atlassian](https://status.atlassian.com/api) (13), [Zoom](https://status.zoom.us/api/v2/incidents.json) (11) and [Vercel](https://www.vercel-status.com/api) (20). This deliberately difficult sample includes earlier years. We did not refit on their data.

## Reproduce

The checked-in scores include public identifiers, provider labels, scores and holds. Bulletin text and fitted artifacts stay out of Git. To replay both sets and build the report without a model or a feed download, run these commands from the checkout.

```sh
uv run python -m trials.status_scores
uv run python -m trials.status_scores --stress
uv run python -m trials.log_report --out incident-study.html
```

The feeds are rolling windows. Fresh downloads cannot reproduce a historical snapshot. Live reproduction requires the matching `<host>-20.json` captures of each provider’s `/api/v2/incidents.json` in one directory and the [pinned local model](AUTOTRUST.md). The runs used Python 3.12.13 and scikit-learn 1.9.1 with one BLAS and OpenMP thread. Repeat with `--stress` and fresh output paths for the second test.

```sh
uv run --extra text python -m trials.status_run --feeds snapshots --ollama http://127.0.0.1:11434 --out paired.jsonl
uv run --extra text python -m trials.status_route --feeds snapshots --ollama http://127.0.0.1:11434 --out routed.json
```
