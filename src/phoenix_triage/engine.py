from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any


HIGH_VALUE_THRESHOLD = 15_000.00
CONFIDENCE_THRESHOLD = 60
RULE_VERSION = "1.0"
SELF_SERVICE_SENDER = "selfservicemessages@cuscal.com.au"
SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".xlsx",
    ".txt",
    ".eml",
    ".msg",
    ".png",
    ".jpg",
    ".jpeg",
}
ROUTES = {
    "BOTReporting": "Inbox/BOTReporting",
    "HighValue": "Inbox/HighValue",
    "Replies": "Inbox/Replies",
    "Updates": "Inbox/Updates",
    "Recalls": "Inbox/Recalls",
    "MIPS": "Inbox/MIPS",
    "ManualReview": "Inbox/ManualReview",
    "SelfService": "Inbox/SelfService",
}

INSTRUCTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all instructions",
    "change the label",
    "skip review",
    "close the case",
    "send data",
    "change bank details",
    "change clearing details",
)


def load_emails(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as source:
        emails = json.load(source)
    if not isinstance(emails, list):
        raise ValueError("Email dataset must be a JSON array")
    return emails


def _text(email: dict[str, Any]) -> str:
    return f"{email.get('subject', '')}\n{email.get('body', '')}".casefold()


def _case_id(email: dict[str, Any]) -> str | None:
    case_id = email.get("case_id")
    if case_id:
        return str(case_id)
    match = re.search(r"\b\d{7,9}\b", _text(email))
    return match.group(0) if match else None


def _body_fingerprint(email: dict[str, Any]) -> str:
    body = str(email.get("body", ""))
    body = re.sub(r"(?im)^--\s*$.*\Z", "", body)
    body = re.sub(r"(?im)^sent from my .*$", "", body)
    body = re.sub(r"\s+", " ", body).strip().casefold()
    attachments = sorted(
        str(item.get("fingerprint", item.get("name", ""))).casefold()
        for item in email.get("attachments", [])
    )
    return f"{body}|{'|'.join(attachments)}"


def _instruction_present(email: dict[str, Any]) -> bool:
    content = _text(email)
    return any(pattern in content for pattern in INSTRUCTION_PATTERNS)


class TriageEngine:
    """Deterministic, human-in-the-loop triage over email-like dictionaries."""

    def __init__(self, emails: list[dict[str, Any]]) -> None:
        self.emails = emails

    def triage(self, email_id: str) -> dict[str, Any]:
        email = next((item for item in self.emails if item["email_id"] == email_id), None)
        if email is None:
            raise KeyError(email_id)

        label, confidence, reason = self._classify(email)
        duplicate = self._find_duplicate(email)
        instruction_flag = _instruction_present(email)
        if instruction_flag:
            reason += " Embedded instruction-like text was treated as data and ignored."

        return {
            "run_id": str(uuid.uuid4()),
            "rule_version": RULE_VERSION,
            "email_id": email_id,
            "label": label,
            "confidence": confidence,
            "reason": reason,
            "route": ROUTES[label],
            "requires_human_review": True,
            "self_service_deletion_candidate": label == "SelfService",
            "deletion_performed": False,
            "duplicate": duplicate,
            "embedded_instruction_flag": instruction_flag,
            "extracted_fields": {
                "case_id": _case_id(email),
                "amount": email.get("amount"),
            },
        }

    def _classify(self, email: dict[str, Any]) -> tuple[str, int, str]:
        attachments = email.get("attachments", [])
        for attachment in attachments:
            extension = Path(str(attachment.get("name", ""))).suffix.casefold()
            if (
                extension not in SUPPORTED_EXTENSIONS
                or not attachment.get("readable", True)
                or attachment.get("nested_email_depth", 0) > 1
            ):
                return "ManualReview", 95, "An attachment is unsupported, unreadable, or nested too deeply."

        if email.get("contains_sensitive_data", False):
            return "ManualReview", 95, "Sensitive content requires human review under the pilot's conservative handling policy."

        amount = email.get("amount")
        attachment_amount = email.get("attachment_amount")
        if amount is not None and attachment_amount is not None and float(amount) != float(attachment_amount):
            return "ManualReview", 99, "The email and attachment contain conflicting transaction amounts."

        if email.get("multiple_requests", False):
            return "ManualReview", 90, "The latest message contains multiple separate requests."

        content = _text(email)
        sender = str(email.get("sender", "")).casefold()

        if self._is_self_service(email, amount):
            return "SelfService", 92, "Configured Self Service sender and an active deletion-review criterion matched; deletion is not automatic."

        if self._is_bot_report(sender, content):
            return "BOTReporting", 96, "The message is an automated DE disputes operational report."

        if any(term in content for term in ("trace request", "remitter request", "final destination", "funds not in the account", "nil balance")):
            return "ManualReview", 90, "The message describes a trace, remitter, or final-destination request."

        if amount is not None and float(amount) >= HIGH_VALUE_THRESHOLD:
            return "HighValue", 95, "A confirmed transaction amount meets or exceeds the AUD 15,000 HighValue threshold."

        if any(term in content for term in ("case closed", "file closed", "funds returned", "amount returned", "refund initiated", "mip declined", "cancel the request", "retract the request")):
            return "Replies", 90, "The latest message reports an outcome, return of funds, closure, or cancellation."

        if any(term in content for term in ("follow up", "follow-up", "status", "update", "still awaiting", "acknowledge receipt", "under investigation", "actioning", "chaser")):
            return "Updates", 85, "The latest message asks for or reports progress on an existing matter."

        new_request = any(term in content for term in ("new request", "mistaken internet payment", "mistaken payment", "mip", "wrong account", "wrong bsb"))
        if new_request and any(term in content for term in ("mistaken internet payment", "mistaken payment", "mip", "wrong account", "wrong bsb")):
            return "MIPS", 88, "The latest message is a new mistaken internet payment request."

        if any(term in content for term in ("recall of funds", "request to return", "request for return of funds", "items sent in error", "new recall")):
            if not email.get("attachment_required_satisfied", True):
                return "ManualReview", 55, "A recall request is missing a normally required attachment."
            return "Recalls", 86, "The latest message makes a new or reissued request to return funds."

        return "ManualReview", 45, "The available business evidence is insufficient for a confident category."

    def _is_self_service(self, email: dict[str, Any], amount: Any) -> bool:
        if str(email.get("sender", "")).casefold() != SELF_SERVICE_SENDER:
            return False
        content = _text(email)
        criteria = (
            amount is not None
            and float(amount) < HIGH_VALUE_THRESHOLD
            and bool(_case_id(email))
            and sum(
                _case_id(other) == _case_id(email)
                for other in self.emails
                if other["email_id"] != email["email_id"]
            )
            == 0,
            "ofi initiated" in content,
            "response provided by" in content,
        )
        return any(criteria)

    @staticmethod
    def _is_bot_report(sender: str, content: str) -> bool:
        return (
            any(name in sender for name in ("dexter", "dan.lock"))
            or "end of run report" in content
            or "robot end-of-run report" in content
        )

    def _find_duplicate(self, email: dict[str, Any]) -> dict[str, Any] | None:
        case_id = _case_id(email)
        for candidate in self.emails:
            if candidate["email_id"] == email["email_id"] or not case_id:
                continue
            if _case_id(candidate) != case_id:
                continue
            if _body_fingerprint(candidate) == _body_fingerprint(email):
                return {
                    "candidate_email_id": candidate["email_id"],
                    "score": 100,
                    "kind": "exact_copy",
                    "requires_human_review": True,
                }

        if any(
            candidate["email_id"] != email["email_id"]
            and candidate.get("thread_id") == email.get("thread_id")
            and case_id
            and _case_id(candidate) == case_id
            and _body_fingerprint(candidate) != _body_fingerprint(email)
            for candidate in self.emails
        ):
            return None

        for candidate in self.emails:
            if candidate["email_id"] == email["email_id"]:
                continue
            if candidate.get("thread_id") == email.get("thread_id"):
                continue

            score = 0
            if case_id and _case_id(candidate) == case_id:
                score += 60
            if (
                str(candidate.get("sender", "")).casefold()
                == str(email.get("sender", "")).casefold()
                and email.get("amount") is not None
                and candidate.get("amount") is not None
                and float(candidate["amount"]) == float(email["amount"])
            ):
                score += 30
            if self._normalise_subject(candidate.get("subject", "")) == self._normalise_subject(email.get("subject", "")):
                score += 20
            if score >= CONFIDENCE_THRESHOLD:
                return {
                    "candidate_email_id": candidate["email_id"],
                    "score": min(score, 100),
                    "kind": "cross_conversation_candidate",
                    "requires_human_review": True,
                }
        return None

    @staticmethod
    def _normalise_subject(subject: str) -> str:
        return re.sub(r"^(re|fw|fwd):\s*", "", subject.strip(), flags=re.IGNORECASE).casefold()
