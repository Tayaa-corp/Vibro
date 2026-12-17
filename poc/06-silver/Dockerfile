FROM python:3.12-slim
RUN pip install --no-cache-dir --root-user-action=ignore \
    dbt-core==1.12.8 dbt-clickhouse==1.10.4 clickhouse-connect==1.14.0 defusedxml==0.7.1 pytest==9.2.0
ENV PYTHONPATH=/poc:/poc/tests PYTHONDONTWRITEBYTECODE=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false DBT_TARGET_PATH=/tmp/dbt/target DBT_LOG_PATH=/tmp/dbt/logs \
    DBT_PROJECT_DIR=/poc/transform DBT_PROFILES_DIR=/poc/transform
WORKDIR /poc
