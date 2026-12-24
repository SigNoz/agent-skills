FROM otel/opentelemetry-collector-contrib:0.166.0 AS collector
FROM python:3.13-slim
RUN pip install --no-cache-dir --only-binary=:all: PyYAML==6.0.3
COPY --from=collector /otelcol-contrib /otelcol-contrib
COPY replay.py /replay.py
USER 10001:10001
WORKDIR /tmp
ENTRYPOINT ["python", "-I", "-B", "/replay.py"]
