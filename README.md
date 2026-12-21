<img width="254" alt="JJM" src="brand/jjm-wordmark.png#gh-light-mode-only">
<img width="254" alt="JJM" src="brand/jjm-wordmark-on-dark.png#gh-dark-mode-only">

# JJM — Just Judgment Machine

**Every model wants to answer your question. JJM helps you decide which model should.**

A small model can sort familiar work quickly. JJM asks a larger model when the first model is unsure. You choose when that happens, preview which records it would see and check the results on past decisions. Both models can run on hardware you control.

On [240 UCI news headlines](docs/NEWS.md), JJM took **45% less time** than asking the larger model every time and got **10 more right**. Median time fell from 68.9 to 37.7 seconds. Training the small model took 7 seconds once. The [small model alone](site/static/benchmarks/news-decisions.csv) was fastest, with 202 correct versus 216 for JJM choosing between them.

On [240 English Wikinews titles](docs/WIKINEWS.md), the same cutoff sent 163 to the larger model. JJM matched **216 labels versus 217** for the larger model with identical input in round one. Routing fixed three mistakes and introduced four. Both later rounds tied at 216. Median warm time fell from 77.6 to 27.4 seconds, though the gap narrowed to 5.1 seconds in the last round.

On [105 more Wikinews articles](docs/DESK.md), giving the larger model an excerpt raised its score from 89 to 93. Routing with excerpts matched 91 tags and saved 13 seconds. The two extra mistakes would take six minutes to fix at three minutes each. [Try different review and repair costs](site/static/desk-costs.html). Human times are scenarios.

In a [separate test of 163 stories](docs/EVIDENCE.md), choosing a passage only when the headline was uncertain matched 147 tags. Titles alone matched 145 and always sending the lead matched 142. The selector opened 114 stories. [Compare processing, review and correction time](site/static/evidence-costs.html).

The [verification study](docs/VERIFY.md) tested 198 more stories. The change predictor located all nine stories where a passage could change JEV’s answer. Accepting its choices fixed two mistakes and introduced three. The planned gain and review models took an estimated 77 seconds longer than titles with the previous review queue. [Explore review and repair costs](site/static/verify-costs.html).

In the [rule approval study](docs/RULES.md), JJM proposed eight exceptions per classifier. Four exploratory rules raised the small classifier from 301 to 328 matches on 391 stories. The stronger model’s own eight proposals would have cost it eleven matches. [Compare first-batch and reuse costs](site/static/rules-costs.html). No rules are active.

In [1,143 other UCI stories](docs/FEEDBACK.md), the router reached 90.93% after simulated checks. Reusing corrections with safeguards gave 90.88% and added 22 minutes. The same method helped JEV on its own. [Explore the six strategies over time](site/static/feedback-costs.html).

In a [June replay](docs/RECALL.md), asking about a rule only when a similar story arrived saved 11 minutes over immediate approval with identical outcomes. Using past corrections to flag individual cases saved an estimated 7.6 minutes over ordinary review, though checking the next closest scores saved 9.5 minutes. [Compare review strategies](site/static/recall-costs.html).

On [253 public service updates](docs/PUBLIC-INCIDENTS.md), JJM matched the larger model’s 244 correct answers in total with **77% fewer calls**. The two methods made different mistakes.

**Alpha · Apache 2.0.** [Project guide, studies and roadmap](docs/README.md) · [Routing guide](docs/ROUTING.md) · [Review queue](docs/REPLAY.md) · [Measured results](#real-model-results-so-far) · [Limits](#limits-of-the-numbers) · [Origin journal](ORIGIN-JOURNAL.md)

## Try intelligent routing

From this checkout with Python 3.10+ and uv, try eight fictional incident updates. No model server or GPU needed.

~~~sh
uv run --extra text python examples/routing/demo.py
~~~

The demo fits a temporary classifier, then runs `jjm route --preview`. In our run, three decisions stayed on the CPU, five would go to JEV and **zero** went out. One of the CPU’s two mistakes would still have slipped through. Try a different cutoff in the [step-by-step guide](docs/ROUTING.md).

* **Choose the policy.** With `--to jev --below 0.70`, a passing CPU score of 0.69 asks JEV. A score of 0.70 stays on the CPU. Tune this on held-out examples.
* **Keep requirements in force.** A missing record, failed evidence check or rejected judgment stops that path. Only use the final selection on a pass.
* **Measure the tradeoff.** Run a labeled batch to see referrals, calls, fixes, regressions and the lines still waiting for review. [See how the live comparison worked](docs/PUBLIC-INCIDENTS.md).

## One CSV to an interactive report

Run the [fictional bike-shop example](examples/bike-shop.csv).

~~~sh
uv run --extra text jjm report examples/bike-shop.csv --include-text
~~~

Open `examples/bike-shop.jjm.html`. Move the review slider, click a category and inspect the misses. Try **Widest gap first** to find errors that looked easy. An [offline example](site/static/bike-shop.html) is also included. Download the HTML to interact with it.

For your own UTF-8 CSV, use columns `message,label` and run `uv run --extra text jjm report tickets.csv`. Messages stay out of the HTML unless you explicitly include them. The report contains row-level results. Keep it private. [Column mapping, time and group splits, saved predictions, and exports](docs/REPORT.md).

## When should JJM call AutoTrust JEV?

[Inspect seven mistakes](site/static/log-checks.html). On a synthetic incident handoff, checking event times and counts flagged all seven wrong answers. Reviewing seven by score flagged three. Those checks work just as well if you implement them outside JJM.

[Try 253 public updates](site/static/log-checks.html#public). A small CPU classifier handled 195 decisions. JJM called JEV for the other 58. This matched **244 of 253** provider labels, the same count as calling JEV for every update. On 89 harder updates from different providers, CPU-first routing matched 54 labels versus 50 with JEV alone. [See the baselines and limits](docs/PUBLIC-INCIDENTS.md).

[Compare backend accuracy](site/static/log-checks.html#upgrade). Original JJM scored 62.5%, JJM with AutoTrust JEV scored 79.2% and standalone JEV scored 87.5% on 24 synthetic claims. [One input line changed two answers](docs/LOG-TRIAL.md).

## Compare models on the same cases

How many decisions did only one system get right? How many errors are left if a person can inspect just one in ten? [Open the offline comparison](site/static/judges.html) after downloading the HTML, or regenerate it from saved scores without loading any models.

~~~sh
uv run jjm report examples/paired.csv --model "JJM plain" plain plain_gap --model "AutoTrust JEV" jev jev_gap --model "JJM default" local local_gap --slice topic --title "90 synthetic claims" --include-text
~~~

[Standalone AutoTrust JEV got 88 of 90 right](docs/PAIRED.md), the JJM plain profile got 80 and the JJM default got 74. Try **Both wrong**, then check where each system ranked that case for review. [Use your own predictions](docs/REPORT.md#compare-models).

## Use AutoTrust JEV through JJM

If you already have the pinned model on a local Ollama server with System One support, try a dispatch record with two questions.

```sh
uv run jjm --profiles examples/jev/profile.json evaluate --request examples/jev/request.json
```

Nineteen crates fall short of the required twenty. See why the threshold gets held while the cargo type passes in [the AutoTrust guide](docs/AUTOTRUST.md). The operator file controls where records go.

### Check whether a draft cites the current sources

A newsroom draft can quote the wrong revision perfectly. The [offline example](examples/evidence/README.md) separates plans from observations, finds the correction independently of the draft and checks which sources the writer actually cited.

### Catch a shared mistake

In the [second-opinion experiment](docs/LOG-TRIAL.md#what-did-the-extra-review-buy), two judges missed that counts capped at nine and ten cannot sum to twenty. The local rule caught that mistake. The [interactive report](site/static/log-checks.html#upgrade) also lets you simulate review with the original and upgraded configurations.

Add `--verify-facts` for controlled time and quantity logs, or `--check-with plain` for a second opinion using a configured profile. [See the exact rules and examples](docs/CHECKS.md).

## Try a fitted judgment

**Task:** assign “The settings screen closes itself as soon as it opens” to `billing` or `technical`, the two teams defined in the request.

This exercises `jjm fit` without the Banking77 download or any private export. Eight invented tickets, two teams. The first run downloads `Qwen/Qwen3-Embedding-0.6B` (the profile sets `allow_download: true`) and fits on CPU. Heads and the feature cache go under `runs/try/`, which git ignores. Eight rows show the command. They are not a benchmark.

```bash
uv sync --extra hf
uv run jjm --profiles examples/try/profile.json fit \
    --profile try-embed --criterion examples/try/team.criterion.json \
    --examples examples/try/examples.jsonl --promote
uv run jjm --profiles examples/try/profile.json evaluate --request examples/try/request.json
```

The envelope stays `fitted_unvalidated` until `jjm accept --scope`. A request that requires `accepted_in_scope` abstains until that scope is accepted. Acceptance records the held-out report. The weights stay `normalized_readout`.

Inspect the selected team, both weights, provenance, and acceptance in the returned envelope. With a backend evaluated for your task, application policy can route an accepted result or send it for review. The tutorial demonstrates those fields; it does not establish that a model trained on eight tickets is ready to route customer messages.

## What you might hand it

- A support note, to sort into the teams you already use.
- A receipt, a log, or a short passage, to see whether it settles the question.
- An application or a review, to place into the ratings you defined, once you have labelled a few.
- A tool result or a document snippet, to return as one of the answers you allowed.

## What it does

Your application sends a JSON request with a state snapshot and explicit criteria. JJM returns a JSON envelope. For each criterion, the envelope reports:

- A weight over every allowed outcome.
- What produced it: method, model, runtime, and digests of the inputs.
- Whether it meets your declared requirements (`pass`, `hold`, or `reject`), with a reason for each failed check.

JJM does not write prose on the decision path and never takes an action. The request names the allowed options, so the reply is this envelope rather than text you then parse. A `pass` means "meets the requirements you declared." It does not mean the answer is true, and it does not authorize anything.

Criteria in v1:

- `choice`: two to 26 caller-defined options.
- `assertion`: three fixed outcomes. `supported` and `contradicted` mean the supplied evidence settles the question one way or the other. `not_observable` means it does not settle it.

Weights are labeled `normalized_readout`: normalized model output, not calibrated probabilities. Accepting a held-out report does not change that label. A request that requires assessed probability calibration abstains, because JJM does not measure that yet.

## Which tickets need human review?

On one [eight-team routing test](docs/REPLAY.md#the-banking77-run), the CPU model made 130 mistakes in 3,080 tickets. **The first 308 tickets in review order contained 92 of the mistakes.** A random 308 would contain 13 on average. The remaining 38 errors are why the test includes the cost of letting a decision through.

## Separate routing benchmark

[Local text routing with JJM, Laya, and TF-IDF](https://jjm.dev/routing-benchmark)
([report source](site/pages/routing-benchmark.md)). On the full eight-team Banking77
test: Qwen + fitted head through JJM **96.69%**, TF-IDF **95.65%**, and pretrained
Laya **55.32%**. The first two used task labels; Laya did not. The report includes
timing boundaries, pinned evidence, limitations, and the new CPU backend.

## Try TF-IDF on CPU

For fixed text categories with labeled examples, JJM also has an optional
TF-IDF + logistic regression backend. It needs no GPU or language-model download:

~~~bash
uv sync --extra text
uv run jjm --profiles examples/tfidf/profile.json fit --profile route-text --criterion examples/tfidf/criterion.json --examples examples/tfidf/examples.jsonl --promote
uv run jjm --profiles examples/tfidf/profile.json evaluate --request examples/tfidf/request.json
~~~

The same promotion, scope acceptance, and calibration checks apply. This first
version supports choice criteria; it learns your categories from examples and
does not interpret new rubrics zero-shot. See the [TF-IDF guide](examples/tfidf/README.md)
for configuration, data requirements, limitations, and measured contract latency.

## Contract check (no model)

### Synthetic response and application decision

**Input:** “I was charged twice for the same subscription.” Your application allows `billing`, `technical`, or `other` and requires a top weight of at least 0.5.

The documented no-model example returns this shortened response:

```json
{
  "prediction": {
    "weights": { "billing": 0.892, "technical": 0.005, "other": 0.103 },
    "selected": "billing"
  },
  "acceptance": { "status": "pass" },
  "provenance": { "method": "mock:normalized", "model": { "id": "jjm/synthetic-no-model" } }
}
```

**Application decision:** hold this response. The provenance says synthetic; its weights come from a hash, even though the threshold passed. With an evaluated fitted backend, your code can route a passing result, send `hold` to review, and refuse `reject` according to your policy.

Your application gets explicit fields instead of parsing an open-ended paragraph. This is a contract demonstration with rounded weights, not a classifier result or calibrated probabilities. [Try a fitted judgment](#try-a-fitted-judgment) for a model-backed run.

Needs Python 3.10+ and [uv](https://docs.astral.sh/uv/). The fitted commands above need the same, plus the `hf` extra.

```bash
uv sync
uv run jjm evaluate --request examples/route-ticket.json
uv run jjm evaluate --request examples/export-completed.json
uv run pytest
```

The `synthetic` profile is a contract demonstration. Its weights are a hash of the input, so they carry no meaning. On the current build the first example selects `billing` at about 0.892 and the check passes the requested 0.5. That pass is the hash clearing a threshold, not a judgment that the ticket is billing. In the second example the required `export-receipt` evidence is missing, so the criterion abstains before any evaluation runs.

The request, shortened:

```json
{
  "state": {
    "content": {
      "ticket": "I was charged twice for the same subscription."
    }
  },
  "criteria": [{
    "id": "route-ticket",
    "kind": "choice",
    "question": "Which team should own this ticket?",
    "options": [
      { "id": "billing" },
      { "id": "technical" },
      { "id": "other" }
    ]
  }],
  "requirements": { "min_top_mass": 0.5 }
}
```

The return, shortened and rounded. The command prints the full envelope, including digests and checks.

```json
{
  "results": [{
    "criterion_id": "route-ticket",
    "prediction": {
      "weights": { "billing": 0.892, "technical": 0.005, "other": 0.103 },
      "semantics": "normalized_readout",
      "selected": "billing"
    },
    "acceptance": { "status": "pass" },
    "provenance": {
      "method": "mock:normalized",
      "model": { "id": "jjm/synthetic-no-model" }
    }
  }]
}
```

Requests can also come on stdin: `uv run jjm evaluate < request.json`.

## Limits of the numbers

- The eight-ticket walkthrough has been run on the author's machine. It downloads one small encoder and fits those eight rows.
- Routing was measured on Banking77, eight teams, human labels, on one laptop GPU. The fitted head used the training labels. In the earlier trial it matched a plain classifier on the same embeddings and was about 2 points ahead of TF-IDF. In the newer pinned Laya comparison, the full-test lead over TF-IDF was 1.04 points. About 64 labels per team is where it lines up with Nimble, which had seen no labels.
- Fit rank was measured on one candidate. Agreement with the teacher is not correctness, and it moved with how the job was written.

## Exit codes

| Code | Meaning |
| ---- | ------- |
| 0 | Read `acceptance` on evaluations or `status` on routes. Holds also return 0. |
| 2 | Invalid request or configuration. stdout has `{"error": {...}}` naming the field. |
| 3 | Execution failure or a rejection from `route` (including any rejected batch row). |

## Local model route

Real profiles come from an operator file, not from the request. See `examples/jjm-profiles.example.json`. Pass it with `--profiles` or `JJM_PROFILES`. The route needs the `hf` extra (torch and transformers). On Windows and Linux, uv installs torch from PyTorch's CUDA 13.0 index (`pyproject.toml`), because PyPI's Windows wheels are CPU-only. Downloads are off unless the profile sets `allow_download: true`.

A profile may set `"shared_prefix": "off"`. That scores each rotation as a full prompt instead of sharing one prefix cache across all K rotations. The weights are the same, but it needs far less GPU memory on long prompts. The setting is part of the profile's identity and the effective config digest.

A request names its `profile_id`, and the CLI refuses a `--profile` that differs from it rather than switching profiles quietly.

```bash
uv sync --extra hf
uv run jjm --profiles my-profiles.json doctor
uv run jjm --profiles my-profiles.json evaluate --request request.json
```

This route uses AnyJev's L0 readout with permutation only: the options are shown in every rotation, and the letter-token probabilities are averaged in log space. There is no prior correction. See `UPSTREAM.md` for the pinned AnyJev release and every setting JJM fixes.

## Fitted-head route

When you have labelled examples for a criterion, a `fitted-head` profile is much faster and, on the tasks tried so far, more accurate. A frozen encoder reads the state once, and a small head fitted on your examples turns that into weights. The encoder can be any Hugging Face checkpoint or Ollama embedding model; nothing is hard-coded.

```bash
uv run jjm models                       # what is installed locally, with suggested roles
uv run jjm --profiles p.json fit --profile route-embed --criterion c.json --examples ex.jsonl --promote
uv run jjm --profiles p.json accept --profile route-embed --criterion c.json --scope my-app
uv run jjm --profiles p.json heads --profile route-embed
uv run jjm --profiles p.json evaluate-batch --requests requests.jsonl
```

- `--examples` is JSONL of `{"state": {...}, "label": "<outcome id>"}`. Or pass `--teacher <id>` to have a teacher model label the states instead, and the artifact records that the labels came from it.
- A head is bound to the exact criterion digest, encoder identity, and head method. Fitting the same examples again returns the stored head. A head serves only after `--promote`; otherwise the criterion abstains with `ARTIFACT_MISMATCH`.
- Results report `validation.status: fitted_unvalidated` until you accept the held-out report. Fitting holds out about 20% of each outcome, scores it, and leaves those rows out of the penalty choice and the fit. `jjm accept --scope <scope_id>` records that the report applies to that scope. A request that sets `validation` to `accepted_in_scope` passes when its `scope_id` matches, and abstains otherwise. The weights stay `normalized_readout`. `probability_calibration` stays `not_assessed`. A weight of 0.95 is not a measurement that the outcome occurs about 95% of the time. Asking for `assessed_in_scope` abstains until a calibrator and its reliability report exist.
- Teachers are listed under `teachers` in the profiles file: a local Ollama model, or any provider [LiteLLM](https://docs.litellm.ai/) supports (`uv sync --extra providers`). Teachers label examples. They never run inside `evaluate`.
- Speed settings live in the profile and its identity: `batch_size`, `max_tokens`, `layer` (early exit, as a layer count or depth fraction), `prefix_reuse`, and a feature `cache` directory.

See `examples/jjm-profiles.routing.example.json`.

## Real-model results so far

These were run with Qwen3-1.7B at revision `70d244cc`, in bfloat16 on a 12 GB RTX 4000 Ada laptop GPU with CUDA 13.0.

- **Route example:** the billing ticket selects `billing` at 0.944 and passes. The model's raw pick changed with option order (`order_flip_raw` 1.0), which is the bias the rotations average out. The first run picked `other` with near-certainty. That traced to an explicit "(no evidence items supplied)" line, and the compiler (`jjm-compile-2`) now leaves the evidence section out when there is none.
- **Fit rank on 70 local Exec Foundry jobs:** every job was evaluated. Model load took 16 s, the warm median was 1.8 s per job (p95 4.3 s), prompts ran about 3,200 tokens, and repeats were identical. The model answered "Strong Fit" for all 70, and its expected rank did not track the board rank (weighted kappa 0). A 1.7B model is too small for this judgment.
- **Fit rank on 253 production jobs, against Sonnet 4.6:** the ranks JJM picks do not beat always answering "Strong" (56% exact).
  - Qwen3-4B's weights still order jobs the way Sonnet does (rank correlation 0.43, AUC 0.76 for top-two versus the rest), on a scale compressed toward Perfect.
  - Latency was 5.0 s per job for Qwen3-4B and 0.72 s for Qwen3-1.7B. Sonnet's measured median is 5.1 s, at about $0.012 per call.
  - With the model held fixed, JJM's readout beat letting Qwen3-4B write the rank from Sonnet's own prompt. Within one rank was 89% against 69%, weighted kappa 0.19 against 0.10, and rank correlation 0.38 against 0.14.
  - One forward pass is much faster and, zero-shot, orders jobs about as well. A 0.6B reranker's yes/no probability has rank correlation 0.43 with Sonnet at 186 ms, against the 4B readout's 0.43 at 5 s. A small head trained on Sonnet's ranks (cross-validated) reaches weighted kappa 0.45 at that same 186 ms. That head is distillation, not an independent judge.
  - Details are in `trials/fit_rank/README.md`.
- **Banking77 routing, eight teams, against human labels** (`trials/routing/README.md`), on one laptop GPU:

  | | Right | Time per note |
  | --- | --- | --- |
  | Fitted head | 97.1% of 3,080 | about 5 ms in bulk |
  | Nimble, a 9B decision model | 91.6% of 3,080 | 694 ms |
  | qwen3.5:9b, asked to pick | 88% of 400 | 390 ms |

  Banking77 here is 77 intents mapped to eight teams. The head had seen the human training labels. Nimble and the chat model had seen none. About 64 labelled messages per team, 512 in all, is where the embedding head matches Nimble's 92.5% on the 400-message subset. The 97.1% is the earlier fit on the full test set. A refit scored 96.8%. In bulk that run was a few milliseconds per note, about 5 ms. Through the full contract, a batch of 400 took about 11 ms each, and one request at a time with nothing cached took 97 ms median on 100 requests. The other times in the table are medians. The AnyJev readout on Qwen3-1.7B got 75% of that 400.

  On the same labels, a logistic regression on the same embeddings scored 97.2% of the 3,080, and a word-and-bigram TF-IDF classifier scored 94.9%. The tenth of a point is not a ranking. TF-IDF never calls the encoder.

  A cutoff was chosen on 616 of the test messages and scored on the 2,464 held aside from that choice. At a top weight of 0.91 the head handled 2,259 of those 2,464. 19 of the 2,259 were wrong, 0.84%. A 95% Wilson interval for that rate is about 0.54% to 1.31%. That is an observation on this slice, not a guarantee of staying under 1%. A cutoff chosen for 2% error did not hold there: 2.8% of the handled messages were wrong.

  Fit rank, on one candidate, is a different task: agreement with the teacher is not correctness. The comparison is in `docs/EXPERIMENT_LOG.md`.

## Layout

- `src/jjm/`: contract, compiler, adapters, engine, CLI.
- `specs/jjm-spec-pack/`: the design spec and the canonical schemas.
- `docs/PHASE_1_BRIEF.md`: what v1 is and is not.
- `UPSTREAM.md`: the AnyJev pin, tests run, and reconciliation.
- `trials/fit_rank/`: the Exec Foundry fit-rank shadow trial.
- `trials/routing/`: the Banking77 routing benchmark (data not included; CC-BY-4.0, PolyAI).

## Credits

JJM depends on [AnyJev](https://github.com/nokia-applied-research/AnyJev), Apache-2.0, by Jiamu Zhang, Tianze Yang, Yucheng Shi, and Liang Wu. JJM is not affiliated with TypeSafe AI or Jev. See `NOTICE`.

License: Apache-2.0.
