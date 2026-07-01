"""Runner: orquestra decisão + (opcional) execução no cluster.

O import do kubernetes client é ISOLADO dentro do executor, então a lógica de
decisão e o próprio `Remediator` continuam importáveis e testáveis sem o pacote
`kubernetes` instalado e sem cluster.

Garantias de segurança:
- `dry_run=True` é o PADRÃO: nenhuma chamada de escrita é feita.
- Ações destrutivas (cordon/scale_up) só executam se `approved=True`
  (human-in-the-loop) — caso contrário viram um evento de auditoria pendente.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .audit import audit_event, emit
from .decision import decide
from .models import Action, Decision, PodState, Policy


@dataclass
class Remediator:
    """Aplica a política a uma lista de pods, emitindo auditoria por decisão.

    `executor` é injetável: em testes passamos um mock; em produção passamos
    `KubernetesExecutor`. Assim o Remediator não conhece o kubernetes client.
    """

    policy: Policy
    dry_run: bool = True                       # padrão seguro
    approved: bool = False                      # human-in-the-loop
    executor: "Executor | None" = None

    def evaluate(self, pod: PodState) -> Decision:
        """Só decide, nunca age. Útil para relatórios/planejamento."""
        return decide(pod, self.policy)

    def process(self, pod: PodState) -> tuple[Decision, bool]:
        """Decide e (se permitido) executa. Retorna (decisão, executou?)."""
        decision = self.evaluate(pod)
        executed = False
        detail = ""

        if decision.action == Action.NONE:
            detail = "sem ação"
        elif self.dry_run:
            detail = "dry-run: ação apenas sugerida, não executada"
        elif decision.needs_approval and not self.approved:
            detail = "bloqueada: ação destrutiva aguardando aprovação humana"
        else:
            if self.executor is None:
                detail = "sem executor configurado — ação não aplicada"
            else:
                detail = self.executor.execute(decision)
                executed = True

        emit(audit_event(decision, dry_run=self.dry_run, executed=executed, detail=detail))
        return decision, executed

    def run(self, pods: Iterable[PodState]) -> list[tuple[Decision, bool]]:
        return [self.process(pod) for pod in pods]


class Executor:
    """Contrato de execução. Implementações concretas aplicam a ação."""

    def execute(self, decision: Decision) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class RecordingExecutor(Executor):
    """Executor de teste/dry-run local: só registra o que faria."""

    def __init__(self) -> None:
        self.calls: list[Decision] = []

    def execute(self, decision: Decision) -> str:
        self.calls.append(decision)
        return f"registrado (noop): {decision.action.value}"


class KubernetesExecutor(Executor):
    """Executor real. Importa o kubernetes client SOMENTE aqui dentro."""

    def __init__(self, load_config: Callable[[], None] | None = None) -> None:
        # Import isolado: se `kubernetes` não estiver instalado, o resto do
        # pacote continua funcionando (decisão/testes).
        from kubernetes import client, config  # noqa: F401  (import isolado)

        if load_config is not None:
            load_config()
        else:
            config.load_incluster_config()
        self._core = client.CoreV1Api()

    def execute(self, decision: Decision) -> str:  # pragma: no cover - precisa cluster
        if decision.action == Action.RESTART:
            self._core.delete_namespaced_pod(decision.pod, decision.namespace)
            return "pod deletado para recriação pelo controller"
        # cordon / scale_up / escalate seriam implementados aqui.
        return f"ação {decision.action.value} não implementada no executor"
