"""Langflow custom component; load only from a trusted server-side path."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

try:
    from lfx.custom.custom_component.component import Component
    from lfx.io import FloatInput, HandleInput, MultilineInput, Output, StrInput
    from lfx.schema import Data
except ImportError as exc:  # pragma: no cover - depends on the Langflow host image
    raise ImportError(
        'Install the optional "prefetchguard-langflow[langflow]" extra in the Langflow host.'
    ) from exc

from .guard import guarded_aretrieve


def _document_payload(value: Any) -> dict[str, Any]:
    """Convert one retrieved item to Langflow Data without emitting it to logs."""
    if isinstance(value, Mapping):
        return dict(value)
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        payload = model_dump()
        if isinstance(payload, Mapping):
            return dict(payload)
    legacy_dump = getattr(value, "dict", None)
    if callable(legacy_dump):
        payload = legacy_dump()
        if isinstance(payload, Mapping):
            return dict(payload)
    if hasattr(value, "page_content"):
        metadata = getattr(value, "metadata", {})
        return {
            "page_content": value.page_content,
            "metadata": dict(metadata) if isinstance(metadata, Mapping) else {},
        }
    return {"value": str(value)}


class PrefetchGuardRetrieverComponent(Component):
    """A trusted component that owns the policy check and retriever invocation."""

    display_name = "PrefetchGuard Retriever"
    description = (
        "Evaluate a local PrefetchGuard policy immediately before invoking the connected retriever."
    )
    documentation = "https://github.com/mojtaba-arvin/prefetchguard"
    icon = "shield-check"
    name = "PrefetchGuardRetriever"

    inputs = [
        HandleInput(
            name="retriever",
            display_name="Retriever",
            info="Connect the actual LangChain retriever. This component owns its invocation.",
            input_types=["Retriever"],
            required=True,
        ),
        StrInput(
            name="query",
            display_name="Query",
            info="Query passed to the retriever only after an Allow decision.",
            required=True,
        ),
        MultilineInput(
            name="policy_yaml",
            display_name="Policy YAML",
            info="Canonical PrefetchGuard policy document; invalid policies fail closed.",
            required=True,
        ),
        FloatInput(
            name="confidence",
            display_name="Candidate confidence",
            value=0.9,
            required=True,
        ),
        StrInput(
            name="resource_category",
            display_name="Resource category",
            value="rag_document_reference",
            required=True,
        ),
        FloatInput(
            name="retriever_timeout_seconds",
            display_name="Retriever timeout (seconds)",
            value=5.0,
            required=True,
        ),
        FloatInput(
            name="policy_timeout_seconds",
            display_name="Policy timeout (seconds)",
            value=1.0,
            required=True,
        ),
    ]

    outputs = [
        Output(
            name="documents",
            display_name="Documents",
            method="retrieve",
        )
    ]

    async def retrieve(self) -> Data:
        result = await guarded_aretrieve(
            self.retriever,
            self.query,
            self.policy_yaml,
            confidence=self.confidence,
            resource_category=self.resource_category,
            policy_timeout_seconds=self.policy_timeout_seconds,
            retriever_timeout_seconds=self.retriever_timeout_seconds,
        )
        documents = (
            result
            if isinstance(result, Sequence) and not isinstance(result, (str, bytes, bytearray))
            else [result]
        )
        return Data(data={"documents": [_document_payload(item) for item in documents]})
