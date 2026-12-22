import tempfile
import unittest
from pathlib import Path
from phoenix_triage.engine import TriageEngine
from phoenix_triage.worker import TriageWorker
from phoenix_triage.orchestrator import TriageOrchestrator
from phoenix_triage.audit import JsonlAuditLog

class WorkflowTests(unittest.TestCase):
    def test_worker_orchestrator_audit(self):
        email = {'email_id':'sample', 'subject':'New recall', 'body':'Recall of funds', 'amount':2000, 'attachments':[]}
        with tempfile.TemporaryDirectory() as tmp:
            audit = JsonlAuditLog(Path(tmp) / 'audit.jsonl')
            result = TriageOrchestrator(TriageWorker(TriageEngine([email])), audit).run('sample')
            self.assertEqual(result['label'], 'Recalls')
            self.assertEqual(audit.read()[0]['run_id'], result['run_id'])
            self.assertTrue(result['requires_human_review'])
