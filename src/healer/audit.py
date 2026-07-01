"""Audit log estruturado (JSON por linha) de cada decisão e execução.

Cada linha é um evento autocontido — fácil de mandar para Loki/ELK e reconstruir
o "por que o operator agiu" em um post-mortem.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import TextIO

from .models import Decision


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def audit_event(
    decision: Decision,
    *,
    dry_run: bool,
    executed: bool,
    detail: str = "",
) -> dict:
    """Monta o dicionário estruturado de auditoria de uma decisão."""
    return {
        "ts": _now_iso(),
        "event": "remediation_decision",
        "pod": decision.pod,
        "namespace": decision.namespace,
        "action": decision.action.value,
        "reason": decision.reason,
        "destructive": decision.action.is_destructive,
        "needs_approval": decision.needs_approval,
        "dry_run": dry_run,
        "executed": executed,
        "detail": detail,
    }


def emit(event: dict, stream: TextIO | None = None) -> str:
    """Serializa o evento como uma linha JSON e escreve no stream (stdout)."""
    line = json.dumps(event, ensure_ascii=False, sort_keys=True)
    (stream or sys.stdout).write(line + "\n")
    return line
