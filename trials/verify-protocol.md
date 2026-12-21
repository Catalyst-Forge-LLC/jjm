# Can JJM anticipate changes and spend human checks on costly mistakes?

Freeze before scoring. This is a prospective comparison on a retrospective archive. The [previous trial](../docs/EVIDENCE.md) found that extra text could make a mistake more confident. Keep two decisions separate. Which paragraph should JEV read after its first answer? Which answers should a person then verify?

## Sample

Use the [frozen group and passage manifest](verify-manifest.json) for four different sections of English Wikinews. Exclude groups containing any earlier target. Group related titles before splitting. Use earlier records through 2013 to fit the two small classifiers, 2016–17 to learn from JEV's behavior and 2019 onward only to test. Require the previous snapshot digest, membership, rendered inputs and excerpt identities before inference. One group contributes one latest representative. A story with no eligible text stays in the sample with its title decision. No balancing, private records, external evidence searches or publication. The source is [MegaRhyme’s archive](https://www.megarhyme.com/blog/wikinews-dataset/) by Wikinews contributors under [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). Group, shorten and fingerprint evidence. Do not send the category, date, reference, candidate scores or previous answer to the model.

Freeze the two budgets at **20 separate rereads and 20 human reviews for 198 articles**. Do not count a second answer as an independent test case. The prior articles informed this design. New topics, period and distribution preclude a head-to-head comparison with past scores.

## Collect potential answers

Use the same pinned AutoTrust JEV, question, wrapper and private server checks as the previous evidence trial with the new four option descriptions. Fit small TF-IDF title and lead models using the existing settings on the earlier pool only, excluding all copies of duplicate rendered training inputs for each fit. Fall back to titles for missing training leads. One BLAS/OpenMP thread.

For calibration and then test, measure a complete title pass followed by one independent read per eligible paragraph, up to the first five, within the same article. Vary order by fixed hash. Each read sees title plus **one** paragraph in a new request. Cap at 320 characters of prose with the new heading checks. The full matrix gives answers for alternatives that are hidden at decision time. Measure one more matched test title pass without new information to detect spontaneous changes. Stop on any partial, failed, late, unpinned or rejected response or competing loaded model. Log progress and preserve failed attempts.

## Learn on the earlier period

No threshold or hyperparameter search. Fit three fixed L2 logistic models (C=1, at most 1,000 iterations, no class weights, unscaled features, constant fallback for a single observed class). Each eligible calibration paragraph contributes one example. The features available before rereading are JEV's top weight and gap on the title, the small title model's gap and support for JEV’s choice, the passage model’s weight for that choice, its best rival's weight, its gap, disagreement indicators, support for JEV’s runner-up, the signed challenge, interactions with title uncertainty and paragraph position. A challenge is the highest rival weight minus the weight on JEV's first answer. Use no test tag or unrequested JEV paragraph output to choose.

1. Predict any switch, including one wrong answer changing to another.
2. Predict the three paired outcomes of gain, loss and neither. Rank by expected net gain, probability of a fix minus probability of a regression.
3. Estimate final error risk for verification. Use the first and last JEV top weights and gaps, changed-answer flag, margin shift and final section indicators. Train on titles and each reread of calibration stories. On one-call paths the first and last answers are the same. This stage never sees candidate answers that the policy did not request.

## Compare actual choices

| Path | First decision and access | Second decision |
| --- | --- | --- |
| T | JEV on each title | None |
| A | Previous selector, small title score below 0.70 opens a body and picks the largest passage gap between the small model's two favorite sections. One JEV call with the resulting input | None |
| M | JEV on each title, open the 20 smallest gaps with an available lead | First passage |
| D | JEV titles, screen all bodies locally | Strongest challenge |
| C | Same screen | Highest probability of any change |
| G | Same screen | Highest predicted net gain |

For D, C and G take each article’s best passage and reread the top 20 articles by that score, even if some values are negative. Break ties by earliest line then lowest article ID. Accept the new answer when requested. Compare first, random, strongest challenger and learned choices on the same stories as well as at fixed budget. Report beneficial, harmful and wrong-to-wrong changes separately. Check how well pre-read scores rank changes and beneficial changes across all pairs, including the empirical base rates. Report an unattainable hindsight upper bound.

Use the first paired measurements for the primary comparison. Confirm G with a real second pass, reusing the repeated titles as its starting decisions, scoring and issuing only the selected second requests. Keep this result separate. Report disagreements, failures and all calls, including setup work outside a deployed batch.

## Human review

Within **each identical set of final answers**, compare the prior mixed queue (16 narrowest gaps and four wider-gap spot checks), pure smallest gap, highest estimated error risk and highest expected minutes saved. Evaluate the first 20. Compare to expected random coverage and show how many misses remain outside. For a separately labeled consequence scenario, mark the first rounded 20% of rows by fingerprint of ["priority", article ID] as higher impact before looking at outcomes. This simulates front-page placement independent of the labels. Value ranks by expected repair effort avoided less inspection and correction effort, including newly introduced errors, under 15 minutes per priority miss versus 3 otherwise. Never assign priority from a hidden correct tag.

Keep the [earlier assumptions](desk-protocol.md). Inspection takes 15 seconds, a change takes 30 seconds, reviewers fix 80% of mistakes they see and spoil 2% of correct reviews. Flat repair costs 180 seconds per remaining error including spoils. Report estimated final matches **before later repair**, review work, later work, and serial time with no overlap. Also show no review, perfect review, repair and retrieval sensitivity. No human timings or severity measurements are available.

Primary comparison G with learned risk against T with the prior mixed queue. Compare G with A, G vs C for useful change and risk vs mixed and pure gap on the same answers. Test value against risk under the priority scenario. Advance a combined policy for study only if it saves modeled total time and produces at least as many expected post-review matches as both T and A with mixed queues. Report paired descriptive uncertainty by resampling test articles, 5,000 draws, seed 20261220. No generalization or safety claim.

The timing model adds measured per-request times, in-memory extraction, necessary local scoring, selection and queue construction. Exclude calibration, initial validation, file I/O, fitting, warm-up and research-only alternatives from warm scenario times. Report those separately where timed. Inputs are already in memory, so add any extra article access delay explicitly. Reranking may cost more than the requests it saves.
