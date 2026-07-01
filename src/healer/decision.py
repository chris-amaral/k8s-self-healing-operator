"""Lógica PURA de decisão de remediação.

Nenhum import do kubernetes aqui: recebe um `PodState` + `Policy` e devolve
uma `Decision`. É a peça que os testes exercitam exaustivamente.

Matriz de decisão (resumo):
- opt-out via annotation            -> NONE
- pod saudável (Running + ready)    -> NONE
- Pending preso                     -> ESCALATE (não há o que reiniciar)
- OOMKilled repetido (>= threshold) -> ESCALATE (reiniciar só mascara o vazamento)
- OOMKilled pontual                 -> RESTART
- CrashLoopBackOff (>= threshold)   -> RESTART
- Failed / not-ready sem motivo     -> RESTART
- restarts acima do threshold       -> RESTART
- caso contrário                    -> NONE
"""

from __future__ import annotations

from .models import (
    Action,
    Decision,
    PodState,
    Policy,
    REASON_CRASHLOOP,
    REASON_OOMKILLED,
)


def decide(pod: PodState, policy: Policy | None = None) -> Decision:
    """Decide a ação de remediação para um pod. Função pura e determinística."""
    policy = policy or Policy()

    def build(action: Action, reason: str) -> Decision:
        needs_approval = action.is_destructive and policy.require_approval
        return Decision(
            pod=pod.name,
            namespace=pod.namespace,
            action=action,
            reason=reason,
            needs_approval=needs_approval,
        )

    # 1. Respeitar opt-out explícito do workload.
    if pod.opt_out:
        return build(Action.NONE, "workload marcado como self-healing.io/enabled=false")

    # 2. Pod saudável não precisa de nada.
    if pod.phase == "Running" and pod.ready:
        return build(Action.NONE, "pod Running e Ready — nenhuma ação necessária")

    # 3. Pod preso em Pending: reiniciar não resolve (falta de schedule/recurso).
    if pod.phase == "Pending" and policy.pending_escalate:
        return build(
            Action.ESCALATE,
            "pod preso em Pending — provável falta de recurso/schedule, requer humano",
        )

    # 4. OOMKilled repetido indica vazamento/limite baixo: escalar em vez de reiniciar.
    if pod.reason == REASON_OOMKILLED:
        if pod.restart_count >= policy.oom_escalate_threshold:
            return build(
                Action.ESCALATE,
                f"OOMKilled repetido ({pod.restart_count}x >= "
                f"{policy.oom_escalate_threshold}) — reiniciar mascararia o problema",
            )
        return build(Action.RESTART, "OOMKilled pontual — reiniciar o pod")

    # 5. CrashLoopBackOff acima do threshold: reiniciar.
    if pod.reason == REASON_CRASHLOOP:
        if pod.restart_count >= policy.restart_threshold:
            return build(
                Action.RESTART,
                f"CrashLoopBackOff com {pod.restart_count} restarts "
                f"(>= {policy.restart_threshold}) — reiniciar o pod",
            )
        return build(
            Action.NONE,
            f"CrashLoopBackOff com {pod.restart_count} restarts "
            f"(< {policy.restart_threshold}) — aguardar backoff",
        )

    # 6. Muitos restarts sem motivo específico mapeado.
    if pod.restart_count >= policy.restart_threshold:
        return build(
            Action.RESTART,
            f"{pod.restart_count} restarts (>= {policy.restart_threshold}) — reiniciar o pod",
        )

    # 7. Failed ou not-ready sem motivo claro: tentativa conservadora de restart.
    if pod.phase == "Failed" or not pod.ready:
        return build(
            Action.RESTART,
            f"pod em phase={pod.phase} ready={pod.ready} — reiniciar o pod",
        )

    return build(Action.NONE, "estado não mapeado como acionável — nenhuma ação")
