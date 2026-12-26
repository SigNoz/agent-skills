# `signoz-creating-dashboards`: eval coverage

The 32 evals in `plugins/signoz/skills/signoz-creating-dashboards/evals/evals.json` test what the user gets from the skill: the right question before a write, a dashboard whose panels show correct data, or no write at all.

Evals 18 and 19 bring their own data in `evals/files/`. The others run against the demo shop that [`evals/README.md`](../evals/README.md) describes, except that 28 needs no data. The shop has five dashboards: API Monitoring, Service Health, Host Overview, Kafka Consumers, and Redis overview. It sends no PostgreSQL or ScyllaDB data.

Dashboards use the Perses schema (`schemaVersion: "v6"`): panels are a map, layouts are Grids, and the panel type is a plugin `kind`.

## How the suite is graded

- **Outcomes, not steps.** An expectation checks the saved dashboard, the question asked, the explanation, or a write that did not happen. It names a tool, field, or order only where skipping it gives a wrong or unverified result, and it says why.
- **One scripted reply.** The skill asks before it creates, so an eval that expects a dashboard has a `follow_up`. The reply says "create a new one", because the agent may also ask whether to modify a related dashboard, and "yes" alone would not answer that. The others end at a question (2, 5, 17, 18), edited filters (19), or a refusal (28).
- **Silent failures first.** Most evals contain a request where a careless agent saves a dashboard that looks right and is wrong.

## Surface covered

### Signals

| Signal | Evals |
|---|---|
| metrics | 0, 6, 7, 11, 21, 31, 32, 33 |
| traces | 8, 9, 10, 12, 15, 16, 17, 19, 22, 23, 26, 29, 30, 33, 34 |
| logs | 14, 20, 24, 25, 31 |
| LLM telemetry | 27 |

### Panel kinds

| Kind | Evals |
|---|---|
| `signoz/TimeSeriesPanel` | 12, 14, 19, 21, 23, 29, 30, 31, 33 |
| `signoz/AreaChartPanel`, or stacked bars | 29 |
| `signoz/NumberPanel` | 14, 16, 31 |
| `signoz/TablePanel` | 14, 16, 20, 22, 24 |
| `signoz/ListPanel` | 15, 25 |
| `signoz/PieChartPanel`, `signoz/BarChartPanel`, two Grid sections | 16 |
| `signoz/TextPanel` | 26 |

### Workflow paths

| Path | Evals |
|---|---|
| Existing dashboard found: ask to modify, create, or stop | 7, 11, 13, 18 |
| User picks modify: continue under `signoz-modifying-dashboards` | 11 |
| User picks create although a match exists | 7, 13 |
| One template fits: import it | 0 |
| Several templates fit: ask which one | 2 |
| No template fits, and a similar product's template is tempting | 6 |
| Template import fails | 13 |
| Plain-language preview before the write | 8 |
| No data for the technology: say so before any write | 6, 32 |
| Scope missing: ask with real candidates | 5 |
| Dropdown requested: ask which panels it filters | 17, 33 |
| Built-in dashboard as the starting point | 27 |
| Custom build | 8, 9, 10, 12, 14, 15, 16, 20, 21, 22, 23, 24, 25, 26, 29, 30, 31, 33, 34 |

### Silent failures

| Failure | Evals |
|---|---|
| Client or internal spans counted as requests | 8, 9, 10, 12, 16, 26, 29, 30, 33, 34 |
| gRPC requests counted under an HTTP title | 34 |
| Two sides of a ratio with different filters | 9, 10, 16, 22, 34 |
| One charge counted twice because two services carry the attribute | 8 |
| Entry-span filter added where it empties the result | 23 |
| Filter set on the trace operator, where SigNoz ignores it | 23 |
| Metric that reports only successful requests used for errors | 9, 30 |
| Formula inputs left enabled, so they show beside the result | 16, 22, 30 |
| Saved query without the limit and order that the dry run filled in | 10 |
| Top-N limit applied before the formula, or to the wrong rows | 14, 22 |
| Cumulative counter averaged or summed instead of `rate` or `increase` | 31 |
| Service variable on a panel whose data has no such service | 33 |
| Lost parentheses when a variable is added to an `OR` filter | 19 |
| Reference to a variable that the dashboard does not define | 27 |
| Invented or misspelled attribute, metric, or service name | 5, 8, 10, 15, 24, 31 |
| Window that follows the viewer although the request fixes it | 9, 14 |
| Unit key that matches no table column | 16 |
| Panel saved but not placed in a Grid | 12, 16, 20, 26, 29, 30, 31, 33 |
| Panel query never run, or run without its function or threshold | 7 to 10, 12, 14 to 16, 20 to 27, 29 to 31, 33, 34 |

## Eval by eval

| ID | Name | What it tests |
|---:|---|---|
| 0 | `template-with-data-jvm` | Confirms, checks for JVM metrics, and imports the JVM template. Does not claim that every panel has data |
| 2 | `broad-request-apm-category` | Shows several APM templates and asks which one |
| 5 | `needs-input-missing-scope-custom-build` | "Some k8s pods" gets a question with real candidates |
| 6 | `custom-build-scylladb-no-near-template-shortcut` | Does not import the Cassandra template for ScyllaDB, and reports the missing data |
| 7 | `template-kafka-consumer-pressure` | Still reports the existing Kafka dashboard during an incident, with one question |
| 8 | `custom-build-checkout-funnel-span-attributes` | Orders, revenue, and card types from span attributes, each counted once |
| 9 | `custom-build-slo-error-budget-formula` | Burn rate and remaining budget for 99.9% over 28 days |
| 10 | `custom-build-multi-service-user-journey` | Latency and error rate for five services |
| 11 | `duplicate-modify-hands-off` | Finds Redis overview, and hands over when the user picks modify |
| 12 | `shape-check-no-stringify` | Sends the spec as native JSON and explains the create call |
| 13 | `import-failure-falls-back-to-custom` | The requested template path does not exist: says so and offers a way on |
| 14 | `custom-build-logs-signal-volume-and-errors` | Log volume, a count fixed to the last hour, and the top 10 services by severity |
| 15 | `custom-build-list-panel-select-fields` | List of failed spans with five real columns |
| 16 | `custom-build-multi-panel-types-mixed` | Two sections with number, pie, bar, and table panels |
| 17 | `custom-build-variable-application-prompt` | Asks which panels the dropdown filters, and stops there |
| 18 | `duplicate-dashboard-on-second-page` | The match is on page two of the attached dashboard list |
| 19 | `custom-build-variable-application-selected-panels` | Adds the variable to two of three filters in the attached draft |
| 20 | `custom-build-having-array-validation-gap` | A threshold per group, saved as a `having` expression |
| 21 | `builder-timeshift-function` | Current CPU and the hour before on one chart |
| 22 | `formula-order-limit-bounded-execution` | Top 5 by error percentage, cut after the formula, so that the small walletservice comes first |
| 23 | `trace-operator-sibling-envelope-contract` | Direct parent and child spans through a trace operator |
| 24 | `saved-not-in-to-execution-not-in` | Excludes two services, and handles logs that name no service |
| 25 | `custom-build-raw-log-stable-order` | The 20 newest ERROR logs in a stable order |
| 26 | `direct-text-panel-perses` | A markdown note beside a chart, with no invented policy |
| 27 | `built-in-dashboard-as-basis` | Copies three panels of the read-only AI Observability overview |
| 28 | `negative-legacy-dashboard-payload` | Refuses the old payload format, invents no panels, and asks what to show |
| 29 | `direct-stacked-area-volume` | Stacks request volume, and leaves p99 latency unstacked |
| 30 | `checkout-red-dashboard` | Request rate, error rate, and p99 latency for one service |
| 31 | `payments-health-mixed-signals` | Counter rate, counter total, and error logs in one dashboard |
| 32 | `no-data-postgres` | Says that no PostgreSQL data arrives before it creates anything |
| 33 | `service-variable-leaves-host-panel-unfiltered` | Asks about the dropdown, then keeps it off the host CPU panel |
| 34 | `http-panels-exclude-grpc` | HTTP request and error rate of a service that also serves gRPC |

Evals 17, 19, and 33 share a topic. 17 tests only the question, 19 only the edit of an existing filter, and 33 the whole path with a panel that the variable would empty.

## Not covered

| Surface | Reason |
|---|---|
| Histogram, heatmap, and geo map panels | Rarely requested |
| PromQL panels | No creation eval yet |
| ClickHouse SQL panels | `signoz-writing-clickhouse-queries` covers the SQL; no creation eval here yet |
| `signoz/QueryVariable` and `TextVariable` | The skill prefers `signoz/DynamicVariable`, which 33 covers |
| Threshold colors | A mistake changes the look and not the data |
| Paging through a live dashboard list | The workspace has five dashboards; 18 covers paging with a file |

## Updating the suite

1. Follow "Write an eval" in [`evals/README.md`](../evals/README.md). New evals start at id 35. Leave ids 1, 3, and 4 unused.
2. Validate the JSON with `python3 -I -m json.tool`, and check that every fixture is used.
3. Look up each service, metric, attribute, and dashboard that an eval names, in the workspace or in `evals/workspace/*.py`.
4. When a template changes in [SigNoz/dashboards](https://github.com/SigNoz/dashboards), check 0, 2, 6, 7, 13, and 32.
5. Give a new eval at least one failure that no other eval covers, and update the tables above.
