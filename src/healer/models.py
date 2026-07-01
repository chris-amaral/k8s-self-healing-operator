"""Modelos de dados puros do healer (sem dependência do kubernetes client).

Manter estes tipos livres de I/O é o que torna a lógica de decisão 100%
testável com dados/mocks, sem precisar de um cluster real.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Action(str, Enum):
    """Ações possíveis de remediação, da menos à mais invasiva."""

    NONE = "none"          # nada a fazer
    RESTART = "restart"    # deletar o pod para o controller recriá-lo
    CORDON = "cordon"      # isolar o node (destrutiva -> exige aprovação)
    SCALE_UP = "scale_up"  # aumentar réplicas do workload (destrutiva)
    ESCALATE = "escalate"  # abrir incidente / paginar humano

    @property
    def is_destructive(self) -> bool:
        """Ações que mudam capacidade/topologia exigem human-in-the-loop."""
        return self in {Action.CORDON, Action.SCALE_UP}


# Motivos relevantes reportados pelo kubelet no container status.
REASON_CRASHLOOP = "CrashLoopBackOff"
REASON_OOMKILLED = "OOMKilled"


@dataclass(frozen=True)
class PodState:
    """Snapshot do estado de um pod, já extraído do objeto do k8s.

    É deliberadamente um dado plano: o runner traduz o objeto do kubernetes
    client para este DTO, e a decisão opera só sobre ele.
    """

    name: str
    namespace: str = "default"
    phase: str = "Running"            # Pending | Running | Succeeded | Failed | Unknown
    ready: bool = True
    restart_count: int = 0
    reason: str | None = None         # CrashLoopBackOff | OOMKilled | ...
    node: str | None = None
    annotations: dict[str, str] = field(default_factory=dict)

    @property
    def opt_out(self) -> bool:
        """Permite que um workload se marque como fora do escopo do healer."""
        return self.annotations.get("self-healing.io/enabled", "true").lower() == "false"


@dataclass(frozen=True)
class Policy:
    """Thresholds configuráveis (carregados do ConfigMap em produção)."""

    restart_threshold: int = 3      # restarts p/ agir em CrashLoopBackOff
    oom_escalate_threshold: int = 2  # OOMs repetidos -> escalar (não só reiniciar)
    pending_escalate: bool = True    # pod preso em Pending -> escalar
    require_approval: bool = True    # ações destrutivas exigem aprovação humana


@dataclass(frozen=True)
class Decision:
    """Resultado auditável de uma avaliação."""

    pod: str
    namespace: str
    action: Action
    reason: str                      # explicação humana da decisão
    needs_approval: bool = False     # True se é destrutiva e falta aprovação
