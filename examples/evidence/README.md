# Which room should the newsroom cite?

The first bulletin puts a fictional ferry briefing in Elm Hall. A correction and a reporter both say Oak Hall. A later plan proposes Maple Hall. An older observation arrives last. Which notes should a draft cite?

From the checkout, run the following with JJM installed. The demo works offline and uses no model server.

```sh
uv run --offline --no-sync python examples/evidence/demo.py
```

All three drafts pass the synthetic JJM contract checks. The application holds the outdated bulletin and the draft that omits the reporter. Only the draft naming Oak Hall and citing both current observations gets `covered`.

[The example](demo.py) keeps two questions separate.

1. **What evidence belongs in the request?** The city desk supplies an independent index of required source revisions. The app rejects mixed scopes, filters for the ferry briefing and requires the indexed revisions. It excludes plans, then takes all observations at the latest event time. Missing corrections or conflicting observations stop the check before JJM sees anything.
2. **Does the draft cite that evidence?** JJM checks that the request contains the required IDs. The app checks the draft against that same list and compares the room to the structured observations. The draft never chooses which records JJM sees.

This example assumes a trusted index, one venue per event and fixed-width UTC timestamps. Without the index, a missing correction could be invisible. The synthetic profile exercises the contract with no outcome filter. Its prediction has no factual meaning. `covered` describes the source check only. Nothing is published.
