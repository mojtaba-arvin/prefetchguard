"""Server-installed synthetic components for the pinned Langflow API test only."""

# isort: off
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from lfx.custom.custom_component.component import Component
from lfx.io import DropdownInput, HandleInput, Output
from lfx.schema import Data

import prefetchguard_langflow.guard as guard_module
# isort: on


_COUNTER_PATH = Path("/tmp/prefetchguard-invocations.txt")
_COUNTER_LOCK = threading.Lock()
_EVALUATOR_MODE = "normal"
_REAL_EVALUATE_POLICY = guard_module.evaluate_policy


class _MalformedEvaluation:
    def to_core_types(self):
        return ({"result": "allow"}, None)


def _evaluation_dispatcher(policy: dict[str, Any], context: Any) -> Any:
    if _EVALUATOR_MODE == "slow":
        time.sleep(0.05)
    elif _EVALUATOR_MODE == "malformed":
        return _MalformedEvaluation()
    elif _EVALUATOR_MODE == "raise":
        raise RuntimeError("synthetic evaluator failure")
    return _REAL_EVALUATE_POLICY(policy, context)


def _reset_counter() -> None:
    with _COUNTER_LOCK:
        _COUNTER_PATH.write_text("0", encoding="utf-8")


def _increment_counter() -> None:
    with _COUNTER_LOCK:
        current = int(_COUNTER_PATH.read_text(encoding="utf-8"))
        _COUNTER_PATH.write_text(str(current + 1), encoding="utf-8")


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
            display_name="Synthetic evaluator mode",
            options=["normal", "slow", "malformed", "raise", "retriever-error"],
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
        global _EVALUATOR_MODE
        _EVALUATOR_MODE = self.test_mode
        guard_module.evaluate_policy = _evaluation_dispatcher
        _reset_counter()
        if self.test_mode == "retriever-error":
            return _FailingRetriever()
        return _CountingRetriever()


class BypassProbeComponent(Component):
    """Deliberately unguarded control proving the counter detects a bypass."""

    display_name = "Synthetic Unguarded Bypass Probe"
    description = "CI-only negative control; never used by product flows."
    icon = "flask-conical"
    name = "SyntheticBypassProbe"

    inputs = [
        HandleInput(
            name="retriever",
            display_name="Retriever",
            input_types=["Retriever"],
            required=True,
        )
    ]

    outputs = [
        Output(
            name="result",
            display_name="Bypass Control",
            method="invoke_without_guard",
            types=["Data"],
        )
    ]

    async def invoke_without_guard(self) -> Data:
        await self.retriever.ainvoke("synthetic bypass control")
        return Data(data={"bypass_control": "executed"})
