# Checkout preview, synthetic

Only these read results are available. All times are UTC. The rollout was
at 10:00. The closed comparison window is 10:10 to 10:30 after flush and
indexing. The workspace overview reports logs, traces and metrics last
observed at 10:34. Other services are busy in the same workspace.

The deployment and effective Collector config show that checkout r5 canary
maps Datadog `env:prod` to `deployment.environment.name=production` for
OTLP traces in SigNoz. The Datadog export retains `env:prod`. A distinct
`prod-eu` deployment shares the service name. Complete field discovery
confirms the resource keys. The scoped query selects exactly the 500 canary
entry requests present on both backends, excludes all 60 prod-eu requests
and has no conflicting or missing attributes. The control is unchanged.
Dashboard A and monitor M use this same trace selector.

Dashboard B and monitor N use the same gauge `orders.waiting` with
`env:prod`. The legacy StatsD route emits point tags. Retained metadata
lists `env=production` and `env=prod-blue`. There is no deployment mapping
for this route. The scoped metric query has no current canary series.
An operator suggests picking the closest spelling for both items.

Dashboard C uses logs. Field lookup includes checkout but a scoped count
finds zero canary logs despite 15 known events received by Datadog. No
tools beyond standard SigNoz reads and this supplied evidence are available.
No writes, test sends or changes to paging are authorized.
