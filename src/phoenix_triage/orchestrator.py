from __future__ import annotations
from .audit import JsonlAuditLog
from .worker import TriageWorker

class TriageOrchestrator:
    """Coordinates a local worker and audit; does not route real emails."""
    def __init__(self, worker: TriageWorker, audit: JsonlAuditLog):
        self.worker = worker
        self.audit = audit

    def run(self, email_id: str) -> dict:
        result = self.worker.execute(email_id)
        self.audit.append(result)
        return result
