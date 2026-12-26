# Review a batch and verify each resource

## Contents

- [Find existing resources](#find-existing-resources)
- [Preview the batch](#preview-the-batch)
- [Write and verify approved changes](#write-and-verify-approved-changes)

## Find existing resources

1. Bind each source to its site, organization, type, ID and revision. Resolve
   target workspace, environment and ownership. Pipe API JSON to the reader
   via stdin. Preserve literals, defaults, notes, messages, links and handles.
   Reuse the parsed batch for the same revision. Keep source and intended
   production routes available when configuring a separate test route.

2. Check for previous work, including writes with an unknown outcome.
   Follow the returned pagination. Account for every row before declaring
   a resource absent. Hold on incomplete discovery.

   | Resource | Find candidates | Verify the exact definition |
   | --- | --- | --- |
   | Dashboard | `signoz_list_dashboards` by `datadog_id` or title | `signoz_get_dashboard` |
   | Rule | `signoz_list_alert_rules` by `datadog_monitor_id` or name | `signoz_get_alert` |
   | Explorer view | Load the `signoz-managing-views` skill and follow Find for title matches. Check the proposed machine name across all Explorers. | `signoz_get_view` by UUID |

   For a title, page through `signoz_list_views` for the source without a
   `name` filter and match `spec.displayName`. The filter searches machine
   names, so a miss cannot rule out an earlier import.

   Reconcile with the checkpoint, IaC or owner. A name or Datadog ID can
   collide across organizations. Reuse a verified equivalent. Show drift as
   a diff and require update authority. Hold ambiguous matches, lost provenance
   or a timed-out create until reconciled. Never invent a suffix to retry.

## Preview the batch

3. Preview each supported item against fresh evidence. Resolve a shared
   mapping once per metric or signal, field context, route and revision.
   Group unresolved mappings, duplicate identities and routing gaps into
   one exception list with the affected IDs. Continue independent previews.
   Pass the following context to every converter, even in an approved batch.

   ```text
   Coordinated Datadog migration. Preview only. No disk mapping reads or writes.
   Return findings to the coordinator. Do not send feedback.
   Source site/org, workspace, service, environment and route = <current scope>
   Mapping = <source tag/value, target key/context/value, alias evidence and revision>
   Return unresolved choices to the coordinator without prompting per item.
   Window, confirmed groups, units, tolerances and gaps = <step 4 results>
   Source = <original definition and identity>. Owner = <IaC or workspace>
   ```

   - Queries use `signoz-translating-datadog-queries`. Pass verified names
     and preserve aggregation order, expressions, units and filter scope.
     For every selector record the source predicate, target key, context,
     value and evidence on that metric or signal. Test an included group,
     an excluded neighbor and records without the field. Preserve the
     source's missing-tag behavior, including for negative filters. Hold
     a dependency if its field mapping or selection is unresolved.
     Never remove a selector to make an empty panel return data.
   - Dashboards use `signoz-migrating-datadog-dashboards`. Review every widget,
     including template choices, unsupported panels and scaled thresholds.
   - Monitors use `signoz-migrating-datadog-monitors` in coordinated mode.
     Show the original query, runbook links and source handles once in the
     monitor preview. Separate proposed production and active test routing.
     Report missing handles and unsupported timing or evaluation semantics.
     A preview never authorizes creation, activation or delivery.
   - For saved searches get the query, index, scope, grouping, sort,
     columns and settings from authorized tools, IaC, exports
     or full Explorer parameters. A view link alone lacks the definition.
     Translate Datadog expressions as above. For native settings use
     `signoz-generating-queries` with MCP. Without MCP keep the preview
     unverified. Explain missing facets, index boundaries and
     display differences. Preview a stable, approved DNS-1123 machine name
     using the team's convention, Explorer source and display name. Record
     the source-to-name association before writing. Do not add invented tags.

## Write and verify approved changes

4. For requested writes, ask once about missing authority. Skip blocked items.
   Replace "Preview only" with the exact approved action, item ID and mode.
   Just before writing, recheck scope, source revision, dependencies and target identity.

   - For IaC-owned items use the preview as input to a patch in the owning
     module. Check the locked provider version and schema, supported resource,
     import identity, drift and replacement risk. Validate with approved
     tooling. Plans may read live state or expose values. Only plan or apply
     against a real workspace with authority. Never also create via MCP.
   - For a workspace dashboard use the converter's write and read-back flow.
   - For a rule require explicit disabled or enabled test mode and the
     [routing safeguards](handover.md) even for a disabled rule. Pass the
     exact approved mode and safe channels to the monitor skill. Keep drafts
     disabled. The coordinator owns later promotions.
   - For a view read `signoz://view/instructions` and `signoz://view/examples`.
     Verify every selector. Sample the exact filter with exclusions.
     Hold on missing guides, unavailable sampling or unresolved fields.
     Saving a verified filter with zero matches needs specific approval.
     Disable generated names. On update preserve the existing machine name
     and all unrelated fields.

5. Read back by target ID. Compare the saved definition, route, enabled state,
   units and source to the approved preview. Verify view UUID, name, display
   name and Explorer. Record identities and rerun [comparison](comparison.md)
   on the actual saved queries. Document every unsupported or deferred item.
   For a batch, finish one representative item through read-back before
   repeating its mapping. Pause consumers of any failed shared dependency.

6. Keep a receipt per item in the checkpoint. Include the source revision,
   action (created, changed, reused, skipped or uncertain), target ID,
   prior revision or restore reference and observed post-write revision.
   Record definition match, live comparison and delivery separately for
   each required panel, rule or view.
   Include skipped items in the denominator. Summarize shared reasons once
   with counts. A failed write or read-back stays unresolved until reconciled.
