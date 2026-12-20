# Try JJM on a CSV

Start with a question you can check. If a team can reread one message in ten, which errors would that bring to its attention? JJM ranks close calls first, measures the mistakes in that queue and shows the mistakes still outside it. It uses your final labels as the reference. A disagreement can also mean the label deserves a second look.

## Run it

In the repository with Python 3.10+ and uv, run the following against a UTF-8 CSV with a header.

~~~sh
uv run --extra text jjm report tickets.csv
~~~

With `jjm-engine[text]` already installed, use `jjm report tickets.csv`. The first uv run may fetch package dependencies. The command fits on CPU without language model weights, accounts or network services. The generated HTML needs a browser with JavaScript enabled and works offline.

Open **tickets.jjm.html** next to the input. A repeat run creates `tickets.jjm-2.html` and so on. Supply `-o review.html` for a specific new path. An existing file is preserved. The terminal prints JSON with the actual path, counts for the initial budget and any warnings. Invalid input exits 2 and execution failures exit 3.

### A sample you can show

~~~sh
uv run --extra text jjm report examples/bike-shop.csv --include-text --title "Bike shop · Fictional data"
~~~

The [sample CSV](../examples/bike-shop.csv) has 192 fictional customer messages. A local Qwen4 model drafted the messages, which were reviewed and edited before scoring. Each category has 48 examples. No calls to Qwen4 are made by the report command.

The [saved report](../site/static/bike-shop.html) used Python 3.12.13 and scikit-learn 1.9.1. At 10% the review queue held 10 of 22 errors in 19 cases. Seven of the 12 misses were appointment or pickup requests. Click **Bookings**, then switch to **Widest gap first** to inspect them. This is an illustration using generated data. It does not measure performance at a real shop.

To refresh the local site's sample, generate the report at a fresh path with the exact title above. Check the results and confirm the input is the fictional CSV before replacing `site/static/bike-shop.html`. Private reports do not belong under the site's static directory.

## Input options

Use one row per decision. Quote fields containing delimiters, double quotes or newlines according to CSV rules. The reader accepts comma, tab or semicolon separators, UTF-8 with or without a byte order mark, and blank lines between records. For example, these are the first few rows of a larger file.

~~~csv
message,label
"Please move Thursday's appointment to Friday",Bookings
"Do you stock this tire in 35 mm?",Parts
"My front wheel wobbles, can you check it?",Workshop
~~~

| Option | What it does |
| --- | --- |
| `--text description` | Use one column available at decision time. Common names include message, text, ticket, body and description. |
| `--label team` | Use the known final outcome. Common names include label, team, category, intent and actual. |
| `--group customer_id` | Keep records from the same customer, case or thread out of one another’s training folds. |
| `--time created_at` | Hold out the latest fifth by ISO date or timestamp, keeping identical times together. Naive dates use UTC. |
| `--prediction predicted --margin gap` | Audit existing predictions with their numeric ranking scores. No fitting, group or time split. |
| `--review-percent 15` | Start at this whole percentage from 0 to 100. The default is 10. |
| `--include-text` | Embed original messages, including all scored rows even when hidden by filters. |
| `--title "Weekly review"` | Display an optional report title. The filename is omitted by default. |
| `-o path.html` | Choose a new HTML file in an existing directory. |

Header matching ignores case. Select columns explicitly when multiple names match. Label values are case-sensitive. Required values must be present. Errors identify physical CSV lines, including the header and blank lines. Check that a quoted multiline field starts on the reported line. Unselected columns never reach the classifier.

### Evaluate future messages

~~~sh
uv run --extra text jjm report history.csv --text subject --label team --time created_at --group customer_id
~~~

Use a chronological split when messages change over time. JJM trains on earlier rows and scores later ones. The test period expands if the boundary splits identical timestamps. Earlier rows connected to the test group are excluded. A very small history, one date for all rows, or a category seen only late can leave too little training data. Inspect the dates and gather more history.

### Audit existing predictions

~~~csv
actual,prediction,margin
Bookings,Parts,0.08
Workshop,Workshop,0.45
Parts,Parts,0.24
~~~

~~~sh
uv run jjm report scores.csv --prediction prediction --margin margin
~~~

Supply a numeric value in [0, 1] where lower means review sooner. The gap between the top two weights is one choice. The saved-score path needs no scikit-learn. JJM never changes the predictions. It includes every supplied decision, even repeated ones. Use a separate, held-out queue and a common score scale. Check who supplied the labels and whether the score was available at decision time.

The [regression test](../tests/test_report.py) converts the [historical eight-team predictions](../trials/routing/results/tfidf-backend-20261015/predictions.jsonl) into these three columns and checks all 101 budgets against the [recorded curve](../site/static/review-curve.json). The source is [PolyAI Banking77](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data), CC BY 4.0, with the [eight-team mapping and study limitations](REPLAY.md#the-banking77-run).

## Compare models

Start with one complete row per case. Align exports by a stable case ID first, verify the known answer and rule out duplicate joins. Pairing is by row. The tool cannot tell whether separate prediction columns were joined correctly. Use a unique prediction and score column for each model.

~~~csv
actual,topic,first,gap1,second,gap2
approved,renewals,approved,0.55,declined,0.12
declined,appeals,approved,0.41,declined,0.78
~~~

~~~sh
uv run jjm report paired.csv --model First first gap1 --model Second second gap2 --slice topic
~~~

Repeat `--model NAME PREDICTION SCORE` two or more times. Quote names with spaces. Use scores between zero and one, with the lowest values first for review. Scores are ranked separately. Missing predictions or invalid scores stop the run instead of dropping paired cases. Saved comparisons need no classifier or live model. Omit `--prediction`, `--margin`, `--time` and `--group` in this mode. An optional `--slice` column supplies up to 100 groups. Use `--label` or `--text` for custom column names and `--include-text` only for messages you want embedded.

* Select any two models. The headline compares correct counts before review. **Both wrong** includes different wrong answers. **Same wrong answer** isolates matching errors. Click the outcome counts to inspect cases.
* The review slider applies the same capacity to both models. Each selects its own rows. Exact ties can cause the two actual queue sizes to differ. Changing filters does not change the full review queues. The line export follows the active filter. Choose a model's review queue and clear any group restriction to export all its review lines in rank order.
* The optional cost scenario applies your cost per review to the actual number selected and your cost per missed error to errors outside the queue. It assumes reviewers fix every flagged mistake and introduce none. It excludes model costs and makes no savings claim.
* The CLI prints aggregate results for all pairs. The browser exports the selected pair and group counts. Neither export includes source text. Model names, labels and groups can still reveal sensitive information.
* The [90-claim example](PAIRED.md) includes former model outputs, a frozen scoring protocol and known limitations. It tests only this particular exercise.

### Measure a backend change before adding checks

[Open the offline log experiment](../site/static/log-checks.html) after downloading it. From a checkout, build the same self-contained HTML from saved results without running either model.

```sh
uv run python -m trials.log_report --out study.html
```

The report opens on the [synthetic incident review](INCIDENT-TRIAL.md). Open `study.html#incident-14` for a specific error, `study.html#public` for the [two public cohorts](PUBLIC-INCIDENTS.md) or `study.html#upgrade` for the [backend comparison and direct JEV control](LOG-TRIAL.md#what-did-jev-do-on-its-own). Each view exports its own summary. The optional evidence exports include the synthetic examples. The public study omits the actual bulletins.

To create just the standard two-configuration comparison from any compatible CSV, run the following command.

```sh
uv run jjm report examples/log-comparison.csv --model "AutoTrust JEV" jev jev_gap --model "Qwen3-4B" default default_gap --jjm-baseline default --check-answer verifier --check-context "Both versions judged the same 24 synthetic claims about event order and quantities. These scores come before any review." --slice topic --title "JJM backend upgrade" --include-text
```

The report compares original JJM with JJM backed by AutoTrust JEV on the same 24 synthetic claims. Choose **7 newly correct** or **3 newly wrong** and use **Next** to inspect the claims, records and answers for both configurations.

**Explore review settings and all cases** opens a separate simulation. It uses the two displayed configurations, so the second opinion is the original Qwen3-4B setup. The [development trial](LOG-TRIAL.md) used different instructions for its second opinion. To reproduce that analysis, add `--model "Qwen3-4B (revised instructions)" plain plain_gap` directly after the AutoTrust model in the command above. The headline always compares the first model with the specified original. Review settings leave those scores unchanged.

For your own JJM experiment, put the new configuration first with `--model`. Pass the original configuration's prediction column to `--jjm-baseline`. That column must belong to a later `--model`. The first two models form the initial pair for review. Only use this option for configurations run through JJM. Omit it for general comparisons.

For your own CSV, `--check-answer COLUMN` takes one independently derived verdict per row in the same vocabulary as the predictions. A separate header is required. Never copy the answer key into this column or use a verifier that saw the labels. Use `--check-context` to describe the backends and the verifier in the report. The simulator holds the primary answer whenever an enabled check gives a different answer. It only uses the known label to count errors. It assumes complete judgments and omits unavailable checks, timeouts and other operational gates. The review budget below it measures a separate, score-ranked queue. HTML embeds the verifier's answers even with message text hidden.

## Read the report

1. Move the slider or click the chart. JJM rounds the review count down and leaves a tied group outside if the whole group cannot fit. The highlighted percentage is the share of all errors in review. The dashed comparison is the expectation for a random sample of the same actual size.
2. Check the errors outside review. The shortcut finds the first whole-percent budget containing at least 80% of the mistakes on these rows. That is a retrospective observation. It cannot promise the same coverage on tomorrow's queue.
3. Select a **known** category to see what the model confused it with. The budget stays global. **In review** includes correct decisions too. **Missed errors** are mistakes outside review. Changing the sort order changes only the display.
4. **Full review list** exports original CSV line numbers in review order across all categories. Use them with the unchanged source. **Export summary** saves JSON with aggregate counts and category names. It omits messages, line numbers, column headers and title. Check whether category names or small counts themselves are sensitive before sharing.
5. For new cases, keep ordinary approval checks in place. The report does not correct errors, send messages, promote a classifier or change live policy. Use [replay and queue](REPLAY.md) with a configured JJM profile for policy-aware decisions.

## How the experiment works

The fitting path accepts two to 26 categories with at least three distinct messages each. Labels must be at most 120 characters. Duplicate messages normalized for Unicode, case and whitespace count once. The first occurrence is retained, earliest by time with `--time`. Conflicting duplicate labels block fitting. Messages with the same normalized text after replacing digit runs belong to the same group. Explicit groups connect transitively. Paraphrases can still leak across folds. Group related examples and check any answers embedded in text.

The default is up to five deterministic stratified folds, reduced for small categories or few groups. Connected examples use grouped folds. Each scored row was excluded from the model that scored it. Every training partition must retain at least two examples of every category. Training uses JJM's CPU TF-IDF vectorizer on the selected text alone, with words and word pairs, at most 60,000 features, and logistic regression. Vocabulary and model are refitted inside each split. No head persists. Results from different folds are pooled by margin. An independently fitted production model may rank cases differently.

The report runs in memory. The HTML contains row-level outcomes, labels, line numbers, scores and column names even when message text is omitted. Keep both files local. The browser loads no fonts, analytics, scripts or data from external services.
