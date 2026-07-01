"""k8s-self-healing-operator: lógica de auto-remediação de pods.

O pacote separa DECISÃO (pura, testável, sem cluster) de EXECUÇÃO (runner que
fala com o kubernetes client). Toda ação destrutiva exige human-in-the-loop e o
modo padrão é --dry-run (só sugere, nunca age).
"""

from .models import Action, PodState, Decision, Policy
from .decision import decide

__all__ = ["Action", "PodState", "Decision", "Policy", "decide"]
