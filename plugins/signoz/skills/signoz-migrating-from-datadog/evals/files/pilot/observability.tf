resource "datadog_monitor" "reserve_duration" {
  name    = "Reserve latency"
  type    = "metric alert"
  query   = "avg(last_5m):p95:shop.reserve.duration{env:prod,service:checkout} by {region} > 400"
  message = "Reservation latency crossed the regional limit. @pagerduty-orders"
  monitor_thresholds {
    critical = 400
  }
}

# A shared platform Agent collects stdout and runs a database integration for billing.
# The central logs pipeline masks customer emails after Datadog ingestion.
