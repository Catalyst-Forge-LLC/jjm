# AutoTrust JEV in JJM

To call JEV only when a smaller model scores below your cutoff, start with [intelligent routing](ROUTING.md). Use `--preview` to see which cases would reach JEV. The example here uses JEV directly for both decisions.

A receiving dock logged 19 crates. The application requires at least 20 and also needs to identify the cargo. [The request](../examples/jev/request.json) asks both questions about the same snapshot.

Use an existing Ollama installation with the AutoTrust JEV model and the System One API. Copy [the example profile](../examples/jev/profile.json) for your deployment. Compare the exact tag and full digest against the local server's `GET /api/tags`. Pin only a version you intend to use. JJM never pulls this model.

```sh
uv run jjm --profiles examples/jev/profile.json capabilities --profile jev
uv run jjm --profiles examples/jev/profile.json evaluate --request examples/jev/request.json
```

The first command stays offline. The second sends the rendered snapshot and evidence plus each question and its answer descriptions to the configured server. In our live test, the threshold assertion selected `contradicted`. It went to **hold** because the application accepts only `supported`. The second question selected `crates` and passed. A pass permits consuming a result. The application still decides what to do.

## Deployment

- Keep the profile under operator control. Use loopback by default. The client accepts a numeric private LAN, tailnet or IPv6 unique-local address with an explicit port. HTTP is cleartext. Use only a trusted, protected link. The client connects directly, ignores proxy settings and rejects redirects. Configure only destinations allowed to see the full records. A requester can select any profile you expose.
- Each criterion passing preflight gets a tag check before `POST /v1/systemone`. A changed or missing pin prevents sending that record. The server self-reports the mapping. JJM marks the revision `operator_attested`, so requiring independent verification abstains before a call. A tag can still change between calls.
- The method is `autotrust:systemone`. Assertions use the same three descriptions as the plain AnyJev profile. Choices preserve option IDs and descriptions. Both use JJM's full state rendering, including the snapshot header. The earlier [90-case experiment](PAIRED.md) sent raw records to the standalone service. Treat that as a separate experiment.
- Weights are normalized readouts. The server's confidence field does not establish calibration. Missing options, invalid weights, model mismatches and conflicts with JJM's first-maximum tie rule reject the criterion. Only one inference call per criterion counts toward adapter calls. Server prompt count, context limit, dtype and runtime version are unknown.
- Normal `evaluate-batch`, `replay` and `queue` commands accept this profile. Their input data also goes to the selected server. No model files are distributed with JJM. Use the model under its own terms.
