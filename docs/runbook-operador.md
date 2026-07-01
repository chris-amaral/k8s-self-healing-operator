# Runbook — Operar o self-healing-operator

> Autor: Christopher Amaral

Guia de operação do controller: instalar, rodar em dry-run, ligar remediação e
ajustar políticas.

## Modos de execução

| Modo | Comando | Comportamento |
|------|---------|---------------|
| Dry-run (padrão) | `python -m src.healer.cli --from-file pods.json` | Decide e audita, **não age** |
| Apply | adicionar `--apply` | Executa ações não-destrutivas |
| Apply + aprovação | adicionar `--apply --approve` | Libera ações destrutivas (cordon/scale) |
| Sem aprovação (perigoso) | `--no-require-approval` | Remove o gate humano — evitar |

## Rodar localmente (offline, sem cluster)

```bash
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cat > /tmp/pods.json <<'JSON'
[{"name":"crash-1","phase":"Running","ready":false,"reason":"CrashLoopBackOff","restart_count":5}]
JSON
python -m src.healer.cli --from-file /tmp/pods.json
```

Cada decisão sai como uma linha JSON de auditoria em stdout.

## Instalar no cluster

```bash
kubectl create namespace self-healing
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml   # sobe em dry-run (args vazios)
```

## Ligar a remediação real

```bash
# Só após validar as decisões em dry-run:
kubectl set args deploy/self-healing-operator -n self-healing operator='--apply'
```

## Ajustar políticas (thresholds)

Editar `k8s/configmap.yaml` e reaplicar — não exige rebuild de imagem:

```bash
kubectl apply -f k8s/configmap.yaml
kubectl rollout restart deploy/self-healing-operator -n self-healing
```

## Verificações rápidas

```bash
# Está rodando?
kubectl get deploy self-healing-operator -n self-healing

# RBAC mínimo aplicado?
kubectl auth can-i delete pods --as=system:serviceaccount:self-healing:self-healing-operator -n self-healing

# Decisões recentes.
kubectl logs deploy/self-healing-operator -n self-healing --tail=50
```

## Rollback

```bash
# Voltar para dry-run (mais seguro que remover o operator).
kubectl set args deploy/self-healing-operator -n self-healing operator=''
# Remover por completo.
kubectl delete -f k8s/
```
