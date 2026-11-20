# Run AI Capability

A capability is data in **Quest AI Capability**: a stable key, instructions, input schema, output schema and sample input. Edit these live; no asset build, Python change or deployment is required for another summary, classifier, extractor or draft generator using the supported JSON formats. Every model call goes through a FAC Model Bridge **Model Connection**, so the connection's usage limits apply and usage is logged as `Quest Automations: <capability key>`.

## Which model

Resolution order, first match wins:

1. **Model** on the capability (optional; takes effect on the next run, no publish needed).
2. **Model** in Quest Automations AI settings (the **Quest ChatGPT Connection** single; the name is historical, the old ChatGPT sign-in fields are hidden and unused).
3. The site default model chosen in the AI Command Center (`/ai`).

If none is set the run fails with "Choose a model in the AI Command Center (/ai)." A connection must be enabled, have a model, and be shared with "Everyone on this ERP site" or belong to the **AI manager** (Quest Automations settings; empty means the first System Manager); the call runs as the connection owner, so background jobs work. OpenAI and Anthropic connections with an API key or a subscription both work. The bridge has no JSON-schema mode, so the output schema is stated in the instructions and the reply is parsed and validated locally before anything uses it.

## Create, test, publish

1. Create a capability or duplicate a starter. Give it a lowercase key such as `meeting-summary`.
2. Write instructions and define exactly the data the job needs. Input and output schemas use strict JSON objects. Supported field types: string, number, integer, boolean, null, object and array; optional scalar enums and descriptions. All object fields are required and additionalProperties must be false. References, arbitrary schema extensions and code are unsupported.
3. Add invented test input. **Test draft** can run unsaved instructions. It counts toward the model connection's usage limits and creates one **Quest AI Run** debug record, but executes no CRM, email or downstream workflow action. Open the result and use **Refresh result** while it processes.
4. Save your edits. Workflows continue using the previous published revision. **Publish capability** validates and snapshots the saved definition. Native change history preserves previous values; copy them back, test and republish to roll back. **Enabled for workflows** pauses new uses without deleting history.
5. In the visual editor add **Run AI Capability**, choose the published capability and map its input fields. The result fields appear in the later-action data picker. The list comes from the live site; use **Refresh capabilities** after publishing another definition.

A new capability using these inputs/outputs needs no rebuild. New integrations, modalities, schema vocabulary or privileged backend operations can still require app code.

## Workflow contract

```json
{
  "kind": "run_ai_capability",
  "label": "Summarize meeting",
  "configJson": "{\"capability\":\"meeting-summary\",\"input\":{\"notes\":{\"$ref\":\"trigger.notes\"}}}"
}
```

Output is `{run, capability, revision, definition_hash, model, data}`. Read a summary at `steps.step_0.data.summary`, or use a typed `$ref`. Optional `revision` pins the current published revision; the action fails if that revision is no longer live. Without a pin, each new execution uses the current published definition. Completed retries reuse the captured result, never regenerate under newly published instructions.

The action uses the current owner/publishing user and normal document permissions. It receives only mapped input, performs no hidden CRM search, cannot access credentials and has no model tools. Use normal Get document/field mappings to supply approved business fields. Credential-named fields, oversized input/output and values outside the declared format are rejected.

## Review and debugging

The runner returns content only. Existing note/task/update actions can consume the validated output under the workflow's normal permissions. Customer email drafts need a separate human-reviewed sending process. Workflows containing this AI action cannot use Send email for customers; only email to your own team is allowed (ERP users, or addresses on the domains in **Our email domains** or the sender's domain), without CC/BCC. Cancellation-specific approvals remain enforced by the existing server methods.

AI Run records capture inputs, the exact definition, published revision (zero for an unsaved test), model, duration, validated output and a sanitized notice on failure. Run history cannot be edited or forged through ordinary document updates. A workflow/run/step key prevents duplicate inference; a repeated test request ID returns the same run. Failed or interrupted executions must be inspected rather than silently retried. Never treat queued/running state as completed AI output.

All model replies must complete and pass local output validation before downstream actions resume. Refused, oversized, malformed or off-schema replies, and usage-limit stops, fail the step with a sanitized notice. Provider tokens and raw error responses are never stored in run history. Changing credentials, permissions, human approval or transactional sending still belongs in tested app code.

## Installation and recovery

The migration seeds three starters as drafts: Meeting summary, Inquiry triage, Email draft for review. It also seeds native Client Scripts for the capability editor and run viewer. Existing records/scripts are never overwritten. The runner UI scripts can be edited live like the review workspace. Export verified live changes to Git; disable a broken Client Script and reload to use the native record form.

Transport, credentials and usage limits belong to FAC Model Bridge (`fac_model_bridge.connections.credentials`, `fac_model_bridge.providers.request_completion`). Quest Automations requires that app.
