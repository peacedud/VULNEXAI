FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/apps/api:/app/services/analysis-worker
RUN --mount=type=bind,target=/src --mount=type=secret,id=combined,target=/etc/ssl/certs/ca-certificates.crt \
    python -c 'import ctypes; ctypes.CDLL("libseccomp.so.2")' && \
    PIP_CERT=/etc/ssl/certs/ca-certificates.crt pip install --disable-pip-version-check --no-cache-dir -r /src/apps/api/requirements.txt && \
    mkdir -p /app/apps && cp -r /src/apps/api /app/apps/ && \
    cp -r /src/services /src/database /src/alembic.ini /app/ && chmod -R a+rX /app
WORKDIR /app
USER 10001:10001
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8100"]
