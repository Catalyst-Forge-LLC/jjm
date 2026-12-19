# JJM and AutoTrust JEV on 90 fresh claims

**AutoTrust JEV was right on 88 of 90 cases. JJM’s plain profile got 80 right. The default profile got 74.** This is a small synthetic comparison of configured systems. It cannot establish a general ranking or isolate the effect of the runtime from the underlying weights.

[Open the interactive report](../site/static/judges.html) by downloading the HTML. Select **Both wrong**. A cart was wheeled out before a meeting, and a key was returned before the meeting. The record does not establish which happened first. Both primary judges endorsed the claim that the key came back later. AutoTrust placed this mistake first for review. JJM plain placed it twenty-third.

## Results

Each system judged the same 90 records, one claim per record. There were 30 claims per verdict. Each review queue had capacity for nine decisions. The table reports actual errors present in those queues. No reviewer intervened.

| Configuration | Correct | Supported | Contradicted | Unresolved | False endorsements¹ | Errors in review | Errors left |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JJM plain · Qwen3-4B | 80/90 (88.9%) | 28 | 27 | 25 | 4/60 | 5/9 reviews | 5 |
| AutoTrust JEV | 88/90 (97.8%) | 29 | 30 | 29 | 1/60 | 2/9 reviews | 0 |
| JJM default · Qwen3-4B | 74/90 (82.2%) | 27 | 24 | 23 | 5/60 | 6/9 reviews | 10 |

¹ A false endorsement means predicting supported on a contradicted or unresolved claim. The three verdict columns are correct predictions out of 30.

The primary pair agreed correctly 79 times and agreed incorrectly once. Of the ten disagreements, AutoTrust alone got nine right and JJM plain alone got one right. On case 41 the claim was **that two sources disagree** about a gate’s color. Red in one source and green in another settle that question, even though the actual color is uncertain. AutoTrust answered unresolved. JJM plain answered supported.

The two JJM profiles shared 71 correct answers. Plain repaired nine misses and introduced three. The differences are specific to this checkpoint, prompt and test.

| Topic | JJM plain correct | AutoTrust correct | JJM default correct |
| --- | ---: | ---: | ---: |
| Corrections | 14 | 15 | 14 |
| Plans | 14 | 15 | 14 |
| Attribution | 15 | 15 | 12 |
| Quantities | 12 | 15 | 14 |
| Timeline | 10 | 14 | 9 |
| Conflicting sources | 15 | 14 | 11 |

Each topic has 15 cases. Only one case was in both primary review queues. Ranking a model's own errors and detecting disagreement are different jobs. Choosing every disagreement would have left the shared mistake unexamined.

## What to improve

Five of JJM plain's ten misses concerned time. Three concerned quantities. A specific failure on case 45 stands out. The record says 19 sites were confirmed active. The claim says at least 20 were confirmed. JJM plain endorsed it with a margin above 0.9999 and put it 73rd in line for review. A high margin did not make this answer reliable.

A promising next experiment is to check explicit numerical bounds, then distinguish ordered events from two events that merely share a deadline. Use these misses for development. Freeze new paraphrases and controls before testing the change, and measure false endorsements and newly introduced errors. Test another domain with human-labeled outcomes.

## Method and limits

The [protocol](../trials/paired-protocol.md), [cases](../trials/paired-cases.jsonl) and [runner](../trials/paired.py) were committed at `9dcded2` before scoring. A local Qwen4 drafted 60 records. The evaluator edited ambiguous prompts, added 30 and checked labels. Qwen4 then read the shuffled questions without seeing the answer key. The same drafting model is not an independent human annotator. Excluding the three cases it disputed before the run, numbers 18, 48 and 87, leaves 79/87 for plain, 86/87 for AutoTrust and 72/87 for default. The primary result includes all 90.

A model in the Qwen family helped draft cases and other Qwen models were evaluated. Synthetic labels, repeated themes, possible ambiguities and common phrasing limit generalization. There is no claim of statistical independence or out-of-domain performance. This test is separate from the 72-claim rendering experiment. Do not pool those results.

* JJM ran [two offline Qwen3-4B profiles](../trials/assertion-profile.json) on CUDA using bfloat16 and the AnyJev permutation readout. Both received the claim as the assertion criterion. The plain profile supplied the explicit three-way wording.
* AutoTrust ran through Ollama 0.40.24's System One choice interface on another machine. The runner checks the installed model digest. It supplied the same record, claim, verdict descriptions and question wording as JJM plain. The runtimes control their own internal formatting. Only the local JJM default uses the original assertion wording.
* Every call saw one record and one claim with no reference label. The score is the largest weight minus the second largest, sorted separately within each system. The report never treats the weights as calibrated probabilities. Each method had one unrelated warm-up and 90 single-case calls. Timings in the JSONL include different hardware and transport paths, so they do not support a speed ranking.
* The [saved predictions](../trials/paired-results/) include all choices, weights, revisions, elapsed times and the ordered dataset fingerprint. The [report CSV](../examples/paired.csv) contains the label, record, claim, topic, choices and derived margins. Case numbers are one-based data rows. In this file the header adds one to the physical CSV line number.

## Reproduce

The report needs no model installation or scikit-learn. From the checkout with uv, use the following command.

~~~sh
uv run jjm report examples/paired.csv --model "JJM plain" plain plain_gap --model "AutoTrust JEV" jev jev_gap --model "JJM default" local local_gap --slice topic --title "90 synthetic claims" --include-text
~~~

To rebuild the CSV from saved raw outputs, choose a new output path.

~~~sh
uv run python -m trials.paired merge scores.csv --inputs trials/paired-results
~~~

For a new inference run, use the exact cached local checkpoint and a compatible GPU. Create a new empty output directory under `runs/` and ensure the separate Ollama service already has the pinned AutoTrust model installed. Change the loopback address for a dedicated private server. The JEV command sends the frozen synthetic records to the specified service. It never reads your own CSV or discovers hosts. Check capacity before running models on a shared machine.

~~~sh
uv run --extra hf python -m trials.paired plain runs/new/plain.jsonl
uv run --extra hf python -m trials.paired local runs/new/local.jsonl
uv run python -m trials.paired jev runs/new/jev.jsonl --ollama http://127.0.0.1:11434
uv run python -m trials.paired merge runs/new/scores.csv --inputs runs/new
~~~

Review each run before comparing. The script refuses incomplete or misordered input and mismatched case fingerprints. A new hardware or library configuration can change the scores.
