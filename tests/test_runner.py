"""Segurança do dry-run e do human-in-the-loop no runner."""

from src.healer.models import PodState, Policy, Action, REASON_CRASHLOOP
from src.healer.runner import Remediator, RecordingExecutor


CRASHING = PodState(name="app-1", phase="Running", ready=False,
                    reason=REASON_CRASHLOOP, restart_count=5)


def test_dry_run_nunca_executa():
    ex = RecordingExecutor()
    r = Remediator(policy=Policy(), dry_run=True, executor=ex)
    decision, executed = r.process(CRASHING)
    assert decision.action == Action.RESTART   # decide corretamente
    assert executed is False                    # mas não age
    assert ex.calls == []                       # executor nunca foi chamado


def test_dry_run_e_o_padrao():
    r = Remediator(policy=Policy())
    assert r.dry_run is True
    assert r.approved is False


def test_apply_executa_acao_nao_destrutiva():
    ex = RecordingExecutor()
    r = Remediator(policy=Policy(), dry_run=False, executor=ex)
    decision, executed = r.process(CRASHING)
    assert executed is True
    assert ex.calls == [decision]


def test_acao_destrutiva_sem_aprovacao_e_bloqueada():
    # Pod que resultaria em SCALE_UP/CORDON é difícil de derivar da política atual,
    # então validamos o gate diretamente: needs_approval + not approved => bloqueio.
    from src.healer.models import Decision

    ex = RecordingExecutor()
    r = Remediator(policy=Policy(require_approval=True), dry_run=False,
                   approved=False, executor=ex)
    destructive = Decision(pod="p", namespace="default", action=Action.CORDON,
                           reason="node ruim", needs_approval=True)
    # Injetamos a decisão via monkeypatch do evaluate para testar o gate.
    r.evaluate = lambda pod: destructive  # type: ignore
    decision, executed = r.process(PodState(name="p"))
    assert executed is False
    assert ex.calls == []


def test_acao_destrutiva_com_aprovacao_executa():
    from src.healer.models import Decision

    ex = RecordingExecutor()
    r = Remediator(policy=Policy(require_approval=True), dry_run=False,
                   approved=True, executor=ex)
    destructive = Decision(pod="p", namespace="default", action=Action.CORDON,
                           reason="node ruim", needs_approval=True)
    r.evaluate = lambda pod: destructive  # type: ignore
    decision, executed = r.process(PodState(name="p"))
    assert executed is True
    assert ex.calls == [destructive]


def test_pod_saudavel_nao_chama_executor():
    ex = RecordingExecutor()
    r = Remediator(policy=Policy(), dry_run=False, executor=ex)
    _, executed = r.process(PodState(name="ok", phase="Running", ready=True))
    assert executed is False
    assert ex.calls == []


def test_run_processa_lista():
    ex = RecordingExecutor()
    r = Remediator(policy=Policy(), dry_run=True, executor=ex)
    pods = [CRASHING, PodState(name="ok", ready=True)]
    results = r.run(pods)
    assert len(results) == 2
