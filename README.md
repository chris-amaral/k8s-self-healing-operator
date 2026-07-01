# k8s-self-healing-operator

[![CI](https://github.com/chris-amaral/k8s-self-healing-operator/actions/workflows/ci.yml/badge.svg)](https://github.com/chris-amaral/k8s-self-healing-operator/actions/workflows/ci.yml)

Controller de auto-remediação de pods em Kubernetes, escrito em Python. Decide a
ação corretiva para pods em falha (CrashLoopBackOff, OOMKilled, Pending) segundo
políticas configuráveis — com **dry-run por padrão**, **audit log estruturado** e
**human-in-the-loop** para ações destrutivas.

## Sobre

Este projeto materializa a experiência de operar self-healing em produção
(-20% de trabalho manual e MTTR otimizado). A ideia central é separar a
**decisão** (lógica pura, sem cluster, 100% testável) da **execução** (runner que
fala com o kubernetes client, importado de forma isolada). Assim o operator é
seguro por construção: ele *sugere* antes de *agir*.

## O que este projeto demonstra

| Área | Demonstração |
|------|--------------|
| SRE / Self-Healing | Matriz de remediação (restart / cordon / scale_up / escalate) por política |
| Segurança operacional | Dry-run como padrão; human-in-the-loop para ações destrutivas |
| Observabilidade | Audit log estruturado (JSON por decisão) para post-mortem |
| Código testável | Lógica de decisão pura, sem dependência de cluster; kubernetes isolado no runner |
| Kubernetes | RBAC least-privilege, Deployment nonroot/hardened, ConfigMap de políticas |
| Qualidade | Suíte pytest cobrindo a matriz de decisões e a segurança do dry-run |
| CI/CD | Pipeline com app-tests, docker-build, k8s-validate e security-scan |

## Matriz de decisão

| Estado do pod | Ação | Por quê |
|---------------|------|---------|
| Running + Ready | `none` | Saudável |
| CrashLoopBackOff ≥ threshold | `restart` | Recriar o pod |
| CrashLoopBackOff < threshold | `none` | Aguardar backoff |
| OOMKilled pontual | `restart` | Recriar o pod |
| OOMKilled repetido ≥ threshold | `escalate` | Reiniciar mascararia o vazamento |
| Pending preso | `escalate` | Falta recurso/schedule; humano decide |
| Muitos restarts sem motivo | `restart` | Tentativa conservadora |
| annotation `self-healing.io/enabled=false` | `none` | Opt-out do workload |

Ações destrutivas (`cordon`, `scale_up`) exigem `--approve` (human-in-the-loop).

## Como rodar

```bash
python -m venv .venv && source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Demo offline (sem cluster): decide e imprime o audit log, sem agir.
cat > pods.json <<'JSON'
[{"name":"crash-1","phase":"Running","ready":false,"reason":"CrashLoopBackOff","restart_count":5}]
JSON
python -m src.healer.cli --from-file pods.json
```

## Como testar

```bash
PYTHONPATH=. pytest -q
```

## Deploy no cluster

```bash
kubectl create namespace self-healing
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml   # sobe em dry-run
```

Detalhes em [`docs/runbook-operador.md`](docs/runbook-operador.md).

## Documentação

- [ADR-001 — Decisões técnicas](docs/adr-001-decisoes-tecnicas.md) (kopf vs client, dry-run-first, human-in-loop)
- [Playbook — Resposta a incidente](docs/playbook-incident-response.md) (DETECTAR → MITIGAR → RESOLVER → DOCUMENTAR)
- [Runbook — Operar o operator](docs/runbook-operador.md)

## Validação

- `pytest`: suíte cobrindo a matriz de decisões, segurança do dry-run e o audit log.
- Manifests `k8s/` validados (kubeconform no CI; `yaml.safe_load` localmente).

---

Autor: **Christopher Amaral** ([`chris-amaral`](https://github.com/chris-amaral))
