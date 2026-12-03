# syntax=docker/dockerfile:1.7

FROM python:3.12-slim-bookworm AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels .

FROM python:3.12-slim-bookworm AS runtime
ARG VERSION=dev
ARG VCS_REF=unknown
LABEL org.opencontainers.image.title="PrefetchGuard Collector" \
      org.opencontainers.image.source="https://github.com/mojtaba-arvin/prefetchguard" \
      org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.licenses="MIT"
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PREFETCHGUARD_DB=/data/events.sqlite3
RUN groupadd --system --gid 10001 prefetchguard \
    && useradd --system --uid 10001 --gid prefetchguard \
       --home-dir /nonexistent --shell /usr/sbin/nologin prefetchguard \
    && mkdir -p /data \
    && chown 10001:10001 /data
COPY --from=build /wheels /wheels
RUN python -m pip install --no-index --find-links=/wheels prefetchguard-collector \
    && rm -rf /wheels \
    && python -m pip check
USER 10001:10001
WORKDIR /app
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)" || exit 1
ENTRYPOINT ["uvicorn", "prefetchguard_collector.asgi:app", "--host", "0.0.0.0", "--port", "8000"]
