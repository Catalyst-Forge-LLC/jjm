# JJM origin journal

What should an application get back when all it needs is a judgment? A support system needs a team name. A task tracker needs to know whether the evidence shows the work is done. The person using either one needs a way to discover a bad call.

## September 28, 2026 · The first working judgment

Reconstructed from the [architecture brief](docs/PHASE_1_BRIEF.md) and commits `3efebef` and `5bcefe7`. The first implementation put a strict contract around a local readout. An application supplied the snapshot and the choices. The runtime returned a result the application could check. The first GPU trial revealed how easily a small detail could influence the answer. Printing an empty evidence section nudged the model toward uncertainty, even when the snapshot settled the question. The renderer learned to leave that empty section out.

## October 15, 2026 · A cheap baseline earned its place

The [routing study](site/pages/routing-benchmark.md) found that a CPU classifier using words and word pairs was competitive on familiar support categories. Commit `6adf62d` made it a supported option. The project could let an application keep its checks while changing the way a judgment was made.

## December 18, 2026 · What will a reviewer actually see?

The CPU model got 2,950 of 3,080 tickets right. That left 130 mistakes somewhere in a queue thousands of tickets long. If someone has time to check only one ticket in ten, where should they start?

The first 308 tickets in order of smallest margin held 92 mistakes. In our ten-ticket tutorial the same idea missed the only error. Both observations belong in the story. Developers can now [replay their labels and build a queue](docs/REPLAY.md) before handing real work to a model.

A parallel [assertion trial](docs/ASSERTIONS.md) improved the score by changing the way a claim was presented. A corrected schedule still fooled it completely. The next question is whether a reviewer can reliably spot the confident errors that survive both a good model and a good queue.

## December 18, 2026 · One file makes the experiment portable

The routing study had a convincing result, but repeating it meant understanding a policy template, a profile and several commands. Could someone bring a CSV and see their own difficult decisions before learning any of those things?

The [offline report](docs/REPORT.md) now learns from labeled rows or reads an existing model’s predictions. Replaying saved Banking77 predictions reproduced all 101 budgets. A fictional [bike shop](examples/bike-shop.csv) made the value of inspecting misses visible. At 10% review, seven of the twelve missed errors were booking requests. The interesting next test is whether an actual shop would send those requests to a different person and save time by doing so.

## December 18, 2026 · A shared mistake in two very different queues

A cart went out before a meeting. A key came back before the meeting. Which happened first? Neither record says. In the [90-case comparison](docs/PAIRED.md), AutoTrust and the JJM plain profile both endorsed a specific order. AutoTrust placed that mistake first for review. JJM put it twenty-third.

AutoTrust led the trial. The new [paired report](docs/REPORT.md#compare-models) lets a developer open that one shared error, inspect both verdicts and move a slider to see when each review process would have exposed it. The next question is how to spot confident errors about times and quantities before they reach someone else.

## December 19, 2026 · Giving the winner a seat at the table

The model that led the first comparison became a [JJM backend](docs/AUTOTRUST.md). In the first live dispatch example it correctly identified the crates and rejected the claim that nineteen met a threshold of twenty. The same snapshot produced a pass for the cargo type and a hold for the threshold. That distinction is the point of JJM. Now what should happen when two models agree on a mistake?

## December 19, 2026 · Two judges missed the same ceiling

A press could produce at most nine sheets, a printer at most ten. Both models said there was too little information to tell whether they reached twenty. The exact counts were missing, but the ceiling was enough. The same thing happened with a question about event order.

On the [24 log cases](docs/LOG-TRIAL.md), checking the bounds and the timeline caught all five primary errors. Adding a second model held five more cases, all correct. The [interactive comparison](site/static/log-checks.html) lets anyone turn each requirement off and see which cases move. The next question is what that kind of precision buys on records supplied by an actual operator, including the records our small grammar cannot read.

## December 19, 2026 · What did the backend change for JJM?

The first report compared two judges without showing where JJM started. We went back to the same 24 frozen claims and scored the original Qwen3-4B configuration. It got 15 right, the plain wording got 16, and AutoTrust JEV with that wording got 19. The [revised comparison](site/static/log-checks.html) shows the seven gains and three regressions behind that net improvement. The surprise was that the old setup got the nine-plus-ten ceiling right. What kinds of claims should still go to that earlier configuration?

## December 19, 2026 · Which mistakes reach the next shift?

Direct JEV beat the upgraded JJM configuration on our 24 examples. Adding just JJM’s record header reproduced the two lost answers. That led us to [freeze a new question](trials/incident-protocol.md) before the next run. Given the same review budget, which mistakes would get through? On 36 synthetic incident claims both paths made the same seven mistakes. Ranking by score missed four. The local checks held all seven, and applying them directly to JEV tied JJM. [Claim 14](site/static/log-checks.html#incident-14) shows why. The model strongly backed a total above 100 when the two counts summed to exactly 100. How often could we catch something like that in records we didn’t write?

## December 20, 2026 · When can the model sit out?

The synthetic demo made the checks look compelling. On [253 later public updates](docs/PUBLIC-INCIDENTS.md), disagreements and score ranking each caught seven of nine errors in 31 reviews. The surprise came when a small classifier got the first chance to decide. It handled 195 updates and referred 58 to JEV. The total matched the provider’s tag as often as calling JEV every time. Two misses disappeared and two new ones took their place.

Most of those bulletins used the phase word, so we tried 89 from six other providers that never used one. Accuracy fell sharply for everyone. CPU-first routing still saved calls, but disagreement checks missed twice as many errors as score ranking at equal review count. Which local policy will keep working when a team changes how it writes?

## December 20, 2026 · A cutoff you can try before you trust it

The most useful part of the incident experiment lived in a trial script. To try the same idea on a different queue, a developer would have to rebuild it. We made [`jjm route`](docs/ROUTING.md) a command and a Python API. Preview shows which records would reach another model, even on a laptop where that model has never run.

The new path reproduced all 342 decisions and their call counts. The tiny [eight-bulletin demo](examples/routing/demo.py) taught a different lesson. Five records would have gone to JEV, yet one of two CPU errors would have stayed behind. We now show that number before the first live call. What should a team spend its next model call on?

## December 20, 2026 · Did it actually save time?

“CPU alone” sounded like a choice about hardware. Both models could run on equipment the reader already owned. The question underneath it was simpler. **Every model wants to answer your question. JJM helps you decide which model should.**

Counting calls was only half an answer, so we [wrote down the comparison first](trials/news-protocol.md) and timed a [news desk sorting 240 headlines](docs/NEWS.md). The small model alone finished in just over half a second. The larger one took about 69 seconds. Choosing between them took about 38 seconds and matched 10 more of the source categories than the larger model alone. The three timings varied, even though all the decisions repeated.

The fastest option was the one that made the most mistakes. How many seconds would a team spend to prevent one more wrong decision?

## December 20, 2026 · One section carried the gain

When we grouped the [saved answers by news section](docs/NEWS.md#where-the-models-helped), the ten extra matches took on a different meaning. Science and technology gained ten, business gained one, entertainment lost one and health tied. On the other 165 headlines combined, direct JEV and the router each matched 156.

We found that pattern after scoring. It helps explain the sample and gives us a better [next test](docs/ROADMAP.md#next-experiment). What happens on another news desk with a different mix of stories?

## December 20, 2026 · The same score hid a different decision

The router matched 216 of 240 labels again. This time [the news came from Wikinews](docs/WIKINEWS.md). The small model kept just 77 titles. The technology advantage disappeared. Giving the larger model every title with the same heading got one more right on the first pass and tied the router on the next two.

One headline about antibody research made the comparison hard to summarize. The small model filed it under technology. The larger model initially chose health, the archive's tag, then changed its answer on identical input. We kept every pass in the [download](site/static/benchmarks/wikinews-decisions.csv). The router finished sooner in every round, but the last gap was only five seconds. Which mistakes would a real desk want to see before the article goes out, and how long would it take to correct them?

## December 20, 2026 · What did thirteen seconds buy?

One headline described a melting ice cube in a Seattle park. The larger model filed it under technology. The first lines of the story revealed an art installation, and the model switched to the archive’s entertainment section. On [105 more stories](trials/desk-protocol.md), that little bit of context helped both models.

Then we gave both approaches the same excerpt. Routing saved thirteen seconds on the median batch and missed two tags that the larger model got right. Neither story made the ten-item review queue. If each needed three minutes to fix later, a person would spend six extra minutes on that batch. We measured the machine time and [saved every decision](site/static/benchmarks/desk-decisions.csv). The repair time is still an assumption. Would an editor change those two decisions at all?

## December 20, 2026 · The answer stayed the same and the work changed

The [next 163 stories](docs/EVIDENCE.md) challenged a simple lesson from the previous run. Adding the lead every time now cost three matches. Choosing a paragraph that separated the two likely sections did better. We could leave 49 stories closed and still get all the same first-round answers as opening every story and choosing a paragraph.

One obituary made the costs less straightforward. JEV filed it under health either way. The archive tagged it entertainment. In the selective run JEV saw only the title of that story, and its uncertainty put it eleventh in line for review. An extra paragraph made it more confident and pushed the mistake to 28th. We had budgeted 16 reviews. Even the same classifier on another pass could reorder that line. Would an editor want to spend one of those slots on a story where several sections might fit?

## December 20, 2026 · When a change makes the answer worse

A basketball player died in a helicopter crash. The headline suggested sports, the lead described the accident and a later line mentioned a basketball game. The model looking for a change picked the crash. The model looking for a correction picked the game. The archive had filed it under disasters. That mistake was eighth in line by the gap between sections and 126th by estimated risk.

In [198 new stories](docs/VERIFY.md), we could find every story where the answer might move. Of eight title misses, only two had a tested passage that would fix them. We spent more estimated time on the planned combination of rereading and verification than on the titles alone. What if the missing evidence for the editor is the desk's rule for filing a story that belongs in two places?

## December 20, 2026 · A prison can be a political story

The first promising rule sounded simple. If JEV filed a headline under politics and the lead mentioned prison, file it under crime. In discovery it would have fixed three stories and spoiled one. On the next period it would have spoiled all three stories it touched. A prison raid in a conflict gave us a reason to ask which event the story was about.

The [rule study](docs/RULES.md) found the politics and crime ambiguity again and again. A sentence asking the model to choose by the main event gained one match on 391 stories. Four different rules helped the smaller classifier much more, yet it remained behind JEV. Before we build a system for approving exceptions, would two editors agree on the event that matters?

## December 20, 2026 · Two votes for “cars” and two for “record”

In one simulated history, two corrections said that a business headline mentioning cars belonged in science and technology. Two others said the same about an entertainment headline mentioning a record. One rule fixed two later answers. The other made two new mistakes before the first correction came back.

In the [chronological test](docs/FEEDBACK.md), about half of the router’s proposals never changed a later answer. We paid to consider them all. What if we saved the correction and waited until a new case gave an editor a concrete reason to decide whether it applied again?

## December 21, 2026 · What did the word “space” predict?

Two Lockheed contract headlines pointed to business. Different story IDs and two different blocks seemed like independent reasons to trust the correction. When a similar headline arrived, it was about astronauts and soccer. By the time the first repair came back, the rule had also moved a story about coffee in space to business.

We [waited before asking](docs/RECALL.md) and saved the cost of eleven unnecessary approvals in June. We also tried using memory to choose individual cases for review. That helped in both periods, though checking the next closest scores did better in June. Could a reminder earn a place in a limited review queue if it has to displace another check?
