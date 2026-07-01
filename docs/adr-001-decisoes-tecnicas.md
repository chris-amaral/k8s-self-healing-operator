# ADR-001 — Decisões técnicas do k8s-self-healing-operator

> Status: Aceito | Data: 2026-06 | Autor: Christopher Amaral

## Contexto

Precisávamos de um mecanismo de auto-remediação de pods que reduzisse o trabalho
manual de plantão sem introduzir risco de "o robô piorou o incidente". O objetivo
é atacar as causas mais comuns de ruído (CrashLoopBackOff, OOMKilled, pods presos
em Pending) de forma segura, auditável e reversível. Este ADR registra as três
decisões estruturantes.

---

## Decisão 1: framework — kopf vs. kubernetes client puro

| Opção | Prós | Contras |
|-------|------|---------|
| `kopf` (framework de operators) | Handlers declarativos, watch/retry prontos | Acopla a lógica ao framework; difícil testar decisão isolada |
| `kubernetes` client puro | Controle total, import isolável, lógica desacoplada | Mais código de plumbing (watch, backoff) |

**Justificativa:** optei pelo `kubernetes` client puro com a lógica de decisão
extraída para funções puras (`src/healer/decision.py`), sem nenhum import de
cluster. Isso torna 100% da regra de remediação testável com dados/mocks e
mantém o `kubernetes` importado apenas dentro do `KubernetesExecutor`.

> **Ponto importante:** Na minha vivência operando self-healing em produção, o
> que mais deu resultado (-20% de trabalho manual e MTTR menor) não foi o
> framework — foi ter a *decisão* separada da *execução*. Quando a regra é uma
> função pura, eu consigo escrever a matriz inteira de casos em teste e dormir
> tranquilo sabendo que o operator não vai "inventar" uma ação em produção.

---

## Decisão 2: dry-run como padrão

| Opção | Prós | Contras |
|-------|------|---------|
| Agir por padrão | Remediação imediata | Um bug age no cluster inteiro antes de alguém ver |
| Dry-run por padrão (`--apply` explícito) | Seguro; observa antes de agir | Exige um passo consciente para ligar a ação |

**Justificativa:** o modo padrão é `dry_run=True`: o operator decide e emite o
audit log, mas **não** executa. Só `--apply` liga a execução. Assim, subir uma
versão nova em produção significa primeiro observar as decisões que ela *tomaria*.

> **Ponto importante:** Em plataforma de pagamentos de alto volume, ação
> automática errada custa dinheiro e reputação. Rodar o auto-healing semanas em
> dry-run, comparando as decisões com o que o plantão faria na mão, foi o que
> me deu confiança para ligar o `--apply` sem medo de amplificar um incidente.

---

## Decisão 3: human-in-the-loop para ações destrutivas

| Opção | Prós | Contras |
|-------|------|---------|
| Automatizar tudo (inclusive cordon/scale) | Zero espera | Risco de cascata (isolar node saudável, escalar custo) |
| Gate humano para ações destrutivas | Contém o raio de explosão | Ação destrutiva não é instantânea |

**Justificativa:** ações não-destrutivas (RESTART de um pod) executam sob
`--apply`. Ações destrutivas (`cordon`, `scale_up`) carregam `needs_approval` e
só executam com `--approve` (ou `require_approval=false` na política, sinalizado
como perigoso). OOMKilled repetido **escala para humano** em vez de reiniciar em
loop, porque reiniciar mascara um vazamento de memória.

> **Ponto importante:** Em banco Tier 1 regulado que operei, "o operator isolou
> três nodes sozinho de madrugada" seria um incidente por si só. Deixar a ação
> destrutiva atrás de uma aprovação — e transformar OOM recorrente em página em
> vez de restart infinito — é o que separa um self-healing confiável de uma
> máquina de amplificar falhas.
