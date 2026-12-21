# Do individual corrections turn into reusable rules?

Freeze this design before any new predictions. [The prior study](../docs/RULES.md) could inspect historical labels in bulk. Here the learner must earn its evidence from simulated edits over time. No human review log or actual approval is assumed. Nothing changes in the production router.

## Workload and models

Use Fabio Gasparetti's [News Aggregator](https://doi.org/10.24432/C5F61C), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Ordered inputs](feedback-manifest.json) have fingerprint `c23418618a886f78ad2b1c31b8d3b5068aed0ee9b52a8650c311f8f87a0ef819`. Reproduce the [earlier split](news-protocol.md). Drop whole story IDs crossing July 1 2014 UTC, normalize and deduplicate titles globally. Use at most four earlier headlines per training story. Exclude the first 240 later story IDs used previously. Take one title per remaining story in recorded time order with ID tie-breaks. No retuning or dropping failures. Only public headlines, question and four options reach the designated private JEV server. Keep the model pin, guard and original JJM wrapper. Stop on failed, rejected, late or unpinned answers.

Study the previously promising small classifier first. Measure one full unchanged title pass for it and one for AutoTrust JEV. Also replay JJM's existing route from the paired predictions, calling JEV below 0.70 top weight. Charge the underlying predictions actually used. Policies operate after the title answer and reuse it. No claim of live routed latency. Keep cold fit, warm-up and offline evaluation separate from warm serial totals.

## Clock and feedback

Process all 1,143 articles in 22 blocks of 50 and a final 43. Within each block, first commit all decisions and review the smallest original gaps, five per full block and four in the last. Queue membership never changes within a model. Before any feedback for a block, record rule matches, changes, mistakes and which would escape review. Pay 15 seconds per inspection and 30 per change. A reviewer fixes an error with probability 0.80 and spoils a correct answer with probability 0.02, choosing the best ranked other option. Use paired deterministic draws by story and seed, 200 simulated reviewer histories (0–199). These remain the same 1,143 cases, not extra observations.

At block end, only the checked final labels become visible. They can be wrong. Each residual error costs 180 seconds of later repair, including every spoiled answer and missed error. In the primary scenario the corrected label comes back after **two more full blocks**. It replaces the earlier assessment of that story. Charge repairs even at the end of the stream when they cannot inform another decision. A limited-feedback sensitivity withholds those labels but still charges for the work. Never teach from unreviewed silent successes or count two corrections of the same story as two votes. Include reviewed confirmations and observed reversals as evidence against bad rules. Never send a tag or a future score into selection. All label access for grading and feedback simulation is outside the learner.

## Candidate rules

Use the original section, its runner-up and a narrow top-two gap below 0.50. For each alternative section try the runner-up alone, single title words of four or more letters, at least one or two distinct words associated with that section, or the runner-up with an associated word. Try with and without the narrow-gap condition. Association requires at least five earlier training stories and at least 70% of those votes for the section, once per story per word. No lead text or article identifiers as features. Templates are specified in advance, individual candidates come only from observed corrections to the original answer.

Track all matching exposures including unlabeled cases. Each observation can contribute at most one fix to the original answer, one loss, or neither. Require an actual change from the original answer in the feedback history to initiate a proposal. Do not use confirmations of the learner's own overrides as new correction evidence. Screen using currently available evidence only. Rank by descending net supported fixes, more fixes, fewer exposures and stable condition order. Submit at most one previously unsubmitted rule at each block end except the last. Assume simulated acceptance of the policy's proposals at 60 seconds each. Unselected candidates cost machine work only. Changes start next block. Apply original conditions only, never cascade, and preserve the original on conflicting recommendations. A retired rule cannot return. Charge 30 seconds to inspect a withdrawal. Preserve individual rule histories for audit.

| Policy | Promotion and retirement |
| --- | --- |
| Base | No learning |
| Eager | One observed correction suffices. No retirement |
| Checked | Supporting corrections from at least two different blocks, at least half of all triggers fixed and three fixes per observed loss. No retirement |
| Guarded | Checked with withdrawal after the first observed return to the original answer on a changed story |
| Limited | Guarded with only the review feedback available |
| Frozen | Guarded through block 11, then leave rules unchanged for blocks 12–23 |

## Decision and costs

Primary comparison is guarded vs base on the small model. Compare with eager, checked, limited and frozen on that same stream. Report the other two models as controls. Evaluate accuracy before and after inspection, before later repairs. Show errors inside and outside the queue, useful and harmful changes, proposal volume, retirements, cumulative savings, human time and serial totals with no overlap. Include inference, feature preparation, matching, updating and ordering where applicable. Exclude archive and file access, simulated human response generation and research scoring. Show sensitivity to later repair costs and the availability of feedback. Quantify paired variation across reviewer histories and distinguish it from uncertainty on new stories. No forecasts of future performance from repeated simulations.

Require positive mean serial and human savings, improved expected post-review agreement and fewer unreviewed errors before suggesting a guarded pilot on the primary path. Require an advantage in the second half over frozen rules before recommending continuous updating. Report harmful changes even when the net effect is helpful. No activation or human-approval claim.
