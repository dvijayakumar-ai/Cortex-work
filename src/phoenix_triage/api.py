from __future__ import annotations
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from .engine import TriageEngine, load_emails
from .audit import JsonlAuditLog
from .worker import TriageWorker
from .orchestrator import TriageOrchestrator

log = logging.getLogger(__name__)

def create_server(data_path: Path, audit_path: Path, port: int = 8000, host: str = "127.0.0.1"):
    emails = load_emails(data_path)
    audit = JsonlAuditLog(audit_path)
    orchestrator = TriageOrchestrator(TriageWorker(TriageEngine(emails)), audit)
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, payload):
            raw = json.dumps(payload).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def do_GET(self):
            route = urlparse(self.path).path
            if route == '/health': return self.respond(200, {'status':'ok'})
            if route == '/emails': return self.respond(200, [{'email_id': e['email_id'], 'subject': e.get('subject','')} for e in emails])
            if route == '/audit':
                try: return self.respond(200, audit.read())
                except (OSError, ValueError):
                    log.exception('Audit read failed')
                    return self.respond(500, {'error':'Internal processing error'})
            return self.respond(404, {'error':'Not found'})
        def do_POST(self):
            if urlparse(self.path).path != '/triage': return self.respond(404, {'error':'Not found'})
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if size < 1 or size > 16384: return self.respond(400, {'error':'Invalid request size'})
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict) or not isinstance(payload.get('email_id'), str) or not payload['email_id'].strip():
                    return self.respond(400, {'error':'email_id is required'})
                result = orchestrator.run(payload['email_id'])
                return self.respond(200, result)
            except (ValueError, json.JSONDecodeError):
                return self.respond(400, {'error':'Invalid request'})
            except KeyError:
                return self.respond(404, {'error':'Email not found'})
            except OSError:
                log.exception('Triage or audit failed')
                return self.respond(500, {'error':'Internal processing error'})
    return ThreadingHTTPServer((host, port), Handler)

