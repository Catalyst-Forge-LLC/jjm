# Where JJM goes next

[Project guide](README.md) · [Why we changed direction](LESSONS.md) · [What we can say](MESSAGING.md)

**Planning snapshot · December 21, 2026.** The [current router](ROUTING.md) is implemented. The experiments, capabilities and release sequence below are proposals unless linked to a completed study. No release date or version is assigned.

## What we aim to make possible

A team should be able to bring examples of work it already does, find out where the quick answer is good enough, reserve additional effort for the remaining cases and inspect what got through. When the language, model or policy changes, it should be able to repeat that decision before exposing real work to the change.

The most important outcome is **less time spent on avoidable work without quietly increasing consequential mistakes**. Model calls, elapsed seconds and accuracy are useful intermediate measures. They say nothing by themselves about the time a person gets back.

## Next experiment

**Do people finish sooner when they can see the model’s suggestion?** The [desk study](DESK.md) measured 18 machine passes and modeled review and repair. At three minutes per repair, reading a short excerpt helped more than routing. The two extra misses with routing were obituaries. Both their severity and the preferred section need independent judgment. The [evidence trial](EVIDENCE.md) then found a small advantage for selected passages on 163 other stories. Opening 114 stories at random gave nearly the same average accuracy. Include a title-only baseline, measure real acquisition delay and keep a sample of confident answers for review.

The [198-story verification study](VERIFY.md) then found that six of eight title misses survived every tested paragraph. Before another model comparison, ask independent editors which alternative sections they accept and what makes a mistake costly. Include the smallest-gap review queue alongside risk ranking. Record actual consequences at intake and reserve space to audit confident answers.

The [rule approval experiment](RULES.md) identified politics versus crime as a recurring ambiguity. A separate explicit tie-breaker gained one match on 391 stories. Ask two editors to draft and adjudicate a rule independently, record which sections they would accept, and reserve fresh groups for testing. Compare plain titles, an unchanged reread and a rule-assisted answer. Include time to decline proposals, monitor drift and withdraw bad rules.

The [correction study](FEEDBACK.md) found many unused proposals. [Deferring approval](RECALL.md) avoided their cost. Checking individual matches also saved estimated time, but did not consistently beat checking the closest scores. Next, keep the number of reviews fixed. Test whether memory can identify important errors outside that queue without displacing more valuable checks. Time how long a reviewer actually spends reading earlier examples and separate related coverage of the same event.

Start with actual time per completed item at comparable quality. Compare the current process, JEV with the same evidence on every item, and routed suggestions. Randomly assign comparable work across reviewers and conditions. Keep any one reviewer from seeing the same case twice. Have a separate editor who cannot see the assignments judge final quality, including valid alternative labels. Track time spent obtaining evidence, waiting, checking, changing answers and repairing mistakes during a fixed follow-up window. Record interruptions and unfinished cases. The [offline exercise](DESK.md#optional-blind-timing-exercise) can pilot the timing interface. It measures unaided classification and a second look at one’s own answers. A live suggestion study needs separate assignments and follow-up.

This is a draft design. Freeze the choices in a new protocol before collecting scores.

### First session

1. Read the [comparison of matched inputs and review queues](DESK.md). The ten-item queue exposed six errors for each JEV path. Identify errors that would consume the most review time or cause the most harm, including errors on cases the first model kept.
2. Choose a new, independently labeled queue. Prefer a real team inbox where reviewers can time corrections and independently verify the current records. Include missing or superseded evidence as a reason to stop. Document provenance, permission, dates, deduplication and which labels a person supplied. If no appropriate private queue is available, use a public set and keep human impact an open question.
3. Write a short protocol under `trials/` with a frozen test manifest, scope, labels, baseline, primary outcome, error ceiling, time boundary and stopping rule. Record why the sample is large enough for the decision. Exclude related records across splits by story, customer or thread. Use earlier labels for training, a separate validation period for any tuning and a later period for final scoring.
4. Keep 0.70 as the fixed reference. If testing a tuned policy, choose it on validation data and report both. Predeclare the topic comparisons and account for the source’s real topic mix. Keep prior test rows available for regression only.
5. Use the [matched timing runner](../trials/evidence_run.py) and [offline audit](../trials/evidence_audit.py) as references. Preserve the earlier 57 timed passes and the [verification grid and live confirmation](VERIFY.md#audit-the-result).

### Controls that can change the answer

| Compare | What the comparison tells us |
| --- | --- |
| Authoritative lookup or rule, majority class, small model alone | How much of the job is already solved? |
| Direct larger model on raw records and on the identical rendered state | How much does wording or the record heading change the outcome? |
| Direct larger model with the same selection rule as JJM | What would a team with its own router already achieve? |
| JJM with the larger model on every row, then JJM choosing | What does selective use add when rendering and checks stay fixed? |
| Random referrals at the same count, repeated with fixed seeds | Does the score pick better cases than an equal amount of arbitrary extra work? |
| Existing human process, then a shadow queue with the same review budget | Does anyone actually finish sooner, fix more errors or avoid rework? |

Use the same model revision, answer descriptions, timeouts and label key whenever possible. Measure the cost of version checks and network travel. Keep safety checks active in the product path. Report uncontrolled differences alongside the results.

### Measurements and decision

* **Quality.** Count changes in both directions, severe errors by type, unsupported endorsements, errors among released decisions, held cases, rejections and total coverage. Include category and source results and paired uncertainty using the independent unit, such as an incident. Count failed attempts. Never let dropping rows improve the score.
* **Time.** Time complete serial batches, then realistic parallel or batched work. Record setup, fit, load and warm runs separately. Vary order across repeated rounds using a common order within a round. Compare one machine with a private network deployment. Record cache policy, hardware, software, concurrency, throughput, median and tail latency. Capture energy and monetary cost only where actually metered.
* **People.** Measure reviewer minutes, wrong decisions fixed, new errors introduced and time spent repairing misses after the fact. Include a sample of high-scoring passes. Compare matched shifts or randomly assigned work where feasible. A hold consumes review capacity even if the answer was correct.
* **Decision.** Before scoring, have the operator define what error types are unacceptable, the tolerable error rate, the review capacity and which current alternative matters. Prefer the simplest approach that meets those bounds. A study can justify a limited pilot only if it improves the chosen outcome within those limits. Report inconclusive findings and losses. Keep an independent follow-up sample for revisions.

Deliver the protocol, frozen identifiers, analysis code, paired redacted evidence or a private evidence manifest, a short report and the exact command that reproduces it. Include one case that would make the team turn routing off.

## Product sequence

### 1. Turn a team's data into a decision about routing

**Current gap.** `jjm report` can fit from a CSV or compare saved scores. `jjm route` can preview and run an explicit two-profile policy on a request or JSONL batch. Today a developer connects these steps.

**Proposal.** Let a team start with a labeled file, preview what would reach the second model, approve a destination and compare actual alternatives in one local report. Begin with saved predictions and replay. Add live calls as an explicit separate operation. Show the small-only, larger-only, selected and human-review options together.

* Make the first view answer three questions. How long did it take? How many more decisions were right? Which errors got worse?
* Let readers set a review budget and explore a cutoff against validation data. Mark simulated call counts and measured timings separately. Saved scores cannot produce measured elapsed time for a route that never ran.
* Give every result a path back to the record, answer, label, reason, policy and model version. Show held and rejected rows even when no prediction exists. Omit original messages from exported HTML by default.
* Allow a named policy to be exported and replayed only after explicit operator selection. Changing a slider must never change a running application.

**Acceptance test.** A fresh user can reproduce a comparison, identify one regression and explain which records leave the first model before authorizing a single second-model request. A replay and a live run on the same frozen example agree per row where deterministic.

### 2. Make human review measurable

Add an optional local record of a reviewer’s disposition, elapsed time, correction and reason. Keep the original model verdict, reference label and human change separate. A disputed label should remain visible. Feedback must be exportable, revocable where appropriate and excluded from training until approved. Track whether the queue keeps missing one source or category. Validate that human review helps on future cases before recommending it.

### 3. Keep a working policy useful as conditions change

Compare today’s workload with the accepted evaluation by source, category, referral rate, missing evidence and sampled error rate. Show uncertainty when labels are scarce. Recheck a candidate version on the same frozen cases before promotion. Support a return to the last accepted configuration and fail closed on incompatible artifacts. Avoid silent retraining or automatic threshold adjustment.

Explore predicting **when a second model will improve an answer**, including when it will spoil a correct one. Start with out-of-sample small-model scores. Compare against the single fixed cutoff, a rule and random referrals. Do not train a decision rule on the final evaluation set. A more complex selector has to earn its additional data, time and maintenance.

### 4. Take the decision closer to the work

A useful portable part is a small, inspectable decision with evidence IDs, revision, expiry, method, selected answer and reasons for withholding it. Explore the simplest local integration before adding services. Test results across Python and a mobile implementation on the same fixtures. The existing Python command does not provide an Android runtime.

| Possible use | First narrow job | How to tell it helped |
| --- | --- | --- |
| Field journal or repair bench | Distinguish a plan, an observed result and an unresolved question using only current records. | Fewer stale answers and faster return to the right note. |
| Agent or tool runner | Check whether evidence shows a task actually completed before displaying “done.” | Fewer false completions, with missed true completions counted too. |
| Service desk | Send routine issues to the right team, leave ambiguous ones for review. | Fewer reassignments and shorter resolution time on later tickets. |
| Incident handoff | Check stated totals and time order where the source supports exact checks. | Fewer wrong claims escaping review at the same reviewer time. |
| Device with a trusted companion computer | Keep ordinary decisions on the device and send permitted cases to a chosen machine. | Useful offline coverage, bounded transfers, measured battery and response time. |
| Model upgrade review | Compare today’s and tomorrow’s configuration on the same cases before rollout. | Detect a harmful change in a critical category even when total accuracy improves. |

Keep the caller responsible for permission, scope, current state and actions. A model score must never create permission to share records or actuate a device. If evidence is insufficient, the useful answer can be a request for the missing observation.

## Release checklist

This is a proposed order of work. The local alpha can be reviewed now.

- [ ] Repeat the [clean checkout walkthrough](README.md#a-clean-restart) and [fitted example](../README.md#try-a-fitted-judgment) in isolated environments. Verify the wheel includes routing, the entry point, license and notices. Keep package and repository examples distinct.
- [ ] Run the repository’s [CI checks](../.github/workflows/test.yml) with text dependencies. Exercise the optional model environment separately. Record versions and skips. Confirm preview isolation, strict cutoff, no bypass of holds, full-batch input validation and shared deadlines.
- [ ] Recompute the [UCI](NEWS.md#verify-locally-without-inference), [Wikinews](WIKINEWS.md#reproduce) and [service](PUBLIC-INCIDENTS.md#reproduce) results. Verify the CSV aligns with all repeated decisions and site copy. Keep the simulated 0.90 result labeled.
- [ ] Build the site locally. Check the headline, both result tabs, all eight service comparison states, deep links, CSV download, mobile tables and keyboard controls. Verify the release contains no private notes, local endpoints, working records or contact drafts.
- [ ] Decide on a version and release surface. Repository push, package publication, website deployment and individual outreach are separate actions. Check publicly accessible links after an authorized release, before sharing a follow-up.
- [ ] After release, document what a new user could reproduce, where they got stuck and what data they were willing to bring. Choose the next pilot based on that evidence.

Track implementation items in the [backlog](../TODO.md). Add new findings to the [experiment log](EXPERIMENT_LOG.md). A promising idea becomes a claim only after its own test.
