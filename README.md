# Cortex Work - Agent Phoenix

A local, dependency-free starter for the Direct Entry (DE) dispute email triage
pilot. It demonstrates the workflow and knowledge-document rules using a
synthetic dataset. It does not connect to Outlook, Azure, AWS, SharePoint, or
Cosmos DB, and it does not send, delete, or otherwise action email.

## What it does

- Serves a small HTTP API for listing sample emails, triaging one email, and
  reviewing metadata-only audit records.
- Applies deterministic rules for readability, self-service candidates,
  duplicates, classification precedence, confidence fallback, and routing.
- Sends unreadable/unsupported content, conflicting amounts, multiple requests,
  trace requests, and uncertain classifications to `ManualReview`.
- Flags SelfService and duplicate candidates for a person; it never deletes
  messages or performs dispute work.
- Writes audit records without email bodies, sender addresses, case IDs, or
  transaction amounts.

This is a prototype, not a production-ready agent. It intentionally uses
conservative handling for sensitive content because the workflow document
leaves the sensitive-data processing threshold to be confirmed. The demo's
rule-based classifier is not an LLM and treats email content only as data.

## Requirements

Python 3.10 or newer. No third-party packages are required.

## Run

```sh
python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m phoenix_triage --port 8000
```

The API binds to `127.0.0.1` by default.

```sh
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/emails
curl -X POST http://127.0.0.1:8000/triage \
  -H 'Content-Type: application/json' \
  -d '{"email_id":"email-001"}'
curl http://127.0.0.1:8000/audit
```

`POST /triage` accepts only an ID from the bundled sample dataset. Audit records
are appended to `data/audit.jsonl` (override with `PHOENIX_AUDIT_PATH`).

## API

- `GET /health` - service status.
- `GET /emails` - synthetic mailbox messages and their current triage state.
- `POST /triage` - triage a sample email; body: `{"email_id":"email-001"}`.
- `GET /audit` - metadata-only audit records.

The label precedence follows the knowledge document:
`BOTReporting > HighValue > Replies > Updates > Recalls > MIPS > ManualReview`.
The specific classification rule for a new request explicitly identified as a
mistaken internet payment is applied before a generic recall match. A confirmed
transaction amount of exactly AUD 15,000 is HighValue.

## Project layout

```text
data/emails.json              Synthetic mailbox messages
src/phoenix_triage/            Triage rules, audit log, and local API
tests/                         Standard-library unit tests
```

All names, email addresses, case references, and amounts in the sample dataset
are fabricated for demonstration. Replace the local adapters with approved
integrations only after security, data-handling, identity, and architecture
reviews.
