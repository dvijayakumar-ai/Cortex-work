# Agent Phoenix practice implementation

**Personal learning prototype only.** Uses synthetic emails and deterministic Python rules. It does **not** connect to Outlook, Azure, Bifrost, Bedrock or Cuscal production systems. No actual email routing or deletion occurs.

## Run

From the project root (Python 3.10+):

```bash
python -m unittest discover -s tests -v
python -m phoenix_triage
```

Local-only API: `http://127.0.0.1:8000`

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/emails
curl -X POST http://127.0.0.1:8000/triage -H 'Content-Type: application/json' -d '{"email_id":"email-001"}'
curl http://127.0.0.1:8000/audit
```

## What changed
- Added Worker and Orchestrator classes for local workflow separation.
- Added run IDs, rule version and explicit review reason in results/audit.
- Added numeric validation and HighValue boundary tests.
- Added missing expected label for email-013 and end-to-end local workflow test.
- Added localhost-only HTTP API with input validation and safe error responses.

## Limitations / next steps
- Existing confidence numbers are **illustrative fixed rule scores**, not calibrated probabilities; do not use them as evidence of model confidence.
- K1-K5 rule mapping and SelfService OR conditions must be verified against approved business rules.
- Duplicate detection is advisory and does not change primary category.
- Attachment processing uses metadata, not real file extraction.
- JSONL audit is local and not suitable for concurrent production writes.
- No authentication: never expose the local API publicly or use sensitive data.
- Rule externalisation, robust idempotency, real model adapters, Azure services and CI/CD are future tasks.

