# What changed our minds

[Project guide](README.md) · [Dated lab notes](EXPERIMENT_LOG.md) · [Next work](ROADMAP.md)

**The most consequential result was a loss.** A freely available local model beat our original setup on fresh claims. We could keep changing the prompt or ask what someone with that model would still need. The answer was a way to decide when to use it, when to trust a simpler method and when to stop for review. That is how selective routing moved from a trial script into JJM.

## 1. Start with the decision

A support system needs a team name. A checklist needs an answer about whether a piece of evidence establishes completion. A free-form answer leaves the developer to decide what counts as a valid result. The [original design](PHASE_1_BRIEF.md) made that decision explicit. Choose from a finite list, or assess a claim as supported, contradicted or unresolved. Return the method, weights, evidence checks and reasons the application may need to stop.

A recurring trap is to ask a judge whether the supplied evidence supports a statement when the real question is whether the evidence is **complete and current**. A judge can agree with a stale note if the correction was left out. The application must select the relevant record, scope, revisions and corrections independently. The model can only judge what it sees.

In the [offline newsroom example](../examples/evidence/README.md), a draft can cite the original bulletin accurately and still give the wrong room. Requiring a separate revision index exposes the correction. Comparing the answer’s citations with the required sources then catches an omission even when the model saw every source.

**Rule to keep.** If a trusted system already records the authoritative answer, use it. If arithmetic or ordering decides the issue, use ordinary code. If information is missing, make uncertainty an acceptable outcome.

## 2. Earn the right to use a bigger model

The [early experiments](EXPERIMENT_LOG.md) compared fitted models, generic model readouts and ordinary classifiers. Two findings continue to constrain the product.

* Grouping Banking77 into eight teams made a small text classifier competitive. The [later routing comparison](../site/pages/routing-benchmark.md) recorded 96.69% for a fitted Qwen-based configuration and 95.65% for the word-based baseline. Both used task labels. A pretrained comparator that saw none scored 55.32%. This does not rank model families generally.
* The [fit-rank trial](../trials/fit_rank/README.md) had one candidate and teacher-generated judgments. Prompt differences confounded an early correlation. A fitted approach on the rendered task struggled against always picking the common label. Teacher agreement, task accuracy and value to the person are three different outcomes.

**Keep the cheap baseline visible.** A team with good labels and few unusual cases may want only the small model. If the task is easy enough for a lookup or rule, keeping a larger model out of the workflow is a successful result.

## 3. A good answer and a useful review queue are different things

The [Banking77 review replay](REPLAY.md#the-banking77-run) contained 130 mistakes in 3,080 decisions. At a budget of 308 reviews, ranking the closest calls surfaced 92 mistakes. A random 308 would contain 13 on average. There were still 38 errors outside the queue.

A threshold selected separately on validation data sent 275 test cases to review and exposed 85 mistakes. A fixed cutoff can change workload as incoming data changes. A fixed batch budget controls the number of reviews and may miss different errors. Choose the one that matches the team's constraint.

The [bike-shop example](REPORT.md#a-sample-you-can-show) made this inspectable with one file. At the 10% setting, seven of the twelve missed errors were bookings. The next design question was whether to change how the team handles bookings. Our tiny tutorial also missed its only mistake. Keep examples of failure next to good results.

**Why the CSV mattered.** A team can start with its own messages and final categories, or audit saved predictions with no fresh model calls. A viewer can inspect the misses, compare models on the same rows and export a queue. Original text stays out of the HTML by default. Row numbers, labels, scores and slices can still identify people or sensitive events.

## 4. Keep the losses in the record

| Trial | What happened | What we did next |
| --- | --- | --- |
| [72 synthetic claims in 24 passages](ASSERTIONS.md) | Plain instructions improved the same Qwen3-4B checkpoint from 52 to 63 correct. False endorsements fell from 9 to 5 out of 48. A corrected schedule still fooled the model. | Keep the rendering optional. Preserve a disputed answer key and show the sensitivity analysis. |
| [90 fresh synthetic claims](PAIRED.md) | Direct AutoTrust JEV matched 88, versus 80 for JJM with plain Qwen instructions and 74 with the original wording. The two leading judges shared one error. | Make JEV a [supported backend](AUTOTRUST.md). Investigate failures involving time and quantity. |
| [24 synthetic log claims](LOG-TRIAL.md) | The original JJM configuration matched 15, plain Qwen 16 and JJM with JEV 19. Direct JEV matched 21. Adding the same input heading to direct JEV reproduced all 24 JJM verdicts. | Separate wording, model, input format and check policy in every comparison. Preserve the data boundary. |
| [36 synthetic handoff claims](INCIDENT-TRIAL.md) | Both systems matched 29. With seven reviews, score ranking surfaced three mistakes and structured checks surfaced all seven. The same rules outside JJM tied it. | Treat this as a demonstration of the checks. Move to records we did not design. |

A useful live demonstration is [claim 14](../site/static/log-checks.html#incident-14). A report says failures exceeded 100. The two counters read 28 and 72. The larger model strongly backed the claim. A strict comparison catches the difference between **exactly** and **more than**. The model verdict remains visible alongside a hold. No one has corrected that verdict just by flagging it.

Only 24 of those 36 records were built for the limited [log grammar](CHECKS.md). Ordinary code could solve their structured questions. The 12 free-text cases all happened to be right. We have no basis for promising the same coverage on arbitrary incident reports.

## 5. Change the question when the comparison ties

The [public service studies](PUBLIC-INCIDENTS.md) hid the published phase and asked which phase a bulletin described. The first question was whether model disagreement made a better review queue. On 253 later updates both methods surfaced seven of nine errors in 31 reviews. On 89 harder updates, disagreement left ten errors outside review versus five for direct score ranking at the same review count.

The productive alternative was to give the small model the first turn. On the initial set, the team could ask JEV 58 times and still match 244 labels, the same total as 253 direct calls. Two misses disappeared and two new ones appeared. The first set was dominated by one provider and most updates named a phase. A retrospective keyword baseline matched 232 labels. On 89 updates without a phase word from six other providers, routing matched 54 versus 50 direct. There were still 35 misses.

A stronger control matters to anyone considering building their own router. Applying the same selection policy to saved direct JEV results matched 244 and 56, with 58 calls on each set. A simulated blend of both models matched 59 on the harder sample at the expense of asking JEV every time. Higher cutoff, more calls or agreement between judges did not consistently improve outcomes.

**Product decision.** The reusable value is fitting, previewing, routing, enforcing checks and keeping a record through one interface. A team can implement the decision rule independently. JJM needs to make it easier to test, operate and change responsibly.

## 6. Measure the resource people actually care about

The [news study](NEWS.md) changed domains, kept the 0.70 cutoff and timed the full sequential decision loop. The larger model took a median 68.9 seconds. JJM took 37.7 seconds with 216 correct versus 206. The small model took 0.56 seconds with 202 correct. Training once cost 6.95 seconds. Even allocating that entire fit to the first batch gives an estimated 24.2 seconds saved versus direct JEV on this setup.

**Two different buying decisions follow.** If the team already sends everything to JEV, the route saved about 31 seconds and matched ten more labels. If it already uses the small model, the route cost about 37 additional seconds for fourteen additional matches. Workers may value those changes differently. Neither number measures minutes returned to a person.

The [breakdown by topic and referral](NEWS.md#where-the-models-helped) came after the run. Technology accounts for the total net improvement. The third routed time was much shorter. A follow-up needs a new source, identical input controls, cache and order controls, and a measurement of actual corrections.

## 7. Check the confident answers that stayed behind

On [Wikinews](WIKINEWS.md) the same cutoff sent 163 of 240 headlines to JEV. The small model matched 89 of those labels and JEV matched 145. Yet the router trailed direct JEV by one overall. All four regressions were cases the classifier kept, including an antibody study filed under technology at 0.884. Three other decisions improved. The net of one hides the decisions a desk might care about most.

A policy can outperform random referrals without beating a larger model on every record. Sample high-scoring decisions as well as referrals, compare like-for-like inputs and ask which mistakes someone must undo.

## Check whether the input is the problem

On [105 more articles](DESK.md), a short excerpt gave JEV four more matches and the small model fourteen more. Two obituaries showed how the same change could hurt. The small model became more confident in its mistaken section and kept both stories. Neither reached the ten-item review queue. With identical excerpts, 13 seconds of machine time saved would disappear if each additional mistake took 6.5 seconds to fix later. Measure what a person actually needs to repair.

A [test on 163 different stories](EVIDENCE.md) reversed the benefit of automatically adding the lead. JEV lost three matches compared with titles. Selecting the passage that separated two plausible sections gained two against titles. A single changed score can move a mistake in or out of a review queue, changing the repair estimate even if the final answer stays the same. Record the queue on every pass.

[Anticipating changes](VERIFY.md) turned out to be easier than predicting improvements. The change predictor selected both stories where a paragraph could fix the title answer. It also spoiled three matches. The gain model selected those same two stories but missed the helpful paragraphs. Checking the smallest gaps found one more mistake than learned risk. Compare both the article and the passage on identical stories, and ask what the correct editorial rule would be when a story fits several sections.

The [rule study](RULES.md) found 30 discovery disagreements between politics and crime on JEV, then 28 in validation. Some individual words associated with mistakes in the first period reversed direction in the second. Count what a proposed rule would undo on correct cases. Evaluate a change to the question against an unchanged reread, since the same model can vary between calls.

### Count how often a correction will be useful again

In the [chronological replay](FEEDBACK.md), two routed rules had the same early support. One fixed two more stories. The other spoiled two before a late repair withdrew it. Half the proposals never changed another answer. Count avoided repairs outside the regular review queue separately. A correction inside that queue may save an edit while a new error outside costs a full repair.

### Separate the value of a reminder from the value of a rule

In the [approval replay](RECALL.md), two different Lockheed contract headlines supported the same change for the word “space”. That proposal spoiled two decisions on other subjects. Waiting saved 11 minutes across the June stream by avoiding approvals for drafts that never recurred. It could not improve decisions under identical acceptance. Test reminders against the same number of extra checks using simpler selection methods.

## How we worked

1. **Frame one decision.** State the input, what the application can know before inference, allowed outcomes, observable label and the failure that most concerns the user. Compare against the alternative they actually use.
2. **Split before fitting.** Separate related stories, tickets, incidents and revisions. Use chronology where it reflects deployment. Record when a test set has been seen before. Never count repeated timings as new samples.
3. **Freeze before scoring.** Pin case IDs or hashes, scripts, model digest, wording, thresholds, main metric and handling of errors. Preserve the plan even when results disappoint. See the [incident](../trials/incident-protocol.md), [service](../trials/status-protocol.md), [transfer](../trials/status-external-protocol.md) and [timing](../trials/news-protocol.md) protocols.
4. **Use helpers as reviewers.** A separate local Qwen4 assisted with synthetic drafts, test scaffolds, counterarguments and interface checks. Review each suggested label, number and claim. An early example reversed a timezone comparison. The development helper was separate from the models being scored.
5. **Change one thing at a time.** Separate raw versus rendered inputs, instructions, backend, rule and selection policy. Include simple rules and direct use of the same model. If more than one variable changed, say so.
6. **Keep the paired evidence.** Count newly correct, newly wrong, shared errors, holds, rejections and errors left outside review. Report all rows, denominators and pass coverage. Save enough to reproduce aggregate results without rerunning a model. Never put private records in a site export.
7. **Verify the product path.** Run the supported command against the trial evidence. Check preview made zero destination calls, then compare selected answers and call counts row by row. The 342 public updates passed this check. This was a parity check on existing cases.
8. **Show the tradeoff.** A time chart needs the accuracy beside it. A review count needs the missed mistakes. A striking number needs a link to the sample, baseline and failure cases. Make technical detail available on demand.

The [next experiment](ROADMAP.md#next-experiment) asks what these errors cost the person doing the work.
