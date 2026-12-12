FROM prefetchguard-langflow:ci

USER root

COPY --chown=1000:0 tests/integration/langflow/synthetic_retriever.py \
    /app/prefetchguard_components/prefetchguard/synthetic_retriever.py
COPY --chown=1000:0 tests/integration/langflow/synthetic_bypass_probe.py \
    /app/prefetchguard_components/prefetchguard/synthetic_bypass_probe.py
RUN chmod -R a+rX /app/prefetchguard_components \
    && PYTHONPATH=/app/prefetchguard_components/prefetchguard python -c 'import synthetic_retriever, synthetic_bypass_probe'

USER user
