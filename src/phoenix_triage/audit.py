from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class JsonlAuditLog:
    """Append metadata-only audit entries; never persist message content."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, result: dict[str, Any]) -> dict[str, Any]:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": result["run_id"],
            "rule_version": result["rule_version"],
            "email_id": result["email_id"],
            "label": result["label"],
            "confidence": result["confidence"],
            "route": result["route"],
            "requires_human_review": result["requires_human_review"],
            "duplicate": result["duplicate"],
            "embedded_instruction_flag": result["embedded_instruction_flag"],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(record, separators=(",", ":")) + "\n")
        return record

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as source:
            return [json.loads(line) for line in source if line.strip()]
