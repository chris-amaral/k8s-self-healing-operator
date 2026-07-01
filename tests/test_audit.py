"""Audit log estruturado: cada decisão vira uma linha JSON completa."""

import io
import json

from src.healer.audit import audit_event, emit
from src.healer.models import Action, Decision


def test_audit_event_tem_campos_essenciais():
    d = Decision(pod="app-1", namespace="prod", action=Action.RESTART,
                 reason="crashloop")
    ev = audit_event(d, dry_run=True, executed=False, detail="dry-run")
    for key in ("ts", "event", "pod", "namespace", "action", "reason",
                "destructive", "needs_approval", "dry_run", "executed", "detail"):
        assert key in ev
    assert ev["action"] == "restart"
    assert ev["dry_run"] is True
    assert ev["executed"] is False


def test_emit_escreve_json_valido():
    d = Decision(pod="app-1", namespace="prod", action=Action.ESCALATE,
                 reason="oom repetido")
    buf = io.StringIO()
    line = emit(audit_event(d, dry_run=False, executed=True), stream=buf)
    parsed = json.loads(line)
    assert parsed["action"] == "escalate"
    assert buf.getvalue().endswith("\n")
