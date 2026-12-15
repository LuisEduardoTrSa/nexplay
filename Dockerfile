FROM python:3.14.7-slim AS dependencias

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
COPY requirements.txt .
RUN /opt/venv/bin/pip install -r requirements.txt \
    && /opt/venv/bin/python -m pip uninstall -y pip


FROM python:3.14.7-slim

LABEL org.opencontainers.image.source="https://github.com/LuisEduardoTrSa/nexplay"

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    DATABASE_PATH=/dados/nexplay.db \
    LOG_LEVEL=INFO \
    PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m pip uninstall -y pip \
    && useradd --system --uid 10001 --no-create-home nexplay \
    && mkdir /dados \
    && chown nexplay:nexplay /dados

WORKDIR /app
COPY --from=dependencias /opt/venv /opt/venv
COPY backend ./backend
COPY database/schema.sql ./database/schema.sql
COPY frontend ./frontend

USER nexplay
EXPOSE 8000
VOLUME ["/dados"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]

CMD ["uvicorn", "api:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
