# When two judges agree on a mistake

A press logged at most nine sheets. A printer logged at most ten. Could their combined count be at least twenty?

In a live test, AutoTrust JEV and a Qwen3-4B readout both selected `not_observable`. We do lack the exact counts. But the upper bounds add to nineteen, so the claim is **contradicted**. JJM preserved both answers and held the result with `FACT_DISAGREEMENT`.

## Could both judges have missed the correction?

A draft says a ferry briefing is in Elm Hall. The old bulletin says so too. The newsroom later issued a correction. If the draft supplies only the first bulletin, a second model can endorse the same outdated room.

[Run the offline newsroom example](../examples/evidence/README.md) to see the application hold two drafts even though their synthetic JJM checks pass. The application owns three checks.

1. **Select the records.** Resolve the subject and permitted scope first. Read an independent index of required source revisions. Locate the current versions, then order observations by event time. A new plan cannot supersede an observed result.
2. **Check coverage.** Supply the selected sources to JJM and require their IDs. Separately check which revisions the draft actually cites. A source in the model input can still be missing from the answer.
3. **Decide what can be shown.** Stop if a correction is missing or current accounts conflict. Resolve exact facts directly from trusted records. Recheck the index if the records may have changed while the answer was being prepared.

`max_state_age_seconds` limits the age of the supplied snapshot. A freshly assembled snapshot can still contain stale records. JJM cannot discover an omitted correction from the text it receives.

## Try it

Use the [AutoTrust setup](AUTOTRUST.md). For an initial run you only need the JEV server. This adds an exact local check to the dispatch example.

```sh
uv run jjm --profiles examples/jev/profile.json evaluate --request examples/jev/request.json --verify-facts
```

For a second opinion, the [combined profile](../examples/jev/combined.json) also expects a cached Qwen3-4B revision, the HF extra and a compatible CUDA device. Choose profiles appropriate for your machine. The second profile sees the same state, evidence and criterion, without the first prediction. Confirm that **both** destinations may receive that data.

```sh
uv run --extra hf jjm --profiles examples/jev/combined.json evaluate --request examples/jev/request.json --check-with plain --verify-facts
```

Both options also work on `evaluate-batch`, `replay` and `queue`. In Python use `evaluate(request, profiles, check_with="plain", verify_facts=True)` on a request loaded with `load_request`. The switches are supplied by the operator. Existing requests work unchanged.

## What the caller gets

Read `results[i].acceptance` first. Then inspect `provenance.diagnostics.second_opinion` and `fact_check`. The primary prediction, model identity and weights remain intact. The policy digest includes the configured peer generation and rule version when requested. The second opinion carries its own readout, method, runtime and gate diagnostics. Total elapsed time includes the extra work.

| Reason | Meaning |
| --- | --- |
| `MODEL_DISAGREEMENT` | The two selected outcomes differ. |
| `SECOND_OPINION_HELD` | The other result was held, unavailable, late, abstained or rejected. Inspect its reasons. |
| `FACT_DISAGREEMENT` | The exact log check reached a different verdict. |
| `FACT_CHECK_UNAVAILABLE` | The assertion or record is outside the grammar, inconsistent or malformed. |

These checks can only add holds. A failed preflight or primary error skips that criterion's second opinion. A peer must be a separate real profile and must meet the original requirements under the same evaluation deadline. Allow both methods if specifying an allowlist. Profiles pointing to identical model settings are refused. Different configurations can still make correlated errors. An agreement does not prove correctness.

### Log format v1

Use this option only for applications that can emit controlled English. It consumes the whole string in `state.content` and the assertion's `question`. It skips choice questions. It holds unsupported assertions, mixed log types, extra evidence items and unparsed text. No second model is needed. There is no general extraction from prose.

- Use a period after every sentence. Separate sentences with whitespace. Names have one to five space-separated tokens, each starting with an ASCII capital letter followed by up to 31 letters, digits, underscores or hyphens. Names and units are case-sensitive.
- **Time** uses `Pickup occurred before Closing.`, `Intake occurred after Arrival.` or `Scan occurred at 2026-04-02T00:01:00+02:00.` in either the record or the claim. Timestamps denote exact instants with seconds, an optional fraction of up to six digits, and Z or a known numeric offset. Equal instants are simultaneous. Strict order propagates across chains and exact instants. Cycles are invalid. Two events before the same deadline have no established relative order.
- **Quantity** uses `Dock logged 7 crates.`, `Dock logged at least 7 crates.` or `Dock logged at most 9 crates.` Multiple statements for one name constrain the same reading. Distinct names can be added in a claim such as `Dock and Wharf together logged exactly 12 crates.` Claims also allow `more than` and `less than`. Numbers are signed decimals with up to 16 whole and nine fractional digits. Bounds are inclusive. No implicit zero floor or unit conversion applies.
- A valid record can leave the answer `not_observable`, including missing events, incomparable units or overlapping bounds. Use `accept_outcomes` if your workflow requires a conclusive answer. Records are limited to 64 statements and 16,384 characters.
