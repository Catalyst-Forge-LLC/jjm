# Intelligent routing

Which cases deserve a larger model? Give JJM a small classifier, a second profile and a cutoff. It checks each decision, invokes the second model only for eligible low scores and returns a record of what happened. Preview the policy before sending any cases to the second profile.

The **small model** in the examples is a text classifier that learns from labeled decisions. The **larger model** is AutoTrust JEV. Both run locally in our tests. The profile name `cpu` identifies this particular classifier. Processor choice, model size and where you host the model are separate decisions. See the [timed headline comparison](../site/pages/news.md) for the actual setup.

[Run the demo](#run-the-demo) · [Measure a batch](#measure-a-batch) · [Python](#python) · [Read a decision](#read-a-decision) · [Public study](PUBLIC-INCIDENTS.md)

## Run the demo

From a checkout with Python 3.10+ and uv, run the following command. The first run may install dependencies. The example uses local CPU inference and needs no model download or running server.

~~~sh
uv run --extra text python examples/routing/demo.py
~~~

The [demo](../examples/routing/demo.py) uses 20 fictional incident bulletins to train and validate a temporary classifier, then previews eight more. What matters is which mistakes the small model keeps. In our run at 0.40 the preview returned the following counts.

| Field in `summary` | Value | Meaning |
| --- | ---: | --- |
| `paths.primary` | 3 | The small model handled three decisions. |
| `paths.preview` | 5 | Five records would go to JEV. |
| `secondary_calls` | 0 | Preview never started JEV. |
| `primary_errors` | 2 | The small model made two mistakes. |
| `primary_errors_referred` | 1 | Only one of those mistakes would reach JEV. |
| `errors` | 1 | One mistake remained among the three final selections. |

Only a live run can tell you which answers the next model would change. These eight fictional cases teach the workflow. They are too few to set a production cutoff.

## Measure a batch

To keep a classifier between calls, fit and promote the demo head once. The [operator profiles](../examples/routing/profiles.json) use a dedicated `runs/routing-demo/heads` directory. Promotion changes the active demo head there.

~~~sh
uv run --extra text jjm --profiles examples/routing/profiles.json fit --profile cpu --criterion examples/routing/criterion.json --examples examples/routing/train.jsonl --label-source synthetic --promote
~~~

Preview the [eight labeled cases](../examples/routing/test.jsonl). Change `--below` to 0.50 and compare the number referred and the mistakes left behind.

~~~sh
uv run --extra text jjm --profiles examples/routing/profiles.json route --request examples/routing/request.json --to jev --below 0.40 --examples examples/routing/test.jsonl --labeled --preview
~~~

For your own data, start with one [criterion](../examples/routing/criterion.json) in a [request](../examples/routing/request.json). Fit on earlier labels using the same criterion. Keep training, threshold selection and final testing separate. Each nonblank JSONL line replaces the entire state and must include its own content and observation time.

~~~json
{"state":{"content":"We are watching error rates after the fix.","observed_at":"2026-12-01T12:00:00Z"},"label":"monitoring"}
~~~

Supply each row’s own evidence if required. Without explicit values, the row gets an ID from the line number, revision `1` and empty evidence. JJM validates the input set before inference. With `--labeled`, every label must name an allowed outcome. Labels stay out of both model requests. Drop that flag for incoming work. Keep labels out of the text itself.

The batch returns `jjm.route-batch.v1`. Use `--summary` to omit individual rows. Counts, held and rejected line numbers and profile identifiers remain. The compact rows omit state text but can contain sensitive labels and selections. Store results accordingly.

* `paths` counts routing choices. `gates` counts final passes, holds and rejections. `held` and `rejected` are one-based input line numbers including blank lines in the numbering.
* `secondary_calls` counts adapter calls reported by the destination. For JEV these are inference calls, excluding model tag checks. A referral can fail before inference. An unknown count remains null.
* On labeled input, `primary_scored` counts primary passes, including would-be referrals. Compare `primary_errors_referred` with `primary_errors` to measure how well the cutoff finds mistakes.
* `correct`, `errors` and `accuracy` cover **final passes only**. Accuracy is null when nothing passes. Report coverage (`gates.pass / total`) alongside accuracy. A preview with many holds can make accuracy look high.
* `fixes` and `regressions` compare the final selection to the **primary** on completed passes. For a comparison to direct JEV, run JEV independently on the same cases. The [public study](PUBLIC-INCIDENTS.md) includes both baselines.

## Go live

Choose two distinct real profiles in an operator-controlled file. Restrict the primary with `--profile cpu` when reading a request supplied by someone else. The request names the first profile and the operator chooses the second with `--to`. The demo pins [AutoTrust JEV](AUTOTRUST.md) on loopback. Check the server, model digest, allowed methods and permission to send the complete rendered state, evidence and question before enabling it. Preview runs the primary normally, which can itself be a network profile.

Remove `--preview` to enable referrals. Omit `--examples` to get the full receipt for one decision. After the demo fit, this live example can contact your configured JEV endpoint.

~~~sh
uv run --extra text jjm --profiles examples/routing/profiles.json route --request examples/routing/request.json --profile cpu --to jev --below 0.40
~~~

Pass `-` for either the request or the batch to read that input from stdin. JSON goes to stdout and a short progress summary to stderr. Exit 0 includes holds, 2 indicates an invalid request or configuration and 3 indicates an execution failure or a rejected row. Inspect the receipt even when the process succeeds.

## Python

After the persistent demo fit, run this from the repository root in the text environment. Use `load_request` before calling either function.

~~~python
from pathlib import Path
from jjm.contract import load_request
from jjm.profiles import load_profiles
from jjm.routing import route, route_batch

root = Path("examples/routing")
profiles = load_profiles(str(root / "profiles.json"))
request = load_request((root / "request.json").read_bytes())
policy = dict(to="jev", below=0.40, preview=True)

result = route(request, profiles, **policy)
if result["status"] == "pass":
    print(result["selected"])
else:
    print(result["path"], result["reason_codes"])

with (root / "test.jsonl").open("rb") as lines:
    batch = route_batch(request, lines, profiles, labeled=True, **policy)
print(batch["summary"])
~~~

## Read a decision

A single `jjm.route.v1` receipt carries `policy`, `primary_score`, `path`, `status`, `reason_codes`, `selected`, `secondary_calls`, elapsed time and both evaluation envelopes. The secondary envelope is null if skipped. **Consume only the top-level selection when status is pass.** A pass means the checks succeeded. The caller decides whether to act and must recheck current state.

| Path | What happened | Final result |
| --- | --- | --- |
| `blocked` | Primary held or rejected the case | Keep the failure and stop. |
| `primary` | Primary passed at or above the cutoff | Keep the first selection. |
| `preview` | Primary passed below the cutoff in preview | Hold with `ROUTE_PREVIEW` and leave selection null. |
| `secondary` | Primary passed below the cutoff live | Use the destination’s result. Withhold selection on hold or rejection. |

The score is the largest normalized weight. The cutoff is in [0, 1] and the comparison is strict. At 0.70, a score of 0.70 stays with the primary. A score of 0.69 can go to the secondary. These weights have no probability calibration guarantee.

**Requirements take precedence.** `min_top_mass` is an acceptance floor at both stages. If it is 0.70, a score of 0.69 stops before referral. For a pure routing cutoff, leave that floor unset and specify `--below`. Preserve the floors your application requires. Missing evidence, stale data, disallowed outcomes, failed checks and backend failures never trigger a retry through the other profile.

The destination sees the original inputs without the primary answer. Both stages share the request timeout for that row. A hold or rejection at the destination leaves `selected` null even if the primary passed. Add `--verify-facts` for supported assertion checks at both stages. Use [`evaluate --check-with`](CHECKS.md) when you want agreement checks on every eligible answer or [`queue`](REPLAY.md) to prioritize human review.

With an Ollama embedding profile, the initial tag and version checks and each embedding call use the remaining time. The socket timeout limits individual blocking operations. A late reply can still take longer to return, in which case JJM discards it. A timeout rejects that item with `BACKEND_TIMEOUT`. A connection failure rejects it with `BACKEND_UNAVAILABLE`. Neither triggers a referral. Batch evaluation sends eligible states individually so each keeps its own deadline and evidence checks. Training can still send batches.

The `route_digest` identifies the routing policy, mode, criterion, checks and profile configuration. Keep the model and artifact provenance too. A batch checks for changes in policy and observed model identities and stops on a mismatch. A preview cannot verify the live destination. For an Ollama embedding primary, the route digest binds the configured encoder, adapter version and rendering even if setup fails. A failed lookup leaves the resolved revision unknown. The embedding profile checks the tag when first opened and reuses the initialized encoder.

If AutoTrust reports a missing or changed model tag at either stage, JJM withholds that row from the affected endpoint and stops before the next row. The CLI exits with code 3 and reports `MODEL_IDENTITY_UNKNOWN`, the stage and the input line number. It returns no partial batch. Earlier rows may already have reached the endpoint. Check the pinned revision before rerunning. A preflight hold for `require_verified_model_revision` still appears in the batch and does not send the row.

## Choose the cutoff with evidence

On [253 public incident updates](PUBLIC-INCIDENTS.md), 0.70 matched 244 provider labels with 58 JEV calls. Direct JEV matched 244 with 253 calls. The two methods made different mistakes. On 89 harder updates the same policy matched 54 with 58 calls, versus 50 with 89 direct calls. Most of the first sample came from one provider. These measurements count calls. Measure time, resource use and error costs on your own workload.

Decide how many missed cases you can tolerate. Compare CPU alone, direct JEV and several cutoffs on held-out labels. Review wrong high scores, regressions and incomplete decisions separately. Freeze the policy and evaluate on fresh cases from different times or sources before adopting it. If a reliable rule already solves the task, include it in the comparison.
