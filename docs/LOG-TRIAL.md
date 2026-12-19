# What did the extra review buy?

[Interactive comparison](../site/static/log-checks.html) · [Frozen records and labels](../trials/log-cases.jsonl) · [Saved predictions and scores](../examples/log-comparison.csv) · [How the checks work](CHECKS.md)

JJM used AutoTrust JEV as the primary backend. It got **19 of 24** synthetic claims right. JJM used Qwen3-4B through the plain AnyJev profile as a second opinion. It got **16 of 24** right. They disagreed eight times. They were both wrong three times, twice with the very same answer.

| Required for JEV to pass | Held | JEV errors caught | Correct JEV answers held | Errors among passes |
| --- | ---: | ---: | ---: | ---: |
| No extra check | 0 | 0 | 0 | 5 of 24 |
| Second model agrees | 8 | 3 | 5 | 2 of 16 |
| Exact log check agrees | 5 | 5 | 0 | 0 of 19 |
| Both agree | 10 | 5 | 5 | 0 of 14 |

A hold sends a case for review. It does not change a prediction or guarantee that anyone will fix it. For these particular inputs the extra model added five reviews beyond what the rules required. The rules alone could decide these carefully structured claims. Use ordinary code when the entire decision fits that format.

## The two shared mistakes

**Case 6.** The alarm and restart both occurred after opening. Both judges contradicted the claim that the restart came before the alarm. Both orders remain possible. The log check returned `not_observable`.

**Case 19.** The press logged at most nine sheets and the printer at most ten. Both judges returned `not_observable` for a claim of at least twenty. Even the largest possible sum is nineteen. The check returned `contradicted`.

## Scope and reproduction

The [fixture commit](../trials/log-cases.jsonl) was frozen at `0586653` before scoring either model. There are twelve time and twelve quantity claims with four examples of each outcome in each group. Qwen4 helped brainstorm scenarios. The statements and labels were reviewed and rewritten for the format. A draft even reversed a timezone comparison. The final label key was kept separate from inference.

The [runner](../trials/log_trial.py) uses one assertion per request, the same JJM state rendering, the same plain assertion wording, no margin cutoff and no accepted-outcome list. Both judges received the record and claim only. The verifier used those same strings. The primary was `autotrust-jev:latest` through Ollama System One. The peer was the AnyJev permutation readout on the pinned Qwen3-4B checkpoint. See the [operator profile](../examples/jev/combined.json) for revisions. The combined policy ran live twice. All 24 rows matched across runs, including both margins. The other three rows above replay those same decisions with checks switched off.

These cases exercise a small grammar designed for this failure class. The checker and cases were developed together. Its agreement with all 24 labels is a regression test, with no estimate of accuracy or coverage on real prose. This is distinct from the [earlier 90-case comparison](PAIRED.md). Neither set justifies a general model ranking.

To score again, first follow the [two-profile setup](CHECKS.md). Use a fresh output filename. Running the report from saved scores needs neither model.

```sh
uv run --extra hf python trials/log_trial.py --profiles examples/jev/combined.json --out log-repeat.csv
uv run jjm report examples/log-comparison.csv --model "AutoTrust JEV" jev jev_gap --model "Qwen3-4B" plain plain_gap --check-answer verifier --check-context "In the original run, JJM used AutoTrust JEV as its primary backend and Qwen3-4B via AnyJev for a second opinion. The verifier checked event order and quantities using exact rules." --slice topic --title "24 synthetic log claims" --include-text
```
