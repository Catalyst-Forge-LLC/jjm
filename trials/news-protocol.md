# News desk timing test · December 20, 2026

Can the same routing policy finish a batch faster than calling the larger model on every item? Record this design before scoring. Show accuracy and all three times, even if the small model alone wins or routing loses accuracy. No cutoff sweep.

## Frozen inputs

Use Fabio Gasparetti's [News Aggregator](https://doi.org/10.24432/C5F61C), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download [the archive](https://archive.ics.uci.edu/static/public/359/news+aggregator.zip) with SHA-256 `1f5f08691f0ce576cb0b5cfdbcb8c55e0ec14dda8f3e07933da72c500338845a`. Analyze only newsCorpora.csv. Keep headline text out of the repository.

* Split on July 1, 2014 UTC by the recorded timestamp. Drop whole story IDs spanning the boundary. Deduplicate nonempty titles globally in file order by casefolded whitespace-normalized text. Keep the first four unique titles per earlier story as the training pool. Use JJM's existing TF-IDF profile and usual internal holdout. No information from later stories in the fit.
* For later stories, keep the first surviving headline for each story ID. Take the first 240 in ascending SHA-256 order of the story ID. No label balancing. The larger model receives only a headline, a fixed question and the four options. JJM adds its usual state header on routed calls.
* Ask “Which section should publish this headline?” with business, science and technology, entertainment and health as the four options. Compare to UCI category tags. Report agreement, even on ambiguous stories.
* Use the original strict cutoff of 0.70 and the same pinned AutoTrust JEV as the public incident test. Stop on failures. No dropping slow cases, changing predictions or counting incomplete runs.

## Time boundary

Time full sequential batches in a warm Python process with a monotonic clock. Compare (S) JJM small classifier, (D) direct AutoTrust JEV on raw titles, (R) production JJM routing to the same JEV. Confirm the direct model pin before each batch. The production router also checks the pin per referral, on the clock. Include model communication, checks, scoring and decision assembly. Exclude input preparation, warm-up, output files and evaluation against labels. Record one-time fitting separately. Use an earlier title for warm-up. No application result cache.

Run S D R, D R S, R S D, using the same 240 cases in the same order per pass. Report all durations and the difference between median D and median R. Show the number of decisions that improved or regressed. If predictions differ between repeats, report that variation. This times a batch on one setup. It cannot establish general latency, energy, processing cost or human hours saved.
