---
title: "Every model wants to answer your question. JJM helps you decide which model should."
description: "Use a small model for everyday decisions. Bring in a larger one when needed. See how much time you save and which answers change."
order: 1
---

<section class="opening" aria-label="Just Judgment Machine">
<svg viewBox="0 0 154 41" aria-hidden="true"><g fill="#101010"><path d="M9 0H30V7H9Z M20 11H30V41H0V33H20Z"></path><path d="M56 0H77V7H56Z M67 11H77V41H47V33H67Z"></path><path d="M94 0H106L124 23L142 0H154V41H143V17L127 37H121L105 17V41H94Z"></path></g></svg>
<div class="cols">
<div class="copy">
<h1>Every model wants to answer your question. JJM helps you decide which model should.</h1>
<p class="lede">Imagine sorting a thousand support tickets. A small model handles the familiar ones. When it’s unsure, JJM asks a larger model you choose.</p>
<div class="cta-row"><a class="cta" href="/routing">See how it works</a><a href="/bike-shop.html">Try a sample report</a></div>
</div>
<div class="proof-card">
<fieldset><legend>Compare real results</legend>
<input type="radio" name="proof" id="proof-news" checked><label for="proof-news">News headlines</label>
<input type="radio" name="proof" id="proof-service"><label for="proof-service">Service updates</label>
<div class="proof-panels" aria-live="polite" aria-atomic="true">
<div class="proof-panel proof-news">
<p class="proof-title">45% less time</p>
<p class="proof-text">On 240 UCI headlines, JJM finished 31 seconds faster than the larger model alone and got 10 more right.</p>
<div class="proof-grid">
<span class="column">Approach</span><span class="column number">Time</span><span class="column number">Correct</span>
<span class="measure">Larger model</span><span class="measure number">68.9s</span><span class="measure number">206</span>
<span class="track" aria-hidden="true" style="--pct:100.00%;--fill:#ad542b"></span>
<span class="measure chosen">JJM chooses</span><span class="measure chosen number">37.7s</span><span class="measure chosen number">216</span>
<span class="track jjm" aria-hidden="true" style="--pct:54.76%;--fill:#176e61"></span>
<span class="measure">Small model</span><span class="measure number">0.56s</span><span class="measure number">202</span>
<span class="track" aria-hidden="true" style="--pct:0.81%;--fill:#817568"></span>
</div>
<p class="proof-foot">Median of three runs after a 7-second fit. On Wikinews, JJM trailed by one in the first round. <a href="/news">Compare both studies</a></p>
</div>
<div class="proof-panel proof-service">
<p class="proof-title">77% fewer calls</p>
<p class="proof-text">Which stage has a service issue reached? JJM matched the larger model’s score on 253 updates while asking it for help just 58 times.</p>
<div class="proof-grid">
<span class="column">Approach</span><span class="column number">Calls</span><span class="column number">Correct</span>
<span class="measure">Larger model</span><span class="measure number">253</span><span class="measure number">244</span>
<span class="track" aria-hidden="true" style="--pct:100.00%;--fill:#ad542b"></span>
<span class="measure chosen">JJM chooses</span><span class="measure chosen number">58</span><span class="measure chosen number">244</span>
<span class="track jjm" aria-hidden="true" style="--pct:22.92%;--fill:#176e61"></span>
<span class="measure">Small model</span><span class="measure number">0</span><span class="measure number">224</span>
<span class="track" aria-hidden="true" style="--pct:0.00%;--fill:#817568"></span>
</div>
<p class="proof-foot">Calls count how often the larger model ran. JJM fixed two mistakes and made two new ones. <a href="/log-checks.html#public">See the incident study</a></p>
</div>
</div>
</fieldset>
</div>
</div>
</section>

<ul class="benefits">
<li>Spend less time waiting on routine decisions.</li>
<li>Preview what the larger model would see.</li>
<li>See which mistakes JJM catches on your past work.</li>
<li>Keep your records on machines you control.</li>
</ul>

## What would you like to try?

<details class="deep-dive" id="your-data">
<summary>Test JJM on your own decisions</summary>

## Try your own CSV

Start with messages you’ve already sorted. Each row needs the original message and the category you gave it. JJM learns from some of those examples and checks its answers on the rest. Use the report to see which decisions are worth a closer look.

From the [JJM repository](https://github.com/Catalyst-Forge-LLC/jjm) with Python 3.10+ and uv, use a UTF-8 CSV with columns `message,label`.

~~~sh
uv run --extra text jjm report tickets.csv
~~~

Open `tickets.jjm.html` beside your CSV. The report works offline and omits the messages by default. It includes row numbers, labels and predictions, so keep it private. [Audit saved predictions](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/REPORT.md#compare-models) or [open the sample report](/bike-shop.html) built from 192 fictional bike-shop messages.

## Preview a route

To see which cases would reach another model, try eight fictional service updates. This demo starts a temporary small model and never contacts the larger one.

~~~sh
uv run --extra text python examples/routing/demo.py
~~~

[Set up your own route](/routing) · [Read the full guide](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/ROUTING.md)

</details>

<details class="deep-dive" id="service-results">
<summary>Compare two models on real service updates</summary>

## When should JJM call AutoTrust JEV?

The job was to identify the stage of a service issue. Was the team investigating, working on a known cause, monitoring a fix or reporting a resolution? The small model learned from earlier updates. The larger model was AutoTrust JEV. Choose when JJM should ask JEV. A higher cutoff means it gets more work. Only the 0.90 setting is simulated.

<div class="value-proof routing-card">
<fieldset class="route-set"><legend>Public incident updates</legend>
<input type="radio" name="sample" id="sample-main" checked><label for="sample-main">253 updates</label>
<input type="radio" name="sample" id="sample-hard"><label for="sample-hard">89 harder cases</label>
</fieldset>
<fieldset class="route-modes"><legend>When should the larger model step in?</legend>
<input type="radio" name="cutoff" id="mode-cpu"><label for="mode-cpu">Small only</label>
<input type="radio" name="cutoff" id="mode-70" checked><label for="mode-70">Below 0.70</label>
<input type="radio" name="cutoff" id="mode-90"><label for="mode-90">Below 0.90</label>
<input type="radio" name="cutoff" id="mode-jev"><label for="mode-jev">Larger only</label>
</fieldset>
<div class="route-results" aria-live="polite" aria-atomic="true">
<div class="route-result result-main-cpu" data-total="253" data-calls="0" data-correct="224">
<div class="call-stats"><div><b>0</b> calls to the larger model</div><div><b>88.5%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:23;--lines:11;--solid:0;--partial:0;--empty:0"></div>
<div class="call-key"><span>253 small model only</span><span>0 to the larger model</span></div>
<p class="route-note">224 of 253 labels matched · Small model alone.</p>
</div>
<div class="route-result result-main-70" data-total="253" data-calls="58" data-correct="244">
<div class="call-stats"><div><b>58</b> calls to the larger model</div><div><b>96.4%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:23;--lines:11;--solid:2;--partial:12;--empty:0"></div>
<div class="call-key"><span>195 small model only</span><span>58 to the larger model</span></div>
<p class="route-note">244 of 253 labels matched · Live routing test.</p>
</div>
<div class="route-result result-main-90" data-total="253" data-calls="219" data-correct="244">
<div class="call-stats"><div><b>219</b> calls to the larger model</div><div><b>96.4%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:23;--lines:11;--solid:9;--partial:12;--empty:0"></div>
<div class="call-key"><span>34 small model only</span><span>219 to the larger model</span></div>
<p class="route-note">244 of 253 labels matched · Simulated from saved scores.</p>
</div>
<div class="route-result result-main-jev" data-total="253" data-calls="253" data-correct="244">
<div class="call-stats"><div><b>253</b> calls to the larger model</div><div><b>96.4%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:23;--lines:11;--solid:11;--partial:0;--empty:0"></div>
<div class="call-key"><span>0 small model only</span><span>253 to the larger model</span></div>
<p class="route-note">244 of 253 labels matched · Direct AutoTrust JEV.</p>
</div>
<div class="route-result result-hard-cpu" data-total="89" data-calls="0" data-correct="48">
<div class="call-stats"><div><b>0</b> calls to the larger model</div><div><b>53.9%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:15;--lines:6;--solid:0;--partial:0;--empty:1"></div>
<div class="call-key"><span>89 small model only</span><span>0 to the larger model</span></div>
<p class="route-note">48 of 89 labels matched · Small model alone.</p>
</div>
<div class="route-result result-hard-70" data-total="89" data-calls="58" data-correct="54">
<div class="call-stats"><div><b>58</b> calls to the larger model</div><div><b>60.7%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:15;--lines:6;--solid:3;--partial:13;--empty:1"></div>
<div class="call-key"><span>31 small model only</span><span>58 to the larger model</span></div>
<p class="route-note">54 of 89 labels matched · Live routing test.</p>
</div>
<div class="route-result result-hard-90" data-total="89" data-calls="88" data-correct="46">
<div class="call-stats"><div><b>88</b> calls to the larger model</div><div><b>51.7%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:15;--lines:6;--solid:5;--partial:13;--empty:1"></div>
<div class="call-key"><span>1 small model only</span><span>88 to the larger model</span></div>
<p class="route-note">46 of 89 labels matched · Simulated from saved scores.</p>
</div>
<div class="route-result result-hard-jev" data-total="89" data-calls="89" data-correct="50">
<div class="call-stats"><div><b>89</b> calls to the larger model</div><div><b>56.2%</b> accuracy</div></div>
<div class="call-map" aria-hidden="true" style="--cols:15;--lines:6;--solid:5;--partial:14;--empty:1"></div>
<div class="call-key"><span>0 small model only</span><span>89 to the larger model</span></div>
<p class="route-note">50 of 89 labels matched · Direct AutoTrust JEV.</p>
</div>
</div>
<p class="route-limit">Each dot is one update. The harder test uses six other providers and excludes updates that name their phase. <a href="/log-checks.html#public">Inspect the results</a>.</p>
</div>

[Inspect the service updates](/log-checks.html#public) · [Read the timed headline test](/news) · [Review a fictional incident](/log-checks.html)

</details>

<details class="deep-dive" id="human-review">
<summary>See which mistakes a person could catch</summary>

## What should a person review?

On a separate test, a small model sorted 3,080 banking messages among eight teams and made 130 mistakes. Reviewing 10% of the queue would put 92 mistakes in front of a person.

<div class="value-proof review-card">
<p class="review-caption">Banking77 &nbsp; / &nbsp; 3,080 tickets</p>
<fieldset class="review-picker"><legend>How much can you review?</legend>
<input type="radio" name="budget" id="budget-1"><label for="budget-1">1%</label>
<input type="radio" name="budget" id="budget-5"><label for="budget-5">5%</label>
<input type="radio" name="budget" id="budget-10" checked><label for="budget-10">10%</label>
<input type="radio" name="budget" id="budget-20"><label for="budget-20">20%</label>
<div class="review-results" aria-live="polite" aria-atomic="true">
<div class="budget-result result-1" data-found="18" data-review="30">
<p><strong>18</strong> of 130 mistakes in 30 tickets</p>
<div class="mistakes" aria-hidden="true" style="--rows:0;--tail:18"></div>
<p class="review-key"><span>18 in review</span><span>112 missed</span></p>
<p class="review-random">Picking 30 at random would include <b>1.3</b> on average.</p>
</div>
<div class="budget-result result-5" data-found="64" data-review="154">
<p><strong>64</strong> of 130 mistakes in 154 tickets</p>
<div class="mistakes" aria-hidden="true" style="--rows:2;--tail:12"></div>
<p class="review-key"><span>64 in review</span><span>66 missed</span></p>
<p class="review-random">Picking 154 at random would include <b>6.5</b> on average.</p>
</div>
<div class="budget-result result-10" data-found="92" data-review="308">
<p><strong>92</strong> of 130 mistakes in 308 tickets</p>
<div class="mistakes" aria-hidden="true" style="--rows:3;--tail:14"></div>
<p class="review-key"><span>92 in review</span><span>38 missed</span></p>
<p class="review-random">Picking 308 at random would include <b>13</b> on average.</p>
</div>
<div class="budget-result result-20" data-found="117" data-review="616">
<p><strong>117</strong> of 130 mistakes in 616 tickets</p>
<div class="mistakes" aria-hidden="true" style="--rows:4;--tail:13"></div>
<p class="review-key"><span>117 in review</span><span>13 missed</span></p>
<p class="review-random">Picking 616 at random would include <b>26</b> on average.</p>
</div>
</div>
</fieldset>
<p class="review-limit">Each dot is one routing error. JJM ranks the smallest gaps between the top two answers first. The count shows errors sent for review, before any corrections. <a href="/routing-benchmark#review-budget">Check the numbers</a>.</p>
</div>

[Explore the banking study](/routing-benchmark) · [Compare other models](/judges.html)

</details>

<details class="deep-dive" id="developer-examples">
<summary>Explore code examples and earlier experiments</summary>

## Replay a queue

From the [JJM repository](https://github.com/Catalyst-Forge-LLC/jjm), try a tiny example with Python 3.10+ and uv. The small model learns from eight invented tickets and tests on ten more. It needs no model download or API key.

~~~sh
uv sync --locked --extra text
uv run jjm --profiles examples/tfidf/profile.json fit \
    --profile route-text --criterion examples/tfidf/criterion.json \
    --examples examples/tfidf/examples.jsonl --promote
uv run jjm --profiles examples/tfidf/profile.json evaluate \
    --request examples/tfidf/request.json
uv run jjm --profiles examples/tfidf/profile.json replay \
    --request examples/tfidf/request.json \
    --examples examples/tfidf/replay.jsonl --review-percent 10
~~~

The single ticket says “The app crashes with an error when I log in.” The response includes these fields, rounded here.

~~~json
{
  "prediction": {
    "selected": "technical",
    "weights": {"billing": 0.345, "technical": 0.655},
    "margin": 0.310
  },
  "acceptance": {"status": "pass"}
}
~~~

A pass means the request’s checks succeeded. The margin is the gap between the two weights. With a minimum margin of 0.35, this same result would be held for review. Your app decides what happens next.

**Try to catch the mistake.** In our ten-ticket example the model made one error. Reviewing the closest call missed it. Change the budget or use `--curve` to see when it enters the queue. Then [replay your own labeled cases](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/REPLAY.md). Weights are not calibrated probabilities.

**Build the review list.** Replace `replay` with `queue` in the last command. It ignores labels and returns file line numbers in review order. It keeps existing holds and rejects separate. No ticket is changed.

## Try a fitted judgment

Eight invented tickets, two teams. The first run downloads one small encoder and fits on CPU. Eight rows show the command. They are not a benchmark.

```bash
uv sync --extra hf
uv run jjm --profiles examples/try/profile.json fit \
    --profile try-embed --criterion examples/try/team.criterion.json \
    --examples examples/try/examples.jsonl --promote
uv run jjm --profiles examples/try/profile.json evaluate --request examples/try/request.json
```

The first run downloads `Qwen/Qwen3-Embedding-0.6B`. It requires Python 3.10+ and uv, and writes the head and feature cache under `runs/try/`. The envelope remains `fitted_unvalidated` until scope acceptance; the tutorial request deliberately does not require that acceptance. [Full walkthrough and validation rules](https://github.com/Catalyst-Forge-LLC/jjm#try-a-fitted-judgment).

## What you might hand it

- A support note, to sort into the teams you already use.
- A receipt, a log, or a short passage, to see whether it settles the question.
- An application or a review, to place into the ratings you defined, once you have labelled a few.
- A tool result or a document snippet, to return as one of the answers you allowed.

## What you send

A JSON request with a snapshot and explicit criteria. A choice has two to 26 options, or buckets, you define. An assertion has three outcomes: the supplied evidence supports the claim, contradicts it, or does not settle it.

<div class="snippet">
  <div class="snippet-label">Request</div>
  <pre><code class="hljs language-json">{
  <span class="hljs-attr">"state"</span>: {
    <span class="hljs-attr">"content"</span>: {
      <span class="hljs-attr">"ticket"</span>: <span class="hljs-string">"I was charged twice for the same subscription."</span>
    }
  },
  <span class="hljs-attr">"criteria"</span>: [{
    <span class="hljs-attr">"id"</span>: <span class="hljs-string">"route-ticket"</span>,
    <span class="hljs-attr">"kind"</span>: <span class="hljs-string">"choice"</span>,
    <span class="hljs-attr">"question"</span>: <span class="hljs-string">"Which team should own this ticket?"</span>,
    <span class="hljs-attr">"options"</span>: [
      { <span class="hljs-attr">"id"</span>: <span class="hljs-string">"billing"</span> },
      { <span class="hljs-attr">"id"</span>: <span class="hljs-string">"technical"</span> },
      { <span class="hljs-attr">"id"</span>: <span class="hljs-string">"other"</span> }
    ]
  }],
  <span class="hljs-attr">"requirements"</span>: { <span class="hljs-attr">"min_top_mass"</span>: <span class="hljs-number">0.5</span> }
}</code></pre>
</div>

Shortened from [`examples/route-ticket.json`](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/examples/route-ticket.json). The file also names the scope, the profile, and the evidence list.

## What you get back

- **A weight** over every option you allowed.
- **Provenance.** The method, the model, and digests of the inputs.
- **Your check.** Pass, hold, or reject against requirements you declared. A pass means those requirements were met. The next action stays with your application.

Weights are a normalized readout. Accepting a held-out report records that scope. It does not change the weights, and it is not a check that a weight of 0.95 occurs about 95% of the time.

For a download-free view of the envelope, use the separate [contract demonstration](#check-the-contract-with-no-model). Its synthetic weights do not classify tickets.

## Comparing models

On our eight-team Banking77 task, Qwen embeddings with a fitted head through JJM
reached **96.69%**, pretrained Laya **55.32%**, and TF-IDF **95.65%**. JJM and
TF-IDF used local labels; Laya did not. The bare TF-IDF classifier took 0.40 ms
median on CPU.

[Read the full comparison, methods, limits, and reproducible results](/routing-benchmark).
You can also [try TF-IDF as a JJM backend](/tfidf), with the same judgment contract.

## Earlier experiments

Banking77, 77 intents mapped to eight teams, scored against the human labels, on one laptop GPU.

<div class="compare">
<table>
  <thead>
    <tr><th></th><th>Right</th><th>Time per note</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">Fitted head</th><td>97.1% of 3,080</td><td>about 5 ms in bulk</td></tr>
    <tr><th scope="row">Nimble, a 9B decision model</th><td>91.6% of 3,080</td><td>694 ms</td></tr>
    <tr><th scope="row">A 9B chat model, asked to pick</th><td>88% of 400</td><td>390 ms</td></tr>
  </tbody>
</table>
</div>

The head had seen the human training labels. Nimble and the chat model had seen none. About 64 labels per team, 512 in all, is where the head matches Nimble. The 97.1% is the earlier fit on the full test set. A refit scored 96.8%. In bulk that run was a few milliseconds per note, about 5 ms. Through the full contract, a batch of 400 took about 11 ms each, and one request at a time with nothing cached took 97 ms median on 100 requests. The other times in the table are medians.

On the same labels, a logistic regression on the same embeddings scored 97.2% of the 3,080, and a word-and-bigram TF-IDF classifier scored 94.9%. The tenth of a point is not a ranking. TF-IDF never calls the encoder.

A cutoff was chosen on 616 of the test messages and scored on the 2,464 held aside from that choice. At a top weight of 0.91 the head handled 2,259 of those 2,464. 19 of the 2,259 were wrong, 0.84%. A 95% Wilson interval for that rate is about 0.54% to 1.31%. That is an observation on this slice, not a guarantee of staying under 1%. A cutoff chosen for 2% error did not hold there: 2.8% of the handled messages were wrong.

Fit rank was one candidate. Agreement with the teacher moved with how the job was written, and agreement is not correctness.

The figures and the hardware are in the [experiment log](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/EXPERIMENT_LOG.md).

## Limits

- The eight-ticket walkthrough has been run on the author's machine. It downloads one small encoder and fits those eight rows.
- Routing was measured on Banking77, eight teams, human labels, on one laptop GPU. The fitted head used the training labels. On those same labels it matches a plain classifier on the same embeddings, and it is about 2 points ahead of TF-IDF. About 64 labels per team is where it lines up with Nimble, which had seen no labels.
- Fit rank was measured on one candidate. Agreement with the teacher is not correctness, and it moved with how the job was written.

## Check the contract, with no model

<figure class="value-proof worked-example" id="contract-response" tabindex="-1">
<figcaption>Optional contract demonstration: inspect the response without a model</figcaption>
<p class="example-context">Contract demonstration using the documented no-model response. These weights come from a hash, not a classifier. They must not route real tickets.</p>
<section class="example-step" aria-labelledby="contract-step-1">
<h2 id="contract-step-1"><span>1 · Request</span> Your app defines the available teams</h2>
<blockquote><p>I was charged twice for the same subscription.</p></blockquote><p><strong>Allowed options:</strong> billing, technical, other.</p><pre><code>"requirements": {
  "min_top_mass": 0.5
}</code></pre><p>Your application supplies the question and the threshold.</p>
</section>
<section class="example-step example-report" aria-labelledby="contract-step-2">
<h2 id="contract-step-2"><span>2 · Response excerpt</span> Weights, selection, and acceptance are explicit</h2>
<pre><code>"prediction": {
  "weights": {
    "billing": 0.892,
    "technical": 0.005,
    "other": 0.103
  },
  "selected": "billing"
},
"acceptance": { "status": "pass" },
"provenance": {
  "method": "mock:normalized",
  "model": { "id": "jjm/synthetic-no-model" }
}</code></pre>
</section>
<section class="example-step" aria-labelledby="contract-step-3">
<h2 id="contract-step-3"><span>3 · Application decision</span> Route only when your policy allows it</h2>
<p><strong>This response:</strong> Hold it. The provenance says synthetic, even though the threshold check passed.</p><p><strong>With an evaluated, fitted backend:</strong> Your app can route a passing result to its selected team, send <code>hold</code> to human review, and refuse <code>reject</code>.</p><p class="example-payoff">Your code gets a consistent decision envelope instead of parsing an open-ended paragraph.</p>
</section>
<p class="value-note">Excerpt shortened and weights rounded. “Pass” means declared checks passed, not that the selected answer is correct. Weights are not calibrated probabilities.</p>
<p class="example-links"><a href="#what-you-send">Inspect the request</a> · <a href="#try-a-fitted-judgment">Try the fitted example</a></p>
</figure>


The synthetic path needs no download. Its weights are a hash of the input, so they carry no meaning. They show the envelope.

```bash
uv sync
uv run jjm evaluate --request examples/route-ticket.json
```

JJM depends on [AnyJev](https://github.com/nokia-applied-research/AnyJev), Apache-2.0. JJM is not affiliated with TypeSafe AI or Jev.

Built by [Catalyst Forge LLC](https://catalystforge.com/tools/).

</details>
