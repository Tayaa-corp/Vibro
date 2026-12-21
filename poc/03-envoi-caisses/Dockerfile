FROM rclone/rclone:1.76.1 AS rclone

FROM python:3.12-slim
COPY --from=rclone /usr/local/bin/rclone /usr/local/bin/rclone
RUN pip install --no-cache-dir paramiko==4.0.0 pytest==8.4.2 PyYAML==6.0.3 jsonschema==4.25.1
WORKDIR /poc
ENV PYTHONPATH=/poc PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
