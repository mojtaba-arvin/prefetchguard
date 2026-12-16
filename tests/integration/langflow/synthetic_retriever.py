"""Server-installed synthetic retriever for the pinned Langflow API test only."""

# isort: off
from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from lfx.custom.custom_component.component import Component
from lfx.io import DropdownInput, Output

import prefetchguard_langflow.guard as guard_module
# isort: on


_COUNTER_PATH = Path("/tmp/prefetchguard-invocations.txt")
_CANCELLATION_PATH = Path("/tmp/prefetchguard-cancellations.txt")
_COUNTER_LOCK = threading.Lock()
_REAL_EVALUATE_POLICY = guard_module.evaluate_policy


class _MalformedEvaluation:
    def to_core_types(self):
        return ({"result": "allow"}, None)


def _evaluation_dispatcher(policy: Any, context: Any) -> Any:
    resource_category = str(getattr(context, "resource_category", ""))
    if resource_category.endswith("_slow"):
        time.sleep(0.05)
    elif resource_category.endswith("_malformed"):
        return _MalformedEvaluation()
    elif resource_category.endswith("_raise"):
        raise RuntimeError("synthetic evaluator failure")
    return _REAL_EVALUATE_POLICY(policy, context)


guard_module.evaluate_policy = _evaluation_dispatcher


def _reset_counter() -> None:
    with _COUNTER_LOCK:
        _COUNTER_PATH.write_text("0", encoding="utf-8")
        _CANCELLATION_PATH.write_text("0", encoding="utf-8")


def _increment_counter() -> None:
    with _COUNTER_LOCK:
        current = int(_COUNTER_PATH.read_text(encoding="utf-8"))
        _COUNTER_PATH.write_text(str(current + 1), encoding="utf-8")


def _increment_cancellation_counter() -> None:
    with _COUNTER_LOCK:
        current = int(_CANCELLATION_PATH.read_text(encoding="utf-8"))
        _CANCELLATION_PATH.write_text(str(current + 1), encoding="utf-8")


class _CountingRetriever(BaseRetriever):
    def _retrieve(self, query: str) -> list[Document]:
        _increment_counter()
        return [
            Document(
                page_content="synthetic-only document",
                metadata={"fixture": "prefetchguard-langflow"},
            )
        ]

    def _get_relevant_documents(self, query: str, *, run_manager: Any) -> list[Document]:
        return self._retrieve(query)

    async def _aget_relevant_documents(self, query: str, *, run_manager: Any) -> list[Document]:
        return self._retrieve(query)


class _CancellationAwareRetriever(_CountingRetriever):
    async def _aget_relevant_documents(self, query: str, *, run_manager: Any) -> list[Document]:
        _increment_counter()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            _increment_cancellation_counter()
            raise
        return [
            Document(
                page_content="synthetic-only document",
                metadata={"fixture": "prefetchguard-langflow"},
            )
        ]


class _FailingRetriever(_CountingRetriever):
    def _retrieve(self, query: str) -> list[Document]:
        _increment_counter()
        raise RuntimeError("synthetic retriever failure")


class SyntheticRetrieverComponent(Component):
    display_name = "Synthetic PrefetchGuard Retriever"
    description = "CI-only retriever with an independent invocation counter."
    icon = "test-tube"
    name = "SyntheticRetriever"

    inputs = [
        DropdownInput(
            name="test_mode",
            display_name="Synthetic retriever mode",
            options=["normal", "retriever-error", "slow"],
            value="normal",
            required=True,
        )
    ]

    outputs = [
        Output(
            name="retriever",
            display_name="Retriever",
            method="build_retriever",
            types=["Retriever"],
        )
    ]

    def build_retriever(self) -> BaseRetriever:
        _reset_counter()
        if self.test_mode == "retriever-error":
            return _FailingRetriever()
        if self.test_mode == "slow":
            return _CancellationAwareRetriever()
        return _CountingRetriever()
