from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .audit import JsonlAuditLog
from .engine import TriageEngine, load_emails


ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "emails.json"
AUDIT_PATH = Path(os.environ.get("PHOENIX_AUDIT_PATH", ROOT / "data" / "audit.jsonl"))


def _load_state() -> tuple[list[dict[str, Any]], TriageEngine, JsonlAuditLog]:
    emails = load_emails(DATA_PATH)
    return emails, TriageEngine(emails), JsonlAuditLog(AUDIT_PATH)


class TriageRequestHandler(BaseHTTPRequestHandler):
    server_version = "PhoenixTriage/0.1"

    def _respond(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        emails, _, audit = _load_state()
        if path == "/health":
            self._respond(200, {"status": "ok", "mode": "synthetic-demo"})
        elif path == "/emails":
            self._respond(
                200,
                [
                    {
                        "email_id": email["email_id"],
                        "sender": email["sender"],
                        "subject": email["subject"],
                        "received_at": email["received_at"],
                    }
                    for email in emails
                ],
            )
        elif path == "/audit":
            self._respond(200, audit.read())
        else:
            self._respond(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/triage":
            self._respond(404, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4096:
                self._respond(400, {"error": "Request body must be between 1 and 4096 bytes"})
                return
            payload = json.loads(self.rfile.read(length))
            email_id = payload.get("email_id") if isinstance(payload, dict) else None
            if not isinstance(email_id, str) or not email_id:
                self._respond(400, {"error": "email_id is required"})
                return
            _, engine, audit = _load_state()
            result = engine.triage(email_id)
            audit.append(result)
            self._respond(200, result)
        except json.JSONDecodeError:
            self._respond(400, {"error": "Request body must contain valid JSON"})
        except KeyError:
            self._respond(404, {"error": "Sample email not found"})
        except (OSError, ValueError) as error:
            self._respond(500, {"error": str(error)})

    def log_message(self, format: str, *args: Any) -> None:
        # Avoid logging request data that could contain sensitive email content.
        return
