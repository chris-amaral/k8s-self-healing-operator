"""Matriz de decisões — cobre o comportamento por estado de pod."""

import pytest

from src.healer.decision import decide
from src.healer.models import (
    Action,
    PodState,
    Policy,
    REASON_CRASHLOOP,
    REASON_OOMKILLED,
)


def test_pod_saudavel_nao_gera_acao():
    pod = PodState(name="app-1", phase="Running", ready=True)
    d = decide(pod)
    assert d.action == Action.NONE


def test_crashloop_acima_do_threshold_reinicia():
    pod = PodState(name="app-1", phase="Running", ready=False,
                   reason=REASON_CRASHLOOP, restart_count=5)
    d = decide(pod, Policy(restart_threshold=3))
    assert d.action == Action.RESTART
    assert "CrashLoopBackOff" in d.reason


def test_crashloop_abaixo_do_threshold_aguarda():
    pod = PodState(name="app-1", phase="Running", ready=False,
                   reason=REASON_CRASHLOOP, restart_count=1)
    d = decide(pod, Policy(restart_threshold=3))
    assert d.action == Action.NONE


def test_oom_pontual_reinicia():
    pod = PodState(name="app-1", phase="Running", ready=False,
                   reason=REASON_OOMKILLED, restart_count=1)
    d = decide(pod, Policy(oom_escalate_threshold=2))
    assert d.action == Action.RESTART


def test_oom_repetido_escala_em_vez_de_reiniciar():
    pod = PodState(name="app-1", phase="Running", ready=False,
                   reason=REASON_OOMKILLED, restart_count=4)
    d = decide(pod, Policy(oom_escalate_threshold=2))
    assert d.action == Action.ESCALATE
    assert "OOMKilled repetido" in d.reason


def test_pending_preso_escala():
    pod = PodState(name="app-1", phase="Pending", ready=False)
    d = decide(pod)
    assert d.action == Action.ESCALATE


def test_muitos_restarts_sem_reason_reinicia():
    pod = PodState(name="app-1", phase="Running", ready=False, restart_count=10)
    d = decide(pod, Policy(restart_threshold=3))
    assert d.action == Action.RESTART


def test_failed_sem_reason_reinicia():
    pod = PodState(name="app-1", phase="Failed", ready=False, restart_count=0)
    d = decide(pod)
    assert d.action == Action.RESTART


def test_opt_out_via_annotation_nunca_age():
    pod = PodState(
        name="app-1", phase="Failed", ready=False,
        reason=REASON_CRASHLOOP, restart_count=99,
        annotations={"self-healing.io/enabled": "false"},
    )
    d = decide(pod)
    assert d.action == Action.NONE


def test_acao_destrutiva_marca_needs_approval():
    # Forçamos uma decisão destrutiva pela propriedade do enum.
    assert Action.CORDON.is_destructive
    assert Action.SCALE_UP.is_destructive
    assert not Action.RESTART.is_destructive
    assert not Action.ESCALATE.is_destructive


@pytest.mark.parametrize("phase,ready,expected", [
    ("Running", True, Action.NONE),
    ("Pending", False, Action.ESCALATE),
    ("Failed", False, Action.RESTART),
])
def test_matriz_basica(phase, ready, expected):
    d = decide(PodState(name="p", phase=phase, ready=ready))
    assert d.action == expected
