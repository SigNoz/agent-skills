# Synthetic checkout staging receipt

This is an offline verification of an existing OTel sidecar after a second
exporter was added. No deployment, new traffic or paging is authorized.
The control is healthy. The route, environment, version and cohort match.
The owner requires every log once, with its original trace and span IDs.
The UTC interval 11:05 to 11:10 is closed. The maximum indexing delay is
five minutes. It is now 11:11. Only the reads below are available.

* The workspace overview shows all three signals at 11:11.
* The gateway lists a daily logs limit on the shared public key ID.
  Its usage is missing. The deployed SigNoz exporter uses the TLS endpoint
  configured in the workspace overview. No credential lookup is authorized.
* The Collector says two log records sent to each destination and zero
  failed. The SigNoz export returned gRPC OK with OTLP partial success
  and rejected_log_records = 2 for the only log batch in this scope.
* Datadog contains both expected log records. The SigNoz count for the
  service across all versions is two. The exact version and cohort have
  no log records in SigNoz. Control logs belong only on Datadog.
* The two entry spans and the two expected child spans are present on
  both backends with matching IDs and parentage.
* For the same scope the Datadog gauge is 17. SigNoz reports indexing
  pending and no series yet. There are no metric rejection warnings.
