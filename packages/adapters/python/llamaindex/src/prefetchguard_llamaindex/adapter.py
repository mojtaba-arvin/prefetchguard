"""Optional LlamaIndex adapter; core import does not require LlamaIndex."""

from __future__ import annotations

import asyncio
import importlib.metadata
import inspect
import math
import queue
import re
import threading
import time
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from prefetchguard_core.decision import (
    AdapterAction,
    Candidate,
    Decision,
    DecisionRecord,
    DecisionResult,
    Outcome,
    OutcomeStatus,
    PolicyContext,
    create_decision_record,
    record_outcome,
)

_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_RESOURCE_KINDS = {"document", "chunk", "embedding"}


class AdapterError(RuntimeError):
    """Base error for the optional LlamaIndex integration."""


class AdapterDependencyError(AdapterError):
    """Raised when an optional LlamaIndex dependency is missing or unsupported."""


class UnsupportedLlamaIndexVersion(AdapterDependencyError):
    """Raised for LlamaIndex Core versions outside the tested compatibility range."""


class PolicyBlockedError(AdapterError):
    def __init__(self, record: DecisionRecord):
        super().__init__(f"prefetch candidate blocked by policy: {record.decision.reason_code}")
        self.decision_record = record


@dataclass(frozen=True)
class ResourceReference:
    """Opaque reference to a document/chunk/embedding; never holds its content."""

    reference_id: str
    kind: Literal["document", "chunk", "embedding"]
    redacted: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.reference_id, str) or not _IDENTIFIER.fullmatch(self.reference_id):
            raise ValueError("resource reference ID must be a bounded opaque identifier")
        if not isinstance(self.kind, str) or self.kind not in _RESOURCE_KINDS:
            raise ValueError("resource reference kind must be document, chunk or embedding")
        if self.redacted is not True:
            raise ValueError("resource references must be explicitly redacted")

    def to_provenance_entity(self, created_at: str) -> dict[str, Any]:
        return {
            "id": self.reference_id,
            "type": "resource_reference",
            "createdAt": created_at,
            "attributes": {"redacted": True, "referenceKind": self.kind},
        }


def supported_llamaindex_version(version: str) -> bool:
    """Support only the exact LlamaIndex Core version validated by CI."""
    return version == "0.14.26"


def _default_outcome(result: Any) -> OutcomeStatus:
    if result is None:
        return OutcomeStatus.UNKNOWN
    if isinstance(result, Sequence) and not isinstance(result, (str, bytes, bytearray)):
        return OutcomeStatus.HIT if len(result) else OutcomeStatus.MISS
    return OutcomeStatus.UNKNOWN


def _iso_timestamp(clock: Callable[[], datetime]) -> str:
    value = clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise AdapterError("clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class LlamaIndexPrefetchAdapter:
    """Gate retriever callbacks and emit metadata-only core decision records."""

    def __init__(
        self,
        retriever: Any,
        policy_evaluator: Callable[
            [Candidate, PolicyContext],
            Decision | Awaitable[Decision],
        ],
        *,
        timeout_seconds: float = 5.0,
        telemetry_timeout_seconds: float = 0.1,
        policy_timeout_seconds: float = 1.0,
        clock: Callable[[], datetime] | None = None,
        id_provider: Callable[[], str] | None = None,
        outcome_classifier: Callable[[Any], OutcomeStatus | str] | None = None,
        on_record: Callable[[DecisionRecord], Any] | None = None,
        on_resource_references: Callable[[str, list[dict[str, Any]]], Any] | None = None,
    ) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive")
        if (
            isinstance(telemetry_timeout_seconds, bool)
            or not isinstance(telemetry_timeout_seconds, (int, float))
            or not math.isfinite(telemetry_timeout_seconds)
            or telemetry_timeout_seconds <= 0
        ):
            raise ValueError("telemetry_timeout_seconds must be positive and finite")
        if (
            isinstance(policy_timeout_seconds, bool)
            or not isinstance(policy_timeout_seconds, (int, float))
            or not math.isfinite(policy_timeout_seconds)
            or policy_timeout_seconds <= 0
        ):
            raise ValueError("policy_timeout_seconds must be positive and finite")
        self.retriever = retriever
        self.policy_evaluator = policy_evaluator
        self.timeout_seconds = float(timeout_seconds)
        self.telemetry_timeout_seconds = float(telemetry_timeout_seconds)
        self.policy_timeout_seconds = float(policy_timeout_seconds)
        self._policy_lock = threading.Lock()
        self._sync_policy_busy = False
        self._async_policy_task: asyncio.Task[Decision] | None = None
        self._policy_timed_out = 0
        self._policy_failed = 0
        self._policy_saturated = 0
        self._telemetry_lock = threading.Lock()
        self._sync_telemetry_busy = False
        self._async_telemetry_task: asyncio.Task[None] | None = None
        self._telemetry_dropped = 0
        self._telemetry_failed = 0
        self._telemetry_timed_out = 0
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.id_provider = id_provider
        self.outcome_classifier = outcome_classifier or _default_outcome
        self.on_record = on_record
        self.on_resource_references = on_resource_references

    def _call_policy_evaluator(self, candidate: Candidate, policy_context: PolicyContext) -> Any:
        with self._policy_lock:
            if self._sync_policy_busy:
                self._policy_saturated += 1
                raise AdapterError("policy evaluator is still running after a previous timeout")
            self._sync_policy_busy = True

        result_queue: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)

        def evaluate() -> None:
            try:
                result_queue.put((True, self.policy_evaluator(candidate, policy_context)))
            except Exception as exc:
                result_queue.put((False, exc))
            finally:
                with self._policy_lock:
                    self._sync_policy_busy = False

        worker = threading.Thread(
            target=evaluate,
            name="prefetchguard-policy-evaluator",
            daemon=True,
        )
        try:
            worker.start()
        except Exception:
            with self._policy_lock:
                self._sync_policy_busy = False
            raise
        worker.join(timeout=self.policy_timeout_seconds)
        if worker.is_alive():
            with self._policy_lock:
                self._policy_timed_out += 1
            raise AdapterError("policy evaluator timed out; optional prefetch was denied")
        try:
            succeeded, value = result_queue.get_nowait()
        except queue.Empty as exc:
            with self._policy_lock:
                self._policy_failed += 1
            raise AdapterError("policy evaluator failed without a result") from exc
        if not succeeded:
            with self._policy_lock:
                self._policy_failed += 1
            raise value
        return value

    def _evaluate_sync(self, candidate: Candidate, policy_context: PolicyContext) -> Decision:
        result = self._call_policy_evaluator(candidate, policy_context)
        if inspect.isawaitable(result):
            if inspect.iscoroutine(result):
                result.close()
            with self._policy_lock:
                self._policy_failed += 1
            raise AdapterError("async policy evaluator requires ainvoke")
        if not isinstance(result, Decision):
            with self._policy_lock:
                self._policy_failed += 1
            raise AdapterError("policy_evaluator must return the shared core Decision type")
        return result

    async def _evaluate_async(
        self, candidate: Candidate, policy_context: PolicyContext
    ) -> Decision:
        current = self._async_policy_task
        if current is not None and not current.done():
            with self._policy_lock:
                self._policy_saturated += 1
            raise AdapterError("policy evaluator is still running after a previous timeout")

        result = self._call_policy_evaluator(candidate, policy_context)
        if not inspect.isawaitable(result):
            if not isinstance(result, Decision):
                with self._policy_lock:
                    self._policy_failed += 1
                raise AdapterError("policy_evaluator must return the shared core Decision type")
            return result

        async def evaluate() -> Decision:
            value = await result
            if not isinstance(value, Decision):
                raise AdapterError("policy_evaluator must return the shared core Decision type")
            return value

        task = asyncio.create_task(evaluate())
        self._async_policy_task = task

        def clear_task(completed: asyncio.Task[Decision]) -> None:
            if self._async_policy_task is completed:
                self._async_policy_task = None
            try:
                completed.exception()
            except asyncio.CancelledError:
                pass

        task.add_done_callback(clear_task)
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=self.policy_timeout_seconds)
        except asyncio.TimeoutError as exc:
            with self._policy_lock:
                self._policy_timed_out += 1
            raise AdapterError("policy evaluator timed out; optional prefetch was denied") from exc
        except Exception:
            with self._policy_lock:
                self._policy_failed += 1
            raise

    @property
    def policy_timed_out_count(self) -> int:
        with self._policy_lock:
            return self._policy_timed_out

    @property
    def policy_failed_count(self) -> int:
        with self._policy_lock:
            return self._policy_failed

    @property
    def policy_saturated_count(self) -> int:
        with self._policy_lock:
            return self._policy_saturated

    def _record(
        self,
        candidate: Candidate,
        policy_context: PolicyContext,
        decision: Decision,
        *,
        adapter: AdapterAction | None,
        outcome: Outcome | None = None,
        trace_id: str | None = None,
        parent_decision_id: str | None = None,
    ) -> DecisionRecord:
        options: dict[str, Any] = {
            "clock": self.clock,
        }
        if self.id_provider is not None:
            options["id_provider"] = self.id_provider
        if adapter is not None:
            options["adapter"] = adapter
        if outcome is not None:
            options["outcome"] = outcome
        if trace_id is not None:
            options["trace_id"] = trace_id
        if parent_decision_id is not None:
            options["parent_decision_id"] = parent_decision_id
        return create_decision_record(candidate, policy_context, decision, **options)

    def _adapter_action(self) -> AdapterAction:
        action_id = self.id_provider() if self.id_provider else str(uuid.uuid4())
        return AdapterAction(
            name="llamaindex_retriever",
            version=self._llamaindex_version_or_adapter(),
            action_id=action_id,
        )

    @staticmethod
    def _llamaindex_version_or_adapter() -> str:
        try:
            version = importlib.metadata.version("llama-index-core")
        except importlib.metadata.PackageNotFoundError:
            return "framework-neutral"
        if not supported_llamaindex_version(version):
            raise UnsupportedLlamaIndexVersion(
                f"unsupported llama-index-core version: {version}; supported version is ==0.14.26"
            )
        return version

    def _increment_telemetry(self, counter: str) -> None:
        with self._telemetry_lock:
            setattr(self, f"_telemetry_{counter}", getattr(self, f"_telemetry_{counter}") + 1)

    @property
    def telemetry_dropped_count(self) -> int:
        with self._telemetry_lock:
            return self._telemetry_dropped

    @property
    def telemetry_failed_count(self) -> int:
        with self._telemetry_lock:
            return self._telemetry_failed

    @property
    def telemetry_timed_out_count(self) -> int:
        with self._telemetry_lock:
            return self._telemetry_timed_out

    def _deliver_sync_telemetry(
        self,
        record: DecisionRecord,
        references: Sequence[ResourceReference],
    ) -> None:
        try:
            if self.on_record is not None:
                try:
                    result = self.on_record(record)
                    if inspect.isawaitable(result):
                        if inspect.iscoroutine(result):
                            result.close()
                        self._increment_telemetry("failed")
                except Exception:
                    self._increment_telemetry("failed")
            if self.on_resource_references is not None and references:
                try:
                    created_at = _iso_timestamp(self.clock)
                    entities = []
                    for reference in references:
                        entities.append(reference.to_provenance_entity(created_at))
                    result = self.on_resource_references(record.decision_id, entities)
                    if inspect.isawaitable(result):
                        if inspect.iscoroutine(result):
                            result.close()
                        self._increment_telemetry("failed")
                except Exception:
                    self._increment_telemetry("failed")
        finally:
            with self._telemetry_lock:
                self._sync_telemetry_busy = False

    def _emit(
        self,
        record: DecisionRecord,
        references: Sequence[ResourceReference],
    ) -> None:
        if self.on_record is None and (self.on_resource_references is None or not references):
            return
        with self._telemetry_lock:
            if self._sync_telemetry_busy:
                self._telemetry_dropped += 1
                return
            self._sync_telemetry_busy = True
        worker = threading.Thread(
            target=self._deliver_sync_telemetry,
            args=(record, tuple(references)),
            name="prefetchguard-telemetry",
            daemon=True,
        )
        worker.start()
        worker.join(timeout=self.telemetry_timeout_seconds)
        if worker.is_alive():
            self._increment_telemetry("timed_out")

    async def _deliver_async_telemetry(
        self,
        record: DecisionRecord,
        references: Sequence[ResourceReference],
    ) -> None:
        if self.on_record is not None:
            try:
                result = self.on_record(record)
                if inspect.isawaitable(result):
                    await result
            except Exception:
                self._increment_telemetry("failed")
        if self.on_resource_references is not None and references:
            try:
                created_at = _iso_timestamp(self.clock)
                entities = [reference.to_provenance_entity(created_at) for reference in references]
                result = self.on_resource_references(record.decision_id, entities)
                if inspect.isawaitable(result):
                    await result
            except Exception:
                self._increment_telemetry("failed")

    async def _aemit(
        self,
        record: DecisionRecord,
        references: Sequence[ResourceReference],
    ) -> None:
        if self.on_record is None and (self.on_resource_references is None or not references):
            return
        current = self._async_telemetry_task
        if current is not None and not current.done():
            self._increment_telemetry("dropped")
            return
        task = asyncio.create_task(self._deliver_async_telemetry(record, tuple(references)))
        self._async_telemetry_task = task
        try:
            await asyncio.wait_for(
                asyncio.shield(task),
                timeout=self.telemetry_timeout_seconds,
            )
        except asyncio.TimeoutError:
            self._increment_telemetry("timed_out")

    def invoke(
        self,
        candidate: Candidate,
        policy_context: PolicyContext,
        callback: Callable[[], Any],
        *,
        resource_references: Sequence[ResourceReference] = (),
        trace_id: str | None = None,
        parent_decision_id: str | None = None,
    ) -> Any:
        """Synchronously gate a callback; query/document content remains in its closure."""
        if len(resource_references) > 64 or not all(
            isinstance(item, ResourceReference) for item in resource_references
        ):
            raise AdapterError("resource_references must contain at most 64 safe references")
        decision = self._evaluate_sync(candidate, policy_context)
        if decision.result != DecisionResult.ALLOW:
            record = self._record(
                candidate,
                policy_context,
                decision,
                adapter=None,
                trace_id=trace_id,
                parent_decision_id=parent_decision_id,
            )
            self._emit(record, resource_references)
            raise PolicyBlockedError(record)

        adapter = self._adapter_action()
        base_record = self._record(
            candidate,
            policy_context,
            decision,
            adapter=adapter,
            trace_id=trace_id,
            parent_decision_id=parent_decision_id,
        )
        started = time.perf_counter()
        try:
            result = callback()
            if inspect.isawaitable(result):
                if inspect.iscoroutine(result):
                    result.close()
                raise AdapterError("async retriever callback requires ainvoke")
            classified = self.outcome_classifier(result)
            if inspect.isawaitable(classified):
                if inspect.iscoroutine(classified):
                    classified.close()
                raise AdapterError("async outcome classifier requires ainvoke")
            status = OutcomeStatus(classified)
            outcome = Outcome(
                status=status,
                observed_at=_iso_timestamp(self.clock),
                latency_ms=min(3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)),
            )
        except Exception:
            outcome = Outcome(
                status=OutcomeStatus.FAILED,
                observed_at=_iso_timestamp(self.clock),
                latency_ms=min(3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)),
                error_code="adapter_error",
            )
            self._emit(record_outcome(base_record, outcome), resource_references)
            raise
        completed = record_outcome(base_record, outcome)
        self._emit(completed, resource_references)
        return result

    async def ainvoke(
        self,
        candidate: Candidate,
        policy_context: PolicyContext,
        callback: Callable[[], Any],
        *,
        resource_references: Sequence[ResourceReference] = (),
        trace_id: str | None = None,
        parent_decision_id: str | None = None,
    ) -> Any:
        """Asynchronously gate a retriever callback with timeout/cancellation handling."""
        if len(resource_references) > 64 or not all(
            isinstance(item, ResourceReference) for item in resource_references
        ):
            raise AdapterError("resource_references must contain at most 64 safe references")
        decision = await self._evaluate_async(candidate, policy_context)
        if not isinstance(decision, Decision):
            decision = Decision(decision)
        if decision.result != DecisionResult.ALLOW:
            record = self._record(
                candidate,
                policy_context,
                decision,
                adapter=None,
                trace_id=trace_id,
                parent_decision_id=parent_decision_id,
            )
            await self._aemit(record, resource_references)
            raise PolicyBlockedError(record)

        adapter = self._adapter_action()
        base_record = self._record(
            candidate,
            policy_context,
            decision,
            adapter=adapter,
            trace_id=trace_id,
            parent_decision_id=parent_decision_id,
        )
        started = time.perf_counter()
        try:
            result = callback()
            if not inspect.isawaitable(result):
                raise AdapterError("ainvoke requires an awaitable retriever callback")
            result = await asyncio.wait_for(result, timeout=self.timeout_seconds)
            status = self.outcome_classifier(result)
            if inspect.isawaitable(status):
                status = await status
            outcome = Outcome(
                status=OutcomeStatus(status),
                observed_at=_iso_timestamp(self.clock),
                latency_ms=min(3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)),
            )
        except asyncio.CancelledError:
            outcome = Outcome(
                status=OutcomeStatus.CANCELLED,
                observed_at=_iso_timestamp(self.clock),
                latency_ms=min(3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)),
                error_code="request_cancelled",
            )
            await self._aemit(record_outcome(base_record, outcome), resource_references)
            raise
        except asyncio.TimeoutError:
            outcome = Outcome(
                status=OutcomeStatus.FAILED,
                observed_at=_iso_timestamp(self.clock),
                latency_ms=min(3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)),
                error_code="adapter_timeout",
            )
            await self._aemit(record_outcome(base_record, outcome), resource_references)
            raise
        except Exception:
            outcome = Outcome(
                status=OutcomeStatus.FAILED,
                observed_at=_iso_timestamp(self.clock),
                latency_ms=min(3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)),
                error_code="adapter_error",
            )
            await self._aemit(record_outcome(base_record, outcome), resource_references)
            raise
        completed = record_outcome(base_record, outcome)
        await self._aemit(completed, resource_references)
        return result

    def as_retriever(
        self,
        *,
        candidate_factory: Callable[[Any], Candidate],
        policy_context_factory: Callable[[Any], PolicyContext],
        resource_references_factory: Callable[[Any], Sequence[ResourceReference]] | None = None,
    ) -> Any:
        """Return a BaseRetriever wrapper that gates only explicit speculative calls."""
        self._llamaindex_version_or_adapter()
        try:
            from llama_index.core.base.base_retriever import BaseRetriever
        except ImportError as exc:
            raise AdapterDependencyError(
                'install "prefetchguard-llamaindex[llamaindex]" to use as_retriever'
            ) from exc

        if not isinstance(self.retriever, BaseRetriever):
            raise AdapterError("retriever must be a LlamaIndex BaseRetriever")

        owner = self
        underlying = self.retriever

        def references(query: Any) -> Sequence[ResourceReference]:
            if resource_references_factory is None:
                return ()
            return resource_references_factory(query)

        class GuardedRetriever(BaseRetriever):
            def __init__(self) -> None:
                super().__init__()

            def retrieve(self, str_or_query_bundle: Any) -> Any:
                return owner.invoke(
                    candidate_factory(str_or_query_bundle),
                    policy_context_factory(str_or_query_bundle),
                    lambda: underlying.retrieve(str_or_query_bundle),
                    resource_references=references(str_or_query_bundle),
                )

            async def aretrieve(self, str_or_query_bundle: Any) -> Any:
                return await owner.ainvoke(
                    candidate_factory(str_or_query_bundle),
                    policy_context_factory(str_or_query_bundle),
                    lambda: underlying.aretrieve(str_or_query_bundle),
                    resource_references=references(str_or_query_bundle),
                )

            def _retrieve(self, query_bundle: Any) -> Any:
                return self.retrieve(query_bundle)

            async def _aretrieve(self, query_bundle: Any) -> Any:
                return await self.aretrieve(query_bundle)

        return GuardedRetriever()
