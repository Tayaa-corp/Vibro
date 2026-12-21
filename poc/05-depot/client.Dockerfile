FROM rclone/rclone:1.76.1 AS rclone
FROM versity/versitygw:v1.12.0 AS vgw
FROM python:3.13-slim
COPY --from=rclone /usr/local/bin/rclone /usr/local/bin/rclone
COPY --from=vgw /usr/local/bin/versitygw /usr/local/bin/versitygw
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONWARNINGS=ignore PYTHONPATH=/poc
