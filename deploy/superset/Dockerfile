# The stock Superset image has no PostgreSQL driver; add it.
ARG SUPERSET_IMAGE=apache/superset:4.1.2
FROM ${SUPERSET_IMAGE}
USER root
RUN pip install --no-cache-dir psycopg2-binary
USER superset
