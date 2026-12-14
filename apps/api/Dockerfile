# syntax=docker/dockerfile:1.7
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/srv/apps/api:/srv/packages/docx_engine/src
WORKDIR /srv
# Install runtime dependencies directly. The repository is an application monorepo,
# not a distributable single Python package; `pip install .` invokes ambiguous
# setuptools package discovery and is not needed because PYTHONPATH is explicit.
# Optional build secret `extra_ca`: a CA bundle for networks that intercept TLS
# (docker-compose.proxy-ca.yml). Not stored in the image.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi \
 && pip install --no-cache-dir \
    'fastapi>=0.115,<1.0' \
    'uvicorn[standard]>=0.30,<1.0' \
    'python-docx>=1.1,<2.0' \
    'lxml>=5.2' \
    'pydantic>=2.7,<3.0' \
    'pydantic-settings>=2.4,<3.0' \
    'sqlalchemy>=2.0,<3.0' \
    'alembic>=1.13,<2.0' \
    'psycopg[binary]>=3.2,<4.0' \
    'argon2-cffi>=23.1,<26.0' \
    'python-multipart>=0.0.9' \
    'defusedxml>=0.7.1' \
    'cryptography>=42.0' \
    'redis>=5.0,<7.0' \
 && groupadd --system --gid 10001 privatepapers \
 && useradd --system --uid 10001 --gid 10001 app \
 && mkdir -p /srv/private-storage \
 && chown root:10001 /srv/private-storage \
 && chmod 2770 /srv/private-storage
COPY packages ./packages
COPY apps/api ./apps/api
USER 10001
WORKDIR /srv/apps/api
EXPOSE 8000
CMD ["uvicorn", "app.main:create", "--factory", "--host", "0.0.0.0", "--port", "8000"]
