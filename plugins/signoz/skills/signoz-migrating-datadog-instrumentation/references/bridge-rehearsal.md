# Rehearse a Datadog receiver on loopback

Use this optional check to see whether the selected Collector build
supports the fixture's Datadog JSON inputs and produces the expected OTel
records. It models two dedicated inputs. It cannot establish isolation on
a shared Agent listener. Run only with permission for test processes
and temporary files, outside audit and preview.

1. This check requires POSIX. Check for an existing run before
   starting [the script](../scripts/rehearse_bridge.py). It uses
   Python 3, an absolute path to `otelcol-contrib` and no downloads,
   project configuration, real destinations or credentials.
2. Use the verified binary from the deployment when available. The reference
   build is [contrib 0.166.0](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.166.0/receiver/datadogreceiver)
   with the Datadog receiver, attributes processor and JSON file exporter.
   Set `SKILL_DIR` to this skill and run

   ```sh
   python3 -I -B "$SKILL_DIR/scripts/rehearse_bridge.py" "$COLLECTOR"
   ```

3. Each phase starts a temporary Collector with two dynamic ports on
   `127.0.0.1`, metadata proxying disabled and private local file sinks.
   The script reports the PID and ports on stderr. It terminates its child,
   waits for flush, reads the results and removes temporary data. If the
   runner is interrupted, verify cleanup of that PID before retrying.

| Synthetic input | Required observation |
| --- | --- |
| `PUT /v0.4/traces` | One checkout span per sink with the original ID. A separate service on the other listener reaches only the control. |
| `POST /api/v1/series` | One `checkout.orders` delta count of 3. The fixture's `region:east` becomes a resource attribute `cloud.region=east`. |
| `POST /api/v2/logs` | One checkout log with the expected body per sink. |

The fixture verifies that its example processor removes a test marker from
both outputs. This processor is specific to the fixture. The script then
starts a fresh Collector with only the control branch and repeats the inputs.
The control must receive all four records and the candidate file must be absent.
This tests rollback by restart. Live reload needs a separate check.
A nonzero exit means investigate the binary, endpoints, mappings or output.
Inspect the installed receiver before accepting a changed result.

A pass covers this fixture only. Verify your actual protocol versions,
compression, sampling, attributes, configured filters, outage behavior and TLS
separately. An Agent can send different payloads, including newer series
and trace formats. Recheck actual names, units, temporality and groups
on the live route via [verification](verification.md) before conversion.
