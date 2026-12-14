# syntax=docker/dockerfile:1.7
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/srv/packages/docx_engine/src:/srv
WORKDIR /srv
# Keep the worker's runtime dependencies explicit and aligned with the API image.
# pydantic-settings is required by apps.api.app.core.config.Settings; omitting it
# makes the container fail immediately at import time.
# Optional build secret `extra_ca`: a CA bundle for networks that intercept TLS
# (docker-compose.proxy-ca.yml). Not stored in the image.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi \
 && pip install --no-cache-dir \
    'fastapi>=0.115,<1.0' \
    'python-docx>=1.1,<2.0' \
    'lxml>=5.2' \
    'pydantic>=2.7,<3.0' \
    'pydantic-settings>=2.4,<3.0' \
    'sqlalchemy>=2.0,<3.0' \
    'psycopg[binary]>=3.2,<4.0' \
    'argon2-cffi>=23.1,<26.0' \
    'python-multipart>=0.0.9' \
    'defusedxml>=0.7.1' \
    'cryptography>=42.0' \
    'redis>=5.0,<7.0' \
 && groupadd --system --gid 10001 privatepapers \
 && useradd --system --uid 10002 --gid 10001 worker \
 && mkdir -p /srv/private-storage \
 && chown root:10001 /srv/private-storage \
 && chmod 2770 /srv/private-storage
COPY packages ./packages
COPY apps/api ./apps/api
COPY apps/worker_docx ./apps/worker_docx
USER 10002
ENTRYPOINT ["python", "-m", "apps.worker_docx.consumer"]
