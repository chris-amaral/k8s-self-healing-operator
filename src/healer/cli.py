"""CLI do operator. Padrão --dry-run; --apply exige intenção explícita.

Modos:
- (padrão)  dry-run: lê o estado (de um arquivo JSON, útil para demo/testes) e
  imprime as decisões + audit log, sem tocar no cluster.
- --apply   liga a execução real (ainda respeitando human-in-the-loop).
- --approve concede aprovação para ações destrutivas.

Em produção o loop viria de um watch do kubernetes; aqui aceitamos um arquivo
`--from-file` para manter a CLI executável e determinística sem cluster.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .models import PodState, Policy
from .runner import Remediator


def _load_pods(path: str) -> list[PodState]:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    return [PodState(**item) for item in raw]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="healer", description="k8s self-healing operator")
    p.add_argument("--from-file", help="JSON com lista de estados de pods (modo demo/offline)")
    p.add_argument("--apply", action="store_true", help="executa de verdade (desliga o dry-run)")
    p.add_argument("--approve", action="store_true", help="aprova ações destrutivas (human-in-loop)")
    p.add_argument("--restart-threshold", type=int, default=3)
    p.add_argument("--oom-escalate-threshold", type=int, default=2)
    p.add_argument(
        "--no-require-approval",
        action="store_true",
        help="(perigoso) permite ações destrutivas sem aprovação",
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    policy = Policy(
        restart_threshold=args.restart_threshold,
        oom_escalate_threshold=args.oom_escalate_threshold,
        require_approval=not args.no_require_approval,
    )
    remediator = Remediator(policy=policy, dry_run=not args.apply, approved=args.approve)

    if not args.from_file:
        print("Nenhuma fonte de estado (--from-file). Em cluster usaríamos um watch.", file=sys.stderr)
        return 2

    pods = _load_pods(args.from_file)
    remediator.run(pods)  # cada decisão é emitida como linha JSON de auditoria
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
