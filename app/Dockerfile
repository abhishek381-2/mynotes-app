# =============================================================================
# Stage 1 — builder: install dependencies into a virtualenv
# =============================================================================
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# Only copy requirements first, so Docker can cache this layer.
# Rebuilding after a code change then skips the slow pip install.
COPY requirements.txt .

RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --upgrade pip && \
    /opt/venv/bin/pip install -r requirements.txt && \
    /opt/venv/bin/pip uninstall -y pip
# =============================================================================
# Stage 2 — runtime: small image, no compilers, no root
# =============================================================================
FROM python:3.12-slim AS runtime
RUN /usr/local/bin/python -m pip install --no-cache-dir --upgrade "setuptools>=78.1.1"

# Create an unprivileged user. Running as root inside a container is a real
# security finding in any scan (and an interview talking point).
RUN groupadd --gid 1001 app && \
    useradd --uid 1001 --gid app --create-home app

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_VERSION=local

# Copy the ready-made venv from the builder stage
COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=app:app . .

USER app

EXPOSE 8000

# --workers 2: two processes per pod. Tune this together with CPU limits later.
# Never use --reload in an image; it is a dev-only flag.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
