"""CLI: modo demo offline com --from-file e padrão dry-run."""

import json

from src.healer.cli import main


def _fixture(tmp_path):
    data = [
        {"name": "crash-1", "phase": "Running", "ready": False,
         "reason": "CrashLoopBackOff", "restart_count": 5},
        {"name": "ok-1", "phase": "Running", "ready": True},
    ]
    p = tmp_path / "pods.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return str(p)


def test_cli_dry_run_por_padrao(tmp_path, capsys):
    rc = main(["--from-file", _fixture(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out.strip().splitlines()
    # duas decisões auditadas, todas em dry_run.
    events = [json.loads(line) for line in out]
    assert len(events) == 2
    assert all(ev["dry_run"] is True for ev in events)
    assert all(ev["executed"] is False for ev in events)


def test_cli_sem_fonte_retorna_erro(capsys):
    rc = main([])
    assert rc == 2
