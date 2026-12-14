# syntax=docker/dockerfile:1
# Python 3.15.3 (8 de diciembre de 2026).
FROM python:3.15.3-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Librerías de sistema para WeasyPrint (recibos PDF) y la fuente del recibo.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# --require-hashes: pip rechaza cualquier archivo cuyo hash no esté en el lockfile.
# --only-binary: solo ruedas (wheels); nunca se ejecuta un setup.py al instalar.
COPY requirements.txt .
RUN pip install --require-hashes --only-binary=:all: --no-deps -r requirements.txt

# Usuario sin privilegios; la carpeta de media se crea con su dueño para que el
# volumen con nombre la herede.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data/media \
    && chown app:app /app /data/media
USER app

COPY --chown=app:app . .

EXPOSE 8000
ENTRYPOINT ["sh", "./entrypoint.sh"]
