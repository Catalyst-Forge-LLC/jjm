# jjm.dev

Public alpha page for [Just Judgment Machine](https://github.com/Catalyst-Forge-LLC/jjm), built with [FilePress](https://getfilepress.com).

The [homepage](pages/about.md) compares elapsed time on news headlines with calls avoided on service updates. These are separate studies. The first card shows a middle batch time from [nine timed passes](../trials/news-results.json). The [timing page](pages/news.md) shows every run. Recompute the results with `uv run python -m trials.news_scores`. The [Wikinews follow-up](../docs/WIKINEWS.md) adds eleven measured passes, a second CSV and the matched direct control on the timing page. Run `uv run python -m trials.wiki_scores` for that study. No inference is needed.

The [review calculator](static/desk-costs.html) compares all six paths in the [105-article study](../docs/DESK.md). The [CSV](static/benchmarks/desk-decisions.csv) contains all 18 timed passes. Use `uv run python -m trials.desk_scores --calculator new.html --csv new.csv` with unused paths to reproduce both. The personal timing exercise and response files stay outside the site.

The [evidence selector](../docs/EVIDENCE.md) adds a [six-way calculator](static/evidence-costs.html) with retrieval delay and [19 passes](static/benchmarks/evidence-decisions.csv) to the news page. Rebuild from the saved log with `uv run python -m trials.evidence_scores --calculator evidence.html --csv evidence.csv`. Keep the separate story viewer under the ignored runs directory.

The [verification study](../docs/VERIFY.md) adds [review priorities](static/verify-costs.html) and [all six decision paths](static/benchmarks/verify-decisions.csv). Rebuild with `uv run python -m trials.verify_scores --calculator new.html --csv new.csv`. Only the local viewer includes article text. Keep it in `runs/`.

The [rule approval study](../docs/RULES.md) adds an [approval and reuse calculator](static/rules-costs.html) and [decision export](static/benchmarks/rules-decisions.csv). Rebuild with `uv run python -m trials.rules_scores --calculator rules.html --csv rules.csv`. Keep all three article review sheets and any human decision files local.

The [correction study](../docs/FEEDBACK.md) adds an [interactive timeline](static/feedback-costs.html) and [414 block means](static/benchmarks/feedback-blocks.csv). Rebuild with `uv run python -m trials.feedback_scores --viewer costs.html --csv blocks.csv`. The separate `--cases` output includes source headlines and belongs under the ignored `runs/` directory.

The [first-match study](../docs/RECALL.md) adds [approval delay and reading costs](static/recall-costs.html) and [322 block summaries](static/benchmarks/recall-blocks.csv). Rebuild with `uv run python -m trials.recall_scores --viewer timeline.html --csv blocks.csv`. The separate case history includes source headlines and stays under `runs/`.

The expandable service comparison covers two samples and four policies. Only the 0.90 result is simulated. Check all eight against [the public study](../docs/PUBLIC-INCIDENTS.md) when updating the numbers. The [walkthrough](pages/routing.md) uses the same offline demo as the [CLI and Python guide](../docs/ROUTING.md).

```bash
pnpm install
pnpm dev
pnpm build
```

## Deploy (Cloudflare Pages)

```bash
pnpm ship
```

That builds this folder and uploads it to the Pages project `jjm`. Attach **jjm.dev** to that project. One pipeline only.

## Benchmark publication

The report is in pages/routing-benchmark.md and the CPU guide in pages/tfidf.md.
Both are linked from the site and the repository README. Published downloads live in static/benchmarks.

Rebuild the downloads with Python, without model downloads or inference:

~~~sh
python scripts/package-benchmarks.py
~~~

This verifies the immutable benchmark's 78 manifest entries and archives an
explicit allowlist from the tested CPU-backend commit. Update that pinned commit
only after rerunning integration checks. Keep original baseline results separate
from later configurations. The archive checksums are published beside the ZIPs.

## Code styling

All code blocks share the palette, typography, and overflow rules in theme.css.
Keep syntax colors in the --code-* variables there; they are independent of the
page's light palette and the operating system's theme. Hand-authored snippets
use the same hljs-* token classes as FilePress's fenced Markdown blocks. The
snippet wrapper adds only its label and border, not another code style.
