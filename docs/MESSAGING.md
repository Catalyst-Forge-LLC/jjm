# How to explain JJM

[Project guide](README.md) · [Study notes](LESSONS.md) · [Evidence for the numbers](NEWS.md) · [Roadmap](ROADMAP.md)

Use this as a writing guide for a first conversation, the website, a technical demo or a project update. The proposed copy below describes the current alpha. Future ideas are labeled separately.

## Lead with the user’s decision

> **Every model wants to answer your question. JJM helps you decide which model should.**

Imagine sorting a thousand support tickets. A small model handles familiar ones. When it’s unsure, JJM asks a larger model you choose.

* Spend less time waiting on routine decisions.
* Preview which cases would reach the larger model.
* Check which mistakes you catch and which you introduce.
* Keep records on machines you control.

**One sentence for a project listing.** JJM is an open-source tool that helps you decide which jobs a small model can handle, when to ask a larger one and what a person should review.

**One sentence for developers.** Give JJM the allowed answers, evidence and checks, then preview or run a two-model policy and inspect the decision it returns.

The most useful first example is a bounded job. “Which team gets this ticket?” is easier to follow than “Which model should run my AI?” JJM currently judges defined choices and claims. It does not choose an arbitrary chatbot for every open-ended request.

## The one-minute story

We started by trying to make a local model better at making decisions. A stronger model beat our original setup on a fresh test. We added it as an option and asked when it actually earned its keep.

For 240 UCI news headlines we tried three approaches. A small model learned from earlier headlines. The larger model read each headline directly. Then JJM let the small model answer first and asked the larger one about 89 cases.

The small model alone finished in under a second and got 202 right. The larger one took about 69 seconds and got 206. Letting JJM choose took about 38 seconds and got 216. Those are median batch times after warm-up. Training the small model took seven seconds once.

When we repeated the cutoff on [Wikinews](WIKINEWS.md), the router sent 163 of 240 titles for help and matched one fewer label than the larger model alone with the same input in the first round. The two later rounds tied. The useful question for your team is where each model makes mistakes. Bring a set of decisions you already know the answers to. Try the tradeoff before sending any new work through it.

## Start with their alternative

| Who is listening? | Open with | Show next |
| --- | --- | --- |
| Team calling a large model on every case | “How much of this queue could finish without waiting for that model?” | [Time, calls and accuracy on headlines](NEWS.md). |
| Team already using a fast classifier | “Which errors are worth another opinion?” | [18 fixes and four regressions](NEWS.md#why-the-result-changed). The second opinion adds time. |
| Manager with limited review capacity | “If you can check one message in ten, which ten percent?” | [92 of 130 mistakes surfaced in 308 reviews](REPLAY.md#the-banking77-run). |
| Developer building an agent | “What evidence should the app require before it marks something done?” | [Missing evidence, disagreement and exact checks](CHECKS.md). A model never authorizes the action. |
| Infrastructure engineer | “Can we tell which requests earned a larger inference, and replay the policy after an upgrade?” | [Decision receipts](ROUTING.md#read-a-decision), pinned profiles, raw decisions, timing boundaries and the independent baseline. |
| Team with sensitive records | “Can you run the comparison inside your existing trust boundary?” | [Offline CSV report](REPORT.md) and [what a configured server receives](AUTOTRUST.md#deployment). |

## A short demo

1. Open the homepage. Give the support-ticket example. Ask whether speed, fewer errors or limited review time matters most.
2. Start with **News headlines**. Point out the small model first. If those 202 correct answers are enough, stop there. If the remaining errors matter, show what the additional 37 seconds bought.
3. Switch to **Service updates**. The score tied and the larger model ran 58 times instead of 253. Explain that no times were measured in this comparison. Open the [harder sample](PUBLIC-INCIDENTS.md) if asked whether it always works.
4. Open [the 240 decisions](../site/static/benchmarks/news-decisions.csv). Filter for one direct miss that JJM fixed and one direct success that JJM lost. Let the reader decide which mistake would matter more.
5. For a hands-on conversation, open the [sample bike-shop report](../site/static/bike-shop.html) in a browser. Set 10% review, inspect **Bookings**, then choose **Widest gap first**. Ask what someone would do differently tomorrow.
6. End with a small invitation. “Which recurring decision do you already have examples and outcomes for?” Offer a local replay. No one has to send their data.

## What we can say

| Claim for this sample | Context to keep with it | Avoid implying |
| --- | --- | --- |
| “45% less time and ten more correct answers.” | [240 headlines](NEWS.md). 37.7 vs 68.9 seconds, 216 vs 206 matching labels. Median of three warm sequential runs per method. One fit took 6.95 seconds. | A general speed guarantee, a 45% reduction in spend or a measure of staff time. |
| “The same cutoff sent 163 of 240 Wikinews titles for help.” | [Second news sample](WIKINEWS.md). In the first round routing matched 216 labels against 217 with identical direct input, with three gains and four losses. | A repeatable accuracy advantage or a universally suitable threshold. |
| “With excerpts, routing saved 13 seconds and missed two more tags.” | [105 previously unused Wikinews articles](DESK.md). Median warm time 12.22 vs 25.21 seconds. At three minutes per later repair the two misses add six modeled minutes. | A measured saving or loss of staff time. The [calculator](../site/static/desk-costs.html) uses assumptions. |
| “Waiting for the next match saved 11 minutes over approving every draft immediately.” | [First-match approval](RECALL.md). Retrospective June replay of 1,125 headlines and simulated acceptance. Ordinary review still took 21 fewer minutes than waiting. | Measured human time, better accuracy from deferral, or superiority to checking low-margin cases. |
| “Learning from simulated corrections added 22 minutes to routed JJM.” | [Correction history](FEEDBACK.md). Guarded rules on 1,143 UCI stories. JEV alone benefited under the same three-minute repair scenario. | Claiming observed human behavior, general savings or deployed adaptation. |
| “Four draft rules raised the small model from 301 to 328 matches.” | [Rule approval](RULES.md). Exploratory screen, 391 stories, two new unreviewed errors. JEV alone had 365 matches. | Claiming that a person approved the drafts, that savings are measured, or that the same rules help JEV. |
| “The top 20 change predictions included all nine stories where a passage could move JEV.” | [Verification](VERIFY.md). Across 198 stories, the selected passages fixed two mistakes and spoiled three. The planned gain and risk models took 77 seconds longer under assumed human costs. | Discovering real editorial importance or demonstrating labor savings. |
| “We opened 114 of 163 stories and matched the score from opening every story.” | [Evidence selection](EVIDENCE.md). Both approaches scored 147 with ranked passages in the first round. The selective approach still asked JEV about all 163. | Saving 30% of model calls or proving the opening rule beats random selection. |
| “The small model handled 151 of 240 headlines on its own.” | JEV received 89, a 62.9% reduction in calls. The net accuracy gain was concentrated in science and technology. | Every call costs the same or that an unrelated dataset will behave similarly. |
| “77% fewer large-model calls at the same total score.” | [253 public service updates](PUBLIC-INCIDENTS.md). Each approach matched 244, with two gains and two regressions. | Identical answers, statistical equivalence or 77% faster execution. |
| “On unfamiliar wording, there was still a small improvement.” | [89 harder updates](PUBLIC-INCIDENTS.md). 54 vs 50 matches with 58 vs 89 calls. Thirty-five still wrong. | General reliability on unfamiliar inputs. |
| “Seven reviews exposed seven model mistakes.” | [36 synthetic claims](INCIDENT-TRIAL.md). Exact rules applied to structured inputs. Identical rules outside JJM tied. | Automatic correction or general fact-checking of prose. |
| “Can run on your own machines.” | Local model and operator-selected server. [Check the endpoint and what is sent](AUTOTRUST.md). | Every configuration is offline, encrypted by JJM or automatically allowed to see private records. |

Never combine **45% less time** and **77% fewer calls** as though one test produced both. State the comparator, denominator and resource. Distinguish a 4.2 percentage point accuracy gain on the news test from a 4.2% relative gain. Call out simulations wherever they appear.

## Questions worth welcoming

**“Why couldn't I just write an if statement?”** You can. Our [direct control](PUBLIC-INCIDENTS.md#controls-that-change-the-pitch) reproduced or exceeded some routed scores. The reason to use JJM is the work around the condition. Fit the small model, preview the decisions, enforce checks at both stages, record what happened, compare versions and investigate the mistakes.

**“What does a larger model mean?”** In these examples, the small model learns word patterns for one job. AutoTrust JEV interprets the question and allowed answers. Hardware is a separate choice. Both can run on machines you control. JJM is the software coordinating the decision.

**“Does the system know when it is wrong?”** It uses a score as a clue. Confident errors exist. A cutoff of 0.70 says when to ask for help. It makes no promise about the chance of being correct. That is why we show false passes, holds and errors left outside review.

**“Does it teach itself?”** A developer fits a model from selected examples. A human or application explicitly chooses the policy. Continuous learning, automatic promotion and policy optimization are future research topics.

**“What is the strongest objection to the numbers?”** The small model benefits from labeled history. The UCI direct comparison used raw titles. On Wikinews we matched input formatting and the earlier accuracy gain disappeared. Timing includes private-network overhead and varies across runs. Repeated passes are not independent samples.

## Copy to try

**Short technical update**

> We asked a larger model to sort every headline in a batch of 240. Then we asked it about just 89. With JJM choosing, the batch finished in 38 seconds instead of 69 and matched ten more labels. The small model alone took under a second. The comparison includes all 240 decisions and the three regressions.

Include the [method and one-time fit](NEWS.md) with the numbers. Add a public link only after the destination has been verified.

**A conversation about the future**

> What if your software could show which decisions deserve more computation, which deserve a person and which are settled by facts you already have?

That is a direction for the [roadmap](ROADMAP.md). A future demo should measure time to finish a real task correctly. Until then, lead with the measured queue, keep the approachable one-liner and let the reader inspect the evidence.

## Presentation decisions to preserve

* Use **Small model**, **Larger model** and **JJM chooses** in the first view. Explain JEV, TF-IDF, CPU, thresholds, digests and hardware after the reader asks how it works.
* In historical comparisons, name each complete configuration. “Original JJM” means the original Qwen3-4B setup in the log trial. “JJM with AutoTrust JEV” can mean a backend change or selective routing. Say which one. Avoid “default”, “plain” and “improved” as standalone labels.
* Keep results on the first screen, with the baseline, accuracy and time together. Let one click reveal the sample, method and misses. Keep code and setup in the developer section.
* Give the reader a concrete next move. Compare one queue, inspect one wrong answer or run the local demo. Check public links from a signed-out browser before outreach. A local preview link works only on the host machine.
