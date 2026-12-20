# Which incident claims should the next shift double-check?

[Inspect the seven mistakes](../site/static/log-checks.html#incidents) · [Protocol](../trials/incident-protocol.md) · [Cases](../trials/incident-cases.jsonl) · [Saved scores](../trials/incident-results.json)

Canary logged 28 failures. Stable logged 72. The handoff says the total exceeded 100. Direct AutoTrust JEV chose “supported” with a winning score of 0.967. The score is an uncalibrated model weight. JJM’s local check added the counts, compared the sum with the strict threshold and held the answer for review. [Open claim 14](../site/static/log-checks.html#incident-14).

## What changed at the same review cost?

Both paths got **29 of 36** right before review. Every verdict was identical. We counted wrong answers outside review, assigning no credit for a hypothetical human correction. Cost here means number of reviews. We did not measure reviewer time, inference cost or latency.

| How we picked cases | Reviews | Errors held | Errors outside review |
| --- | ---: | ---: | ---: |
| Direct JEV, smallest gap between its top two scores | 7 | 3 | 4 |
| JJM + JEV, local rule disagreement | 7 | 7 | 0 |
| Direct JEV, lowest winning score | 7 | 3 | 4 |
| JJM input, smallest score gap without rules | 7 | 3 | 4 |
| Direct JEV, same rules applied offline | 7 | 7 | 0 |
| Direct JEV, six smallest gaps | 6 | 3 | 4 |
| JJM + JEV, six slots with disagreements first | 6 | 6 | 1 |

Seven was the actual number of holds. We matched the score queues to that count as specified before scoring. The last two rows simulate a separate fixed budget of six, breaking ties between disagreements by smallest score gap first. The seventh live hold remained unresolved.

The direct margin queue missed claims 03, 06, 13 and 14. They cover an unknown event order, a UTC offset, mixed upper and lower bounds, and a strict threshold. Direct JEV with the same checks tied JJM. The useful capability is a ready-made rule check, an explicit hold and a record of why it happened. A team with the same rules could implement that policy independently.

## Where the test stops

We froze 36 synthetic examples and [the comparison plan](../trials/incident-protocol.md) at `446338a` before scoring. Each record stands alone. We used the same pinned model, assertion instructions and outcomes. The direct path received the raw record. JJM added its usual [state header](LOG-TRIAL.md#what-did-jev-do-on-its-own). The model never saw the answer key. Repeating in reverse case order reproduced the verdicts, weights and hold decisions.

The 24 structured inputs were designed for the existing `log-1` grammar. It can decide them without a model. We enabled `verify_facts` only for those inputs, using the source type known before inference. We left the other 12 natural-language notes to JEV, which got all 12 right. Neither coverage nor accuracy on real incidents follows from that. The next test should use independently labeled, unseen handoffs and count unsupported records, false holds and review time.

## Reproduce

From a checkout, the first command replays all queues offline. The second needs the [pinned JEV server](AUTOTRUST.md) and a fresh output path. It sends only fictional records and claims to that server.

```sh
uv run python -m trials.incident
uv run python -m trials.incident --ollama http://127.0.0.1:11434 --out incident-repeat.json
```

[Build the interactive report](REPORT.md#measure-a-backend-change-before-adding-checks) from the saved studies. See the [public incident tests](PUBLIC-INCIDENTS.md) for a separate classification and routing experiment. The report’s incident view exports the review queues separately from the backend comparison.
