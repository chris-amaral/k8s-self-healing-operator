# Playbook — Resposta a incidente de pods em falha

> Autor: Christopher Amaral | Fluxo: DETECTAR → MITIGAR → RESOLVER → DOCUMENTAR

Aplicável quando um workload entra em CrashLoopBackOff, OOMKilled recorrente ou
fica preso em Pending, e o self-healing-operator está no loop.

---

## 1. DETECTAR

Sinais e como confirmar:

```bash
# Pods não-Ready ou reiniciando muito no namespace.
kubectl get pods -n <ns> --field-selector=status.phase!=Running

# Motivo do último término (CrashLoopBackOff / OOMKilled).
kubectl get pod <pod> -n <ns> -o jsonpath='{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}'

# Contagem de restarts.
kubectl get pod <pod> -n <ns> -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'

# O que o operator DECIDIU (audit log estruturado, uma linha JSON por decisão).
kubectl logs deploy/self-healing-operator -n self-healing | tail -20
```

## 2. MITIGAR

Conter o impacto sem ainda resolver a causa:

```bash
# Ver o plano do operator em dry-run (nunca age) para um estado exportado.
python -m src.healer.cli --from-file /tmp/pods.json

# Se o operator estiver em --apply e agindo demais, voltar para dry-run:
kubectl set args deploy/self-healing-operator -n self-healing operator=''  # sem --apply
# (ou) escalar réplicas manualmente enquanto se investiga:
kubectl scale deploy/<app> -n <ns> --replicas=<n>
```

- CrashLoopBackOff acima do threshold → operator sugere/aplica **restart**.
- OOMKilled repetido → operator **escala** (não reinicia): trate como vazamento.
- Pending preso → operator **escala**: verifique recursos/afinidade/quotas.

## 3. RESOLVER

Atacar a causa raiz:

```bash
# OOM: revisar limits/requests de memória do container.
kubectl set resources deploy/<app> -n <ns> --limits=memory=<X>Mi --requests=memory=<Y>Mi

# CrashLoop por config/secret ausente: corrigir o manifesto e reaplicar.
kubectl describe pod <pod> -n <ns> | sed -n '/Events/,$p'

# Confirmar recuperação.
kubectl rollout status deploy/<app> -n <ns>
```

Só religue o `--apply` do operator depois que as decisões em dry-run baterem
com o que o plantão faria.

## 4. DOCUMENTAR

- Anexar as linhas de audit log (JSON) que mostram o que o operator decidiu.
- Registrar causa raiz, ação tomada (manual x automática) e ajuste de threshold
  se a política gerou ruído.
- Abrir follow-up se o incidente exigiu ação destrutiva com aprovação humana.
