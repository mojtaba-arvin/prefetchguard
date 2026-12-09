FROM langflowai/langflow:base-1.13.2@sha256:3c08da866809d5d9f3b6825b8aec67b5b7b6011764d2677102587fc859793f5c

USER root

COPY tests/integration/langflow/.work/wheelhouse /tmp/wheelhouse
RUN python -m pip install --no-index --find-links=/tmp/wheelhouse \
      prefetchguard-core==1.0.1 \
      prefetchguard-policy==1.0.1 \
      prefetchguard-langchain==1.0.1 \
      prefetchguard-langflow==1.0.1 \
    && python -m pip check \
    && python -c 'import langchain_core; from prefetchguard_langflow.component import PrefetchGuardRetrieverComponent' \
    && rm -rf /tmp/wheelhouse

RUN mkdir -p /app/langflow /app/prefetchguard_components/prefetchguard \
    && chown -R 1000:0 /app/langflow /app/prefetchguard_components
COPY --chown=1000:0 packages/adapters/python/langflow/src/prefetchguard_langflow/langflow_component.py \
    /app/prefetchguard_components/prefetchguard/prefetchguard_retriever.py
COPY --chown=1000:0 tests/integration/langflow/synthetic_retriever.py \
    /app/prefetchguard_components/prefetchguard/synthetic_retriever.py
COPY --chown=1000:0 tests/integration/langflow/synthetic_bypass_probe.py \
    /app/prefetchguard_components/prefetchguard/synthetic_bypass_probe.py
RUN chmod -R a+rX /app/prefetchguard_components \
    && PYTHONPATH=/app/prefetchguard_components/prefetchguard python -c 'import prefetchguard_retriever, synthetic_retriever, synthetic_bypass_probe'

ENV LANGFLOW_COMPONENTS_PATH=/app/prefetchguard_components
ENV LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false
ENV LANGFLOW_CUSTOM_COMPONENT_ADMIN_ONLY=true
ENV LANGFLOW_ALLOW_PUBLIC_CUSTOM_COMPONENTS=false
ENV LANGFLOW_TWEAKS_POLICY=off
ENV LANGFLOW_ENABLE_SIGNUP=false
ENV LANGFLOW_NEW_USER_IS_ACTIVE=false
ENV LANGFLOW_ENABLE_SUPERUSER_CLI=false

USER user
