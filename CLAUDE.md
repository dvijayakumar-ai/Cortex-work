# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Agent Phoenix is a **personal learning prototype**, not a production system. It triages synthetic bank-style emails (`data/emails.json`) into categories using deterministic Python rules — no LLM, no Azure/Bifrost/Bedrock/Cuscal integration, no real email routing or deletion. Treat this repo as independent from sibling directories under `/home/tvanlaun/documents/`.

## Commands

```bash
python -m unittest discover -s tests -v   # run all tests
python -m unittest tests.test_engine -v    # run one test module
python -m phoenix_triage                   # start the local triage API (127.0.0.1:8000)
```

API usage (local-only, no auth — never expose publicly or feed it real data):
```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/emails
curl -X POST http://127.0.0.1:8000/triage -H 'Content-Type: application/json' -d '{"email_id":"email-001"}'
curl http://127.0.0.1:8000/audit
```

There is no lint/build config; Python 3.10+ (uses `X | None` union syntax) is required.

## Architecture

Pipeline: `TriageEngine` (classification rules) → `TriageWorker` (thin execution wrapper, no external deps) → `TriageOrchestrator` (runs the worker, then appends to the audit log) → `JsonlAuditLog` (metadata-only JSONL persistence).

- **`engine.py`** is where all business logic lives. `TriageEngine.triage(email_id)` runs `_classify` (an ordered waterfall of rules — attachment/sensitivity/conflicting-amount checks first, then category-specific keyword matching, falling through to `ManualReview`) and `_find_duplicate` (exact-copy detection via body+attachment fingerprint, then same-thread suppression, then a scored cross-conversation heuristic gated by `CONFIDENCE_THRESHOLD`). Every result always carries `requires_human_review: True` and `deletion_performed: False` — this engine never auto-acts, even for `SelfService` candidates.
- Rule order in `_classify` matters: e.g. a MIP-specific "new request" must match before the generic "Recalls" keywords, and HighValue (amount ≥ `HIGH_VALUE_THRESHOLD`, boundary-inclusive) is checked before Replies/Updates/Recalls keyword buckets.
- `SELF_SERVICE_SENDER` must match exactly (casefolded) — forwarded/spoofed senders never classify as `SelfService`.
- `INSTRUCTION_PATTERNS` defends against prompt-injection-style text embedded in email bodies (e.g. "ignore previous instructions"): such text is flagged (`embedded_instruction_flag`) and appended to `reason`, never acted on.
- **`audit.py`** deliberately excludes `body`, `sender`, and other sensitive/raw fields from persisted records — only label/confidence/route/flags are written. When touching audit output, preserve this allowlist approach rather than widening it.
- **`api.py`** defines `create_server(data_path, audit_path, port)` which builds the engine/worker/orchestrator stack and wires a `BaseHTTPRequestHandler` with its own strict validation (body size cap, required `email_id` string, narrow exception-to-status-code mapping). Note: `__main__.py` imports `TriageRequestHandler` from `.api`, which is not actually defined there (`api.py` only exports `create_server`) — this is a pre-existing mismatch, not a refactor target unless explicitly asked.
- Tests in `tests/test_engine.py` double as the specification for classification behavior (expected label per sample email, boundary values, precedence rules, duplicate-detection kinds, audit redaction). When changing `engine.py` rules, check these tests for the intended behavior first.
