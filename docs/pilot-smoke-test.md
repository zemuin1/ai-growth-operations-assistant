# Pilot Manual Smoke Test

## A. Purpose

This runbook validates the complete local pilot workflow:

```text
lead creation
-> AI processing package
-> review/edit
-> approval
-> mock CRM export
-> agent notification
-> persistence/restart verification
```

The application generates email and SMS drafts, but it never sends lead-facing
messages. The pilot CRM export and agent notification adapters write local JSON files.

## B. Prerequisites

- Work from the repository root.
- Create and activate the project's virtual environment.
- Install the project and development dependencies.
- Copy `.env.example` to `.env` and enter a real `OPENAI_API_KEY` only in `.env`.
- Set `AGENT_NOTIFICATION_RECIPIENT` to a safe agent-controlled test inbox. The local
  adapter records this recipient but does not deliver external email.
- Expect runtime state under `data/growth_assistant.db`, `data/exports`, and
  `data/notifications`.

Never put a real credential in `.env.example`. The local `.env` file is ignored by git.

## C. Startup

Activate the environment and create the local configuration file once:

```bash
source .venv/bin/activate
cp .env.example .env
```

Open `.env` in an editor and populate `OPENAI_API_KEY`. Then launch the pilot:

```bash
uvicorn growth_assistant.main:app --reload --env-file .env
```

Use:

- API: <http://127.0.0.1:8000>
- Interactive API documentation: <http://127.0.0.1:8000/docs>

The examples below use `curl` and `jq`. Preserve each returned identifier in your
notes or shell variables without modifying the response data.

### Optional HTTP helper

The HTTP-only helper runs the same workflow in phases while the application is
running. It uses only the public API and does not read the database or local artifacts:

```bash
python scripts/pilot_smoke_test.py create-review

python scripts/pilot_smoke_test.py continue --review-id '<review_id>'

python scripts/pilot_smoke_test.py verify \
  --review-id '<review_id>' \
  --export-id '<export_id>' \
  --notification-id '<notification_id>'
```

Pass `--base-url URL` before the phase name to use an address other than
`http://127.0.0.1:8000`. Each HTTP request has a 120-second timeout by default. Pass
`--timeout-seconds NUMBER` before the phase name to override it, for example:

```bash
python scripts/pilot_smoke_test.py --timeout-seconds 180 create-review
```

The timeout must be a positive number. Only `create-review` invokes AI generation.
The `continue` phase edits, approves, exports, and creates the agent-facing
notification; `verify` is strictly read-only. The full manual workflow below remains
the authoritative troubleshooting procedure.

## D. Full manual workflow

### 1. Check application health

```bash
curl -i http://127.0.0.1:8000/
```

Expect `200`.

### 2. Create a lead

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v1/leads \
  -H 'Content-Type: application/json' \
  -d '{
    "first_name": "Jordan",
    "last_name": "Lee",
    "email": "jordan.lee@example.com",
    "phone": null,
    "source": "Open house",
    "notes": "Looking for a three-bedroom townhouse near downtown. Wants to tour within two weeks and asked about properties under $650,000."
  }' | jq
```

Expect `201`. Preserve the returned `id` as `lead_id`:

```bash
LEAD_ID='<lead_id>'
```

The sample address is reserved example data and is not a real recipient.

### 3. Create the processing-package review

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v1/leads/${LEAD_ID}/processing-package-reviews" \
  -H 'Content-Type: application/json' \
  -d '{"reviewer_notes":"Confirm the recommended next action before approval."}' \
  | tee /tmp/pilot-review-created.json | jq
```

Expect `201`. Preserve `review_id`:

```bash
REVIEW_ID='<review_id>'
```

**This is the only step in this normal workflow that invokes OpenAI.** It invokes the
four existing AI capabilities: lead analysis, relationship brief, outreach drafts, and
follow-up plan generation.

### 4. Verify a pending review cannot be exported

```bash
curl -i -X POST \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}/exports"
```

Expect `409` because the review is still pending.

### 5. Retrieve the review

```bash
curl -sS \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}" \
  | tee /tmp/pilot-review-before-edit.json | jq
```

Expect `200`.

### 6. Edit the package snapshot and reviewer notes

Build a PATCH body from the retrieved review. This preserves the complete package
snapshot while making an obvious manual change:

```bash
jq '{
  package_snapshot: (
    .package_snapshot
    | .follow_up_plan.next_best_action = "Call Jordan to schedule a townhouse tour within two weeks."
  ),
  reviewer_notes: "Manual review complete; townhouse tour action confirmed."
}' /tmp/pilot-review-before-edit.json > /tmp/pilot-review-update.json

curl -sS -X PATCH \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}" \
  -H 'Content-Type: application/json' \
  --data-binary @/tmp/pilot-review-update.json | jq
```

Expect `200`.

### 7. Verify the edit persisted

```bash
curl -sS \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}" \
  | tee /tmp/pilot-review-edited.json | jq
```

Expect `200`. Verify the changed `follow_up_plan.next_best_action` and reviewer notes.

### 8. Approve the review

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}/approve" \
  | tee /tmp/pilot-review-approved.json | jq
```

Expect `200`. Verify the status is `approved` and the approved `package_snapshot`
contains the edited next-best action, not the original generated value.

### 9. Export the approved review

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}/exports" \
  | tee /tmp/pilot-export-first.json | jq
```

Expect `200`. Preserve `export_id` and `exported_at`:

```bash
EXPORT_ID='<export_id>'
```

### 10. Verify export idempotency

Repeat the exact POST:

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v1/processing-package-reviews/${REVIEW_ID}/exports" \
  | tee /tmp/pilot-export-repeated.json | jq

diff -u /tmp/pilot-export-first.json /tmp/pilot-export-repeated.json
```

Expect `200` and no diff: `export_id`, `exported_at`, and `package_snapshot` must match.

### 11. Retrieve the export

```bash
curl -sS "http://127.0.0.1:8000/api/v1/exports/${EXPORT_ID}" \
  | tee /tmp/pilot-export-retrieved.json | jq

diff -u /tmp/pilot-export-first.json /tmp/pilot-export-retrieved.json
```

Expect `200` and identical persisted data.

### 12. Inspect the mock CRM artifact

```bash
ls -l data/exports/mock_crm/
jq . "data/exports/mock_crm/${EXPORT_ID}.json"
```

Verify the single expected deterministic JSON artifact for this export exists.

### 13. Create the agent notification

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v1/exports/${EXPORT_ID}/notifications" \
  | tee /tmp/pilot-notification-first.json | jq
```

Expect `200`. Preserve `notification_id`:

```bash
NOTIFICATION_ID='<notification_id>'
```

### 14. Verify notification content and recipient

Verify that:

- `recipient` equals the configured `AGENT_NOTIFICATION_RECIPIENT`.
- `recipient` is neither the lead email nor the lead phone.
- The body contains the approved, manually edited next-best action.

### 15. Verify notification idempotency

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v1/exports/${EXPORT_ID}/notifications" \
  | tee /tmp/pilot-notification-repeated.json | jq

diff -u /tmp/pilot-notification-first.json /tmp/pilot-notification-repeated.json
```

Expect `200` and no diff. The `notification_id` must not change.

### 16. Retrieve the notification

```bash
curl -sS \
  "http://127.0.0.1:8000/api/v1/notifications/${NOTIFICATION_ID}" \
  | tee /tmp/pilot-notification-retrieved.json | jq

diff -u /tmp/pilot-notification-first.json /tmp/pilot-notification-retrieved.json
```

Expect `200` and identical persisted data.

### 17. Inspect the local notification artifact

```bash
ls -l data/notifications/local_email/
jq . "data/notifications/local_email/${NOTIFICATION_ID}.json"
```

This records an agent-facing notification locally. It does not send external email.

## E. Restart and persistence validation

Stop Uvicorn with `Ctrl-C`. Keep the SQLite database and generated artifacts, then
restart with the same configuration:

```bash
uvicorn growth_assistant.main:app --reload --env-file .env
```

Retrieve the review, export, and notification again using the GET requests above.
Verify all persisted values survive application recreation.

To demonstrate retrieval without an OpenAI key, do not use `--env-file .env`, because
that would load the key again. First ensure `OPENAI_API_KEY` is not separately exported
in the current shell, then launch:

```bash
env -u OPENAI_API_KEY uvicorn growth_assistant.main:app --reload
```

The default database remains `data/growth_assistant.db`, so the same records are
available when launched from the repository root. Repeat only the three GET requests.
Do not invoke an AI generation endpoint in this keyless check.

Retrieval, review edits, approval, export, notification, and repeated idempotent calls
do not regenerate AI output. Only processing-package review creation does so in the
normal workflow above.

## F. Expected local artifacts

```text
data/growth_assistant.db
data/exports/mock_crm/{export_id}.json
data/notifications/local_email/{notification_id}.json
```

The complete `data/` directory is ignored by git. Internal filesystem locations are
not returned by the public API response models.

## G. Pilot-critical failure checks

| Check | Expected result |
|---|---|
| Malformed UUID in a UUID path | `422` |
| Well-formed but missing lead, review, export, or notification | `404` |
| Export a pending or rejected review | `409` |
| Missing or invalid OpenAI configuration during AI generation | Sanitized `502` |
| Missing or invalid notification recipient during notification creation | Sanitized `500` |
| Export adapter failure | Sanitized `502` |
| Notification adapter failure | Sanitized `502` |

Destructive filesystem or provider failure simulations are covered by automated tests
and should not be routinely reproduced during the manual smoke test.

## H. Cleanup

Stop Uvicorn with `Ctrl-C`. For a clean rerun, remove only the local pilot artifacts:

```bash
rm -f data/growth_assistant.db
rm -rf data/exports/mock_crm data/notifications/local_email
rm -f /tmp/pilot-review-*.json /tmp/pilot-export-*.json \
  /tmp/pilot-notification-*.json
```

Keep `.env` in place for future local runs. It remains ignored by git.
