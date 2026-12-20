---
title: "How JJM chooses a model"
description: "Follow one support ticket from a small model to a larger one, then preview the same choice on your own machine."
order: 2
---

A customer writes, “I was charged twice.” You want that message to reach billing. A second customer writes, “The app froze while I paid and now there are two charges.” Is that a billing issue or a technical problem?

1. **Start small.** A model trained on your past tickets picks a team. Familiar wording can be enough.
2. **Ask for another opinion when needed.** You choose how strong the first answer needs to be. If it falls short, JJM gives the original ticket to a second model without showing it the first answer.
3. **Keep a record.** See which model made the decision and whether it passed your checks. If required information is missing, JJM can hold the case for a person. Your application decides what happens next.

## What do “small” and “larger” mean?

The small model in our tests learns word patterns from examples you’ve already sorted. The larger one, AutoTrust JEV, can weigh the wording of a question and the descriptions of your possible answers. Either can make mistakes.

Both can stay on hardware you control. Our small model ran on a standard processor, and the larger one ran on a MacBook over a private connection. A graphics processor is hardware a model can use. Cloud hosting is a separate choice. These tests needed no cloud service.

[See what changed on 240 news headlines](/news) · [Explore the incident results](/log-checks.html#public)

## Try it without a model server

From the [JJM repository](https://github.com/Catalyst-Forge-LLC/jjm) with Python 3.10+ and uv, run the offline demo.

~~~sh
uv run --extra text python examples/routing/demo.py
~~~

The demo trains a temporary small model on 20 fictional bulletins, then previews eight new ones. On the tested setup, the small model handled three and five would go to JEV. No bulletin leaves the machine. The temporary model disappears when the demo finishes.

## Choose a cutoff

JJM takes the highest weight the first model assigned to any answer. A score below your cutoff can trigger a second judgment. A score equal to the cutoff stays with the first model. Treat weights as ranking signals. A score of 0.70 does not guarantee 70% accuracy.

With 253 real incident updates we saw the following results.

| Policy | JEV calls | Labels matched |
| --- | ---: | ---: |
| Small model only | 0 | 224 |
| JJM chooses, below 0.70 | 58 | 244 |
| JJM chooses, below 0.90, simulated | 219 | 244 |
| Larger model only | 253 | 244 |

The 0.70 route fixed two direct JEV mistakes and introduced two others. Most updates named a phase. On 89 harder updates from six different providers the same route matched 54 labels, compared with 50 for direct JEV. Those results leave plenty of errors to review. A developer implementing the same policy independently can also save calls. JJM gives you the classifier, the checks and a record of each decision together.

## Preview your own referrals

The example configuration points to a dedicated demo artifact folder and a loopback JEV server. Fit the demo classifier once. The command promotes it in that demo folder.

~~~sh
uv run --extra text jjm --profiles examples/routing/profiles.json fit --profile cpu --criterion examples/routing/criterion.json --examples examples/routing/train.jsonl --label-source synthetic --promote
~~~

Now preview the cutoff. The toy model needs a different threshold from the larger study. Try changing 0.40 to 0.50.

~~~sh
uv run --extra text jjm --profiles examples/routing/profiles.json route --request examples/routing/request.json --to jev --below 0.40 --examples examples/routing/test.jsonl --labeled --preview
~~~

Look for `summary.paths.preview`. These are the cases that would reach the second profile. Preview reports their status as `hold`. Accuracy covers passing decisions only.

Did the cutoff catch the right mistakes? In our demo, `summary.primary_errors` was 2 and `summary.primary_errors_referred` was 1. The small model kept one of its mistakes. Run live with labels to find out how often JEV fixes a mistake or introduces a new one.

## Go live deliberately

Configure the [pinned JEV model](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/AUTOTRUST.md) and check that its endpoint is authorized to receive the complete state, evidence and question. Remove `--preview` for a live route. If you already have labels, keep `--labeled` to count fixes and regressions.

The second model gets the original inputs without the first answer. Any failed requirement stops that stage. If the second model fails, JJM keeps the failure visible and withholds the decision. Only consume the top-level selection when `status` is `pass`.

## Know when to keep it simple

Use a deterministic rule when it fully answers the question. Use one model if you have no suitable training data or need that model’s judgment on every case. Use routing when you can measure which work a smaller model handles well. For a second opinion on every eligible answer, use [the cross-check workflow](https://github.com/Catalyst-Forge-LLC/jjm/blob/main/docs/CHECKS.md).

[Start with your own CSV](/#try-your-own-csv) · [How the small model works](/tfidf) · [Inspect the public results](/log-checks.html#public)
