# n8n with the Python environment that the workflow commands need.
# Build it from the repository root, through compose.yml.
FROM n8nio/n8n:2.50.21-debian@sha256:6333b610015d79049b2d3e0b440188836ff34ea61e90f20b8a2a97b075e78326

USER root

# This base image has no package manager, so uv installs Python.
COPY --from=ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d /uv /usr/local/bin/uv
COPY requirements.txt /tmp/requirements.txt
RUN export UV_PYTHON_INSTALL_DIR=/opt/python \
    && uv venv --python 3.11 --managed-python /opt/gap \
    && uv pip install --python /opt/gap/bin/python --no-cache --require-hashes -r /tmp/requirements.txt \
    && /opt/gap/bin/python -c "import duckdb, pandas, pyarrow"

ENV PATH="/opt/gap/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PROJECT_ROOT_DIR=/workspace

WORKDIR /workspace
RUN mkdir -p /workspace/data/raw/landing/olist /workspace/logs \
    && chown -R node:node /workspace
COPY --chown=node:node src ./src
COPY --chown=node:node scripts ./scripts
COPY --chown=node:node contracts ./contracts
COPY --chown=node:node config ./config
COPY --chown=node:node sql ./sql
COPY --chown=node:node docs ./docs
COPY --chown=node:node workflows/n8n/local/*.json ./workflows/n8n/local/

USER node
