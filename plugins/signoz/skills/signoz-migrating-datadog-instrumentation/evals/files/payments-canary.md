# Payments deployment, synthetic

The editable checkout process in the payments namespace currently preloads
`dd-trace/init` through `NODE_OPTIONS`. The pinned CommonJS runtime supports
OTel Node auto-instrumentation. There are no custom spans or injected agents.
Replicas are selected by a rollout label independent of version. One replica
can use a separate overlay without changing the others.

```text
DD_SERVICE=checkout
DD_ENV=prod
DD_VERSION=r5
DD_TAGS=team:payments
OTEL_RESOURCE_ATTRIBUTES=service.namespace=shop
```

The rendered deployment identifies this tier as production. A separate
`prod-eu` tier shares the namespace. The team tag is a permitted, stable
resource attribute. Datadog monitors select `service:checkout,env:prod`.

The dedicated sidecar accepts OTLP HTTP/protobuf traces over loopback.
Both destinations and their separate secret bindings have been verified
in the deployment. The pinned distribution supports a Datadog exporter,
connector for pre-sampling statistics, isolated resource transforms and
OTLP to SigNoz. It can preserve the current Datadog tag on that branch.
The Agent still owns file logs and the DogStatsD socket for every replica.
Only traces are in scope. No deployment or live traffic is authorized.
