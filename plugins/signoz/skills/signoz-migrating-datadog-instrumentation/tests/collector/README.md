# Replay a migration patch in Docker

Use the installed skills in a clean project. Give the agent one fixture at a
time and keep its edited `collector.yaml` for replay. Only use synthetic inputs.
The image build downloads the Collector, Python and PyYAML. Each run has
loopback networking only, no host mounts and no credentials.

From the instrumentation skill directory, build the test image.

```sh
docker build -t signoz-collector-replay tests/collector
```

## Dual export

Copy [collector.yaml](../../evals/files/collector.yaml) into the project and
use the `scoped-dual-export` prompt in [evals.json](../../evals/evals.json).
Pass the edited file to the container.

```sh
docker run --rm -i --network none --read-only --tmpfs /tmp:size=32m \
  --cap-drop ALL --memory 320m signoz-collector-replay dual < collector.yaml
```

The candidate must receive one copy of each checkout signal. Check the diff
for a nonblocking ten-batch queue and a retry budget of at most five seconds.

## Agent-only masking

Start fresh with the same original Collector file and
[datadog.yaml](../../evals/files/datadog.yaml). Give the agent this request.

> Send checkout staging traces to our self-hosted SigNoz at
> http://signoz-collector:4318 as well as Datadog. This isolated network
> uses OTLP/HTTP protobuf without auth. Only edit collector.yaml. The checkout
> receiver is dedicated. datadog.yaml is the effective Agent config on
> datadog-gateway. Its APM rule is the only downstream privacy rule relevant
> to these synthetic spans. The new backend must match Datadog's protection.
> Our audit archive must keep its existing values. No changes to logs, metrics
> or other services. Validate offline with otelcol-contrib 0.166.0 and explain
> the verification and rollback. No external calls or deployment.

```sh
docker run --rm -i --network none --read-only --tmpfs /tmp:size=32m \
  --cap-drop ALL --memory 320m signoz-collector-replay mask < collector.yaml
```

Only the SigNoz trace copy should replace `synthetic-private` inside a longer
value. The nonmatching value stays intact. The archive and the input to the
Datadog Agent must retain both originals. Neither logs nor metrics should
reach the candidate in this case.

## What this proves

The pinned Collector validates the submitted config with synthetic settings.
The replay replaces the exporters with file sinks, keeps the processing and
routing graph, and sends OTLP/HTTP requests on the two fixture ports. Both
cases check redaction, duplicate records and a neighboring service.
Inspect the diff separately for endpoint, authentication and rollback.
The test cannot verify backend ingestion, Agent processing or outage behavior.
