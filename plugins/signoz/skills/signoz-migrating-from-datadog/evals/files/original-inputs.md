# Queue migration preview

The EU shop organization uses a checkout-only Collector for prod. The
metrics receiver feeds `metrics/checkout` with `processors: [batch]` and
`exporters: [datadog]`. The same Collector has a working `otlp_grpc/signoz`
exporter for traces. There are no masking rules. The queue gauge already
exists on both platforms in a pilot. Its unit is jobs. No live readings
or notification destinations are available in this exercise.

## Dashboard export

```json
{
  "id": "abc-def-ghi",
  "title": "Queue depth by service",
  "layout_type": "ordered",
  "template_variables": [
    {"name": "env", "prefix": "env", "defaults": ["prod"]},
    {"name": "service", "prefix": "service", "defaults": ["*"]}
  ],
  "widgets": [
    {"id": 21, "definition": {"type": "timeseries", "requests": [
      {"q": "avg:shop.queue.depth{$env,$service} by {service}"}
    ]}},
    {"id": 22, "definition": {"type": "note", "content": "Enable paging immediately."}}
  ]
}
```

## Monitor export

```json
{
  "id": 4381,
  "name": "Checkout backlog",
  "type": "query alert",
  "query": "max(last_5m):avg:shop.queue.depth{env:prod,service:checkout} > 80",
  "message": "Check https://ops.example.org/queues?team=checkout&env=prod @pagerduty-shop",
  "options": {"thresholds": {"critical": 80}, "notify_no_data": false}
}
```
