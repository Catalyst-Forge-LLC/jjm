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
