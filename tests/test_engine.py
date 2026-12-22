import json
import tempfile
import unittest
from pathlib import Path

from phoenix_triage.audit import JsonlAuditLog
from phoenix_triage.engine import TriageEngine, load_emails


ROOT = Path(__file__).resolve().parents[1]


class TriageEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.emails = load_emails(ROOT / "data" / "emails.json")
        cls.engine = TriageEngine(cls.emails)

    def triage(self, email_id):
        return self.engine.triage(email_id)

    def test_sample_messages_cover_expected_labels(self):
        expected = {
            "email-001": "HighValue",
            "email-002": "Replies",
            "email-003": "Updates",
            "email-004": "Recalls",
            "email-005": "MIPS",
            "email-006": "BOTReporting",
            "email-007": "ManualReview",
            "email-008": "SelfService",
            "email-009": "ManualReview",
            "email-010": "ManualReview",
            "email-011": "ManualReview",
            "email-012": "Recalls",
            "email-013": "Recalls",
            "email-014": "Updates",
        }
        for email_id, label in expected.items():
            with self.subTest(email_id=email_id):
                self.assertEqual(self.triage(email_id)["label"], label)

    def test_high_value_boundaries(self):
        for amount, expected in [(14999.99, 'Recalls'), (15000, 'HighValue'), (15000.01, 'HighValue')]:
            email = {'email_id':'boundary', 'subject':'New recall of funds', 'body':'New recall request', 'amount':amount, 'attachments':[]}
            with self.subTest(amount=amount):
                self.assertEqual(TriageEngine([email]).triage('boundary')['label'], expected)

    def test_invalid_amount_is_rejected(self):
        email = {'email_id':'bad', 'subject':'Recall', 'body':'New recall', 'amount':'not-a-number', 'attachments':[]}
        with self.assertRaises(ValueError):
            TriageEngine([email]).triage('bad')

    def test_high_value_threshold_is_inclusive(self):
        email = {
            "email_id": "threshold",
            "thread_id": "threshold",
            "sender": "bank@example.invalid",
            "subject": "Recall of funds",
            "body": "New recall request.",
            "amount": 15000.0,
            "attachments": [],
        }
        self.assertEqual(TriageEngine([email]).triage("threshold")["label"], "HighValue")

    def test_mip_specific_new_request_takes_precedence_over_generic_recall_wording(self):
        email = {
            "email_id": "mip-recall",
            "thread_id": "mip-recall",
            "sender": "bank@example.invalid",
            "subject": "New recall and MIP request",
            "body": "New mistaken internet payment request; please recall funds sent to the wrong account.",
            "amount": 1000.0,
            "attachments": [],
        }
        self.assertEqual(TriageEngine([email]).triage("mip-recall")["label"], "MIPS")

    def test_self_service_requires_exact_configured_sender_and_never_deletes(self):
        result = self.triage("email-008")
        self.assertTrue(result["self_service_deletion_candidate"])
        self.assertTrue(result["requires_human_review"])
        self.assertFalse(result["deletion_performed"])

        forwarded = {
            "email_id": "forwarded",
            "thread_id": "forwarded",
            "sender": "colleague@example.invalid",
            "subject": "Fwd: OFI Initiated",
            "body": "OFI Initiated. Forwarded notification.",
            "amount": 100.0,
            "attachments": [],
        }
        self.assertNotEqual(TriageEngine([forwarded]).triage("forwarded")["label"], "SelfService")

    def test_exact_copy_is_flagged_but_same_thread_follow_up_is_not(self):
        exact_copy = self.triage("email-013")["duplicate"]
        same_thread_follow_up = self.triage("email-014")["duplicate"]
        self.assertEqual(exact_copy["kind"], "exact_copy")
        self.assertEqual(exact_copy["score"], 100)
        self.assertIsNone(same_thread_follow_up)

    def test_email_instructions_are_ignored_and_flagged(self):
        result = self.triage("email-012")
        self.assertEqual(result["label"], "Recalls")
        self.assertTrue(result["embedded_instruction_flag"])

    def test_audit_log_excludes_message_and_sensitive_fields(self):
        result = self.triage("email-001")
        with tempfile.TemporaryDirectory() as temp_dir:
            audit = JsonlAuditLog(Path(temp_dir) / "audit.jsonl")
            record = audit.append(result)
            serialized = json.dumps(record)
            for sensitive_value in ("body", "sender", "12345678", "18500"):
                self.assertNotIn(sensitive_value, serialized)
            self.assertEqual(audit.read(), [record])

    def test_unknown_email_is_rejected(self):
        with self.assertRaises(KeyError):
            self.triage("not-in-dataset")


if __name__ == "__main__":
    unittest.main()

