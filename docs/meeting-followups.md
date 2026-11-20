# Contextual cancellation follow-ups

Follow-up drafting runs on the ERPNext site in Frappe's long background queue. Three settings on the **Quest ChatGPT Connection** single decide who is involved:

- **AI manager**: a System Manager who gets the review emails and the review task; drafting runs as this user. Empty: the first enabled System Manager.
- **Send follow-ups from**: the Email Account (with outgoing mail on) that approved follow-ups are sent from. Empty: the AI manager's email. Approval is refused until that account exists.
- **Our email domains**: one per line. Meetings booked by these addresses, by the sender's domain or by any ERP user are internal and never get customer follow-ups.

Any System Manager can review and approve; the approving user is recorded. The playbook's booking page and signature are optional.

## Model

Drafts are written by a FAC Model Bridge **Model Connection**: the **Model** chosen in Quest Automations AI settings (the **Quest ChatGPT Connection** single), else the site default model from the AI Command Center (`/ai`). The connection must be shared with everyone on the site or belong to the AI manager. Its usage limits apply; usage is logged as `Quest Automations: Meeting follow-ups`. While no usable model is chosen, follow-ups stay in the status *Waiting for ChatGPT* (the stored value keeps its old name) with a notice; choose a model and use **Prepare waiting follow-ups** or **Prepare draft again**.

The old Sign in with ChatGPT flow and its helper script were removed. Saved sign-in data stays in the hidden fields of that single and is no longer used; revoke the old app access in ChatGPT Settings if you want it gone on OpenAI's side.

## Cancellation workflow

The Cal.com webhook must first match the current booking UID, ignore reschedule-request cancellations and superseded UIDs, mark the same private Event as Cancelled, then create one **Quest Meeting Followup** with the booking UID and reason. Its unique booking UID prevents duplicate tasks. Record creation verifies that the Event is currently cancelled and linked to a readable CRM Lead or Contact, derives its recipient from CRM, creates a CRM Task, and enqueues drafting after commit.

The draft uses bounded linked FCRM Notes (including Fathom notes), meeting/intake details and matching website inquiries. CRM text and transcripts are untrusted evidence. It recommends rescheduling, clarification, a commercial proposal when scope supports one, or no follow-up when contact was declined. The model has no tools or sending authority. It cannot invent commercial terms.

The AI manager receives the recommendation and draft by email from the site's default outgoing account, with an authenticated Desk review link. Opening a link never sends email. **Review & send** saves edits and previews the exact recipient, sender, subject and body. The POST approval checks the current booking state, current CRM email, System Manager role, draft digest and state under a database lock. It creates the Communication and queued email in the same database transaction, then marks the task Done. Repeated approval returns the existing result. Queued is not proof of delivery; verify Email Queue separately. **Close without sending** closes the task without sending.

Drafts recommending no follow-up cannot be sent through this action. Editing is allowed only for the subject and body while a draft awaits review. State, recipient, task and approval fields can only be changed by server code. When no model is chosen, the model is unavailable or a usage limit is reached, the task and draft record remain visible for review/retry; no prospect email is sent.

## Verification

`python -m unittest discover -s tests -p test_chatgpt_followups.py -v` verifies that drafts go through the bridge as the connection owner, the model resolution order, connection sharing checks, provider and usage-limit errors, draft validation, changed preview/recipient/meeting guards and double approval idempotence. A real Frappe smoke test with a Model Connection is required before considering the integration live.

## Live editing and debugging

Use **Quest Followup Playbook** to change drafting instructions, the booking page, signature and review introduction without a rebuild. **Test instructions** accepts unsaved values and an invented scenario, returning a preview without creating CRM records or sending email. Each generated follow-up stores the policy revision and values used. Native change history and exported Client Scripts provide rollback material. The review workspace itself is a site Client Script, so UI iteration also needs no asset build. See [Live maintenance](live-maintenance.md) for the operational procedure and the changes that still need an app release.
