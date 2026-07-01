# Imagem enxuta e sem root — princípio de menor privilégio também no container.
FROM python:3.12-slim AS base

# Não escrever .pyc e log sem buffer (melhor para observabilidade).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Instala dependências primeiro para aproveitar cache de camadas.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código-fonte.
COPY src/ ./src/

# Usuário não-root dedicado.
RUN groupadd --system healer && \
    useradd --system --gid healer --uid 10001 healer && \
    chown -R healer:healer /app
USER 10001

# Padrão seguro: dry-run. Sobrescreva o entrypoint/args para --apply.
ENTRYPOINT ["python", "-m", "src.healer.cli"]
