from __future__ import annotations
from .engine import TriageEngine

class TriageWorker:
    """Runs a single classification task; no Azure or LLM dependency."""
    def __init__(self, engine: TriageEngine):
        self.engine = engine

    def execute(self, email_id: str) -> dict:
        return self.engine.triage(email_id)
