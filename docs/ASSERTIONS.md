# When is a claim actually supported?

A score can hide the expensive mistake. If a system says a job is finished because it found a plan to do it, a user may never check the job. We counted unsupported endorsements as well as correct predictions.

## Opt in

On an `anyjev-hf` profile, set `"assertion_style": "plain"` and supply a declarative claim in the assertion criterion’s `question` field, for example `"The invitation had already gone out by noon."` Supply the records in state. Existing question-style integrations should stay on the default until tested. The [paired profiles](../trials/assertion-profile.json) show the only setting that changes besides the profile name.

The adapter asks whether the statement is true, false or impossible to tell from those records. It maps the three descriptions to the same supported, contradicted and not_observable IDs. Both context accounting and inference see the same rendering. The opt-in rendering participates in the effective configuration digest. The default profile generation and rendering are unchanged. The style affects assertions on this adapter only. Use required evidence checks independently of the model.

## What changed

We explored several phrasings on a separate development set. We picked one for this paired trial, then froze [24 fictional passages with three claims each](../trials/assertion-cases.json) before scoring. Some examples were drafted with a local model and edited for the intended labels. The passage comes first in each row, followed by a supported, contradicted and unresolved claim in that order. Each request sees just the passage and one claim. There is no retrieval, fine-tuning, evidence-selection step or human review in this score.

| Reference | Default correct | Plain correct |
| --- | ---: | ---: |
| Supported | 21 / 24 | 23 / 24 |
| Contradicted | 18 / 24 | 23 / 24 |
| Unresolved | 13 / 24 | 17 / 24 |
| Total | 52 / 72 | 63 / 72 |
| Incorrectly endorsed, lower is better | 9 / 48 | 5 / 48 |

The new wording repaired 13 predictions and broke two. It incorrectly endorsed one contradicted and four unresolved claims. Both styles used the same cached Qwen3-4B checkpoint and all three option rotations. [Raw choices and confusion matrices](../trials/assertion-results.jsonl) use the row and column order shown above.

**Answer-key caveat discovered after scoring.** Group 16 calls “The vase spent two full days in A” unresolved. A Monday placement and a Tuesday move suggest it is false if these are consecutive days. Both styles answered contradicted. We retained the original labels for audit. Excluding that entire three-claim scenario gives 50/69 and 61/69. The 72 claims share 24 passages and should not be treated as 72 independent observations.

**The failure to study next.** A corrected premiere schedule changes the time from 19:30 to 20:00. The plain profile backed the original time, rejected the corrected time and even endorsed that the lobby board had been replaced. A plausible answer can be worse than no answer. Test more corrections, partial records, plans and conflicting authorities, using independent labels and genuinely new scenarios. Keep the declarative style opt-in.

## Repeat the trial

Run from the repository root with the Qwen/Qwen3-4B revision in the profile already cached and a compatible CUDA device. Weight downloads are disabled. The measured setup used Python 3.11.5, Torch 2.14.0+cu130, Transformers 5.17.0, AnyJev 0.2.0 and bfloat16. Check your installed versions when comparing runs.

~~~sh
uv sync --locked --extra hf
uv run python -m trials.assertions trials/assertion-profile.json
~~~

The runner loads each real profile separately. This experiment compares two ways of asking the same underlying model. It offers no head-to-head result against a different model. No broader reliability, probability calibration or readiness for consequential actions follows from these numbers.
