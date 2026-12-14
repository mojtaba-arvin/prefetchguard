"""Optional Haystack adapter for explicitly marked speculative retrieval branches."""

from __future__ import annotations

import asyncio
import importlib.metadata
import inspect
import math
import queue
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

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

HAYSTACK_VERSION = "3.6.0"


class HaystackAdapterError(RuntimeError):
    """Base error for the optional Haystack integration."""


class HaystackDependencyError(HaystackAdapterError):
    """Raised when the optional Haystack dependency is missing."""


class UnsupportedHaystackVersion(HaystackDependencyError):
    """Raised when the installed Haystack version is outside the tested pin."""


class PolicyEvaluationError(HaystackAdapterError):
    """Raised internally when policy evaluation cannot produce a valid decision."""


class PolicyEvaluationTimeout(PolicyEvaluationError):
    """Raised when the policy evaluator exceeds its configured time budget."""


class PolicyEvaluationBusy(PolicyEvaluationError):
    """Raised when a previous timed-out evaluator is still running."""


def supported_haystack_version(version: str) -> bool:
    """Return whether the exact Haystack release has been validated."""
    return version == HAYSTACK_VERSION


def _is_async_callable(value: Any) -> bool:
    return inspect.iscoroutinefunction(value) or inspect.iscoroutinefunction(
        getattr(value, "__call__", None)
    )


def _timestamp(clock: Callable[[], datetime]) -> str:
    value = clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise HaystackAdapterError("clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _default_outcome(output: Mapping[str, Any]) -> OutcomeStatus:
    documents = output.get("documents")
    if documents is None:
        return OutcomeStatus.UNKNOWN
    if isinstance(documents, Sequence) and not isinstance(
        documents, (str, bytes, bytearray)
    ):
        return OutcomeStatus.HIT if len(documents) else OutcomeStatus.MISS
    return OutcomeStatus.UNKNOWN


class HaystackPrefetchAdapter:
    """Gate one explicitly wired speculative retriever component.

    The wrapped retriever and its input mapping are never copied into decision
    records. The adapter records only caller-supplied candidate/policy metadata,
    the decision, an adapter action identifier, and a coarse outcome.
    """

    def __init__(
        self,
        retriever: Any,
        policy_evaluator: Callable[[Candidate, PolicyContext], Any],
        *,
        policy_timeout_seconds: float = 1.0,
        telemetry_timeout_seconds: float = 0.1,
        clock: Callable[[], datetime] | None = None,
        id_provider: Callable[[], str | UUID] | None = None,
        outcome_classifier: Callable[[Mapping[str, Any]], OutcomeStatus | str] | None = None,
        on_record: Callable[[DecisionRecord], Any] | None = None,
    ) -> None:
        if not callable(getattr(retriever, "run", None)):
            raise ValueError("retriever must expose a callable run() method")
        for name, value in (
            ("policy_timeout_seconds", policy_timeout_seconds),
            ("telemetry_timeout_seconds", telemetry_timeout_seconds),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(f"{name} must be positive and finite")
        if not callable(policy_evaluator):
            raise ValueError("policy_evaluator must be callable")
        if on_record is not None and not callable(on_record):
            raise ValueError("on_record must be callable when provided")

        self.retriever = retriever
        self.policy_evaluator = policy_evaluator
        self.policy_timeout_seconds = float(policy_timeout_seconds)
        self.telemetry_timeout_seconds = float(telemetry_timeout_seconds)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.id_provider = id_provider or (lambda: str(uuid.uuid4()))
        self.outcome_classifier = outcome_classifier or _default_outcome
        self.on_record = on_record
        self._policy_lock = threading.Lock()
        self._telemetry_failed = 0
        self._telemetry_timed_out = 0

    @property
    def telemetry_failed_count(self) -> int:
        return self._telemetry_failed

    @property
    def telemetry_timed_out_count(self) -> int:
        return self._telemetry_timed_out

    def _require_haystack_version(self) -> str:
        try:
            version = importlib.metadata.version("haystack-ai")
        except importlib.metadata.PackageNotFoundError as exc:
            raise HaystackDependencyError(
                'install "prefetchguard-haystack[haystack]" to create a Haystack component'
            ) from exc
        if not supported_haystack_version(version):
            raise UnsupportedHaystackVersion(
                f"unsupported haystack-ai version: {version}; "
                f"supported version is =={HAYSTACK_VERSION}"
            )
        return version

    def _validate_decision(self, value: Any) -> Decision:
        if not isinstance(value, Decision):
            raise PolicyEvaluationError(
                "policy_evaluator must return the shared core Decision type"
            )
        return value

    def _evaluate_sync(self, candidate: Candidate, policy_context: PolicyContext) -> Decision:
        if not self._policy_lock.acquire(blocking=False):
            raise PolicyEvaluationBusy(
                "policy evaluator is still running after a previous timeout"
            )

        result_queue: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)

        def evaluate() -> None:
            try:
                result_queue.put((True, self.policy_evaluator(candidate, policy_context)))
            except BaseException as exc:
                result_queue.put((False, exc))
            finally:
                self._policy_lock.release()

        worker = threading.Thread(
            target=evaluate,
            name="prefetchguard-haystack-policy",
            daemon=True,
        )
        try:
            worker.start()
        except Exception:
            self._policy_lock.release()
            raise
        worker.join(timeout=self.policy_timeout_seconds)
        if worker.is_alive():
            raise PolicyEvaluationTimeout(
                "policy evaluator timed out; speculative retrieval was denied"
            )

        try:
            succeeded, value = result_queue.get_nowait()
        except queue.Empty as exc:
            raise PolicyEvaluationError(
                "policy evaluator completed without returning a result"
            ) from exc
        if not succeeded:
            raise PolicyEvaluationError("policy evaluator raised an exception") from value
        if inspect.isawaitable(value):
            if inspect.iscoroutine(value):
                value.close()
            raise PolicyEvaluationError(
                "async policy evaluators require Haystack Pipeline.run_async()"
            )
        return self._validate_decision(value)

    async def _evaluate_async(
        self, candidate: Candidate, policy_context: PolicyContext
    ) -> Decision:
        if not _is_async_callable(self.policy_evaluator):
            return await asyncio.to_thread(
                self._evaluate_sync, candidate, policy_context
            )

        if not self._policy_lock.acquire(blocking=False):
            raise PolicyEvaluationBusy(
                "policy evaluator is still running after a previous timeout"
            )
        try:
            task = asyncio.create_task(self.policy_evaluator(candidate, policy_context))
        except Exception:
            self._policy_lock.release()
            raise

        task.add_done_callback(lambda _completed: self._policy_lock.release())
        done, _pending = await asyncio.wait(
            {task}, timeout=self.policy_timeout_seconds
        )
        if not done:
            raise PolicyEvaluationTimeout(
                "policy evaluator timed out; speculative retrieval was denied"
            )
        try:
            return self._validate_decision(task.result())
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if isinstance(exc, PolicyEvaluationError):
                raise
            raise PolicyEvaluationError("policy evaluator raised an exception") from exc

    def _adapter_action(self) -> AdapterAction:
        return AdapterAction(
            name="haystack_retriever",
            version=self._require_haystack_version(),
            action_id=str(self.id_provider()),
        )

    def _record(
        self,
        candidate: Candidate,
        policy_context: PolicyContext,
        decision: Decision,
        *,
        adapter: AdapterAction | None = None,
        outcome: Outcome | None = None,
    ) -> DecisionRecord:
        return create_decision_record(
            candidate,
            policy_context,
            decision,
            adapter=adapter,
            outcome=outcome,
            clock=self.clock,
            id_provider=self.id_provider,
        )

    def _emit_sync(self, record: DecisionRecord) -> None:
        if self.on_record is None:
            return
        try:
            result = self.on_record(record)
            if inspect.isawaitable(result):
                if inspect.iscoroutine(result):
                    result.close()
                self._telemetry_failed += 1
        except Exception:
            self._telemetry_failed += 1

    async def _emit_async(self, record: DecisionRecord) -> None:
        if self.on_record is None:
            return
        try:
            if _is_async_callable(self.on_record):
                result = await asyncio.wait_for(
                    self.on_record(record), timeout=self.telemetry_timeout_seconds
                )
            else:
                result = await asyncio.wait_for(
                    asyncio.to_thread(self.on_record, record),
                    timeout=self.telemetry_timeout_seconds,
                )
                if inspect.isawaitable(result):
                    result = await asyncio.wait_for(
                        result, timeout=self.telemetry_timeout_seconds
                    )
            _ = result
        except asyncio.TimeoutError:
            self._telemetry_timed_out += 1
        except Exception:
            self._telemetry_failed += 1

    def _blocked_output(
        self,
        candidate: Any,
        policy_context: Any,
        decision: Decision | None,
    ) -> dict[str, Any]:
        record: DecisionRecord | None = None
        if isinstance(candidate, Candidate) and isinstance(policy_context, PolicyContext):
            selected = decision or Decision(
                DecisionResult.DEFER, "policy_evaluation_failed"
            )
            record = self._record(candidate, policy_context, selected)
            self._emit_sync(record)
        return {
            "documents": [],
            "allowed": False,
            "decision_record": record.to_dict() if record is not None else {},
            "retriever_output": {},
            "outcome_status": "not_executed",
        }

    async def _blocked_output_async(
        self,
        candidate: Any,
        policy_context: Any,
        decision: Decision | None,
    ) -> dict[str, Any]:
        record: DecisionRecord | None = None
        if isinstance(candidate, Candidate) and isinstance(policy_context, PolicyContext):
            selected = decision or Decision(
                DecisionResult.DEFER, "policy_evaluation_failed"
            )
            record = self._record(candidate, policy_context, selected)
            await self._emit_async(record)
        return {
            "documents": [],
            "allowed": False,
            "decision_record": record.to_dict() if record is not None else {},
            "retriever_output": {},
            "outcome_status": "not_executed",
        }

    def _classify_sync(self, output: Mapping[str, Any]) -> OutcomeStatus:
        value = self.outcome_classifier(output)
        if inspect.isawaitable(value):
            if inspect.iscoroutine(value):
                value.close()
            raise HaystackAdapterError(
                "async outcome classifiers are not supported by Pipeline.run()"
            )
        return OutcomeStatus(value)

    async def _classify_async(self, output: Mapping[str, Any]) -> OutcomeStatus:
        value = self.outcome_classifier(output)
        if inspect.isawaitable(value):
            value = await asyncio.wait_for(
                value, timeout=self.telemetry_timeout_seconds
            )
        return OutcomeStatus(value)

    @staticmethod
    def _documents(output: Mapping[str, Any]) -> list[Any]:
        documents = output.get("documents")
        if documents is None:
            return []
        if not isinstance(documents, Sequence) or isinstance(
            documents, (str, bytes, bytearray)
        ):
            raise HaystackAdapterError(
                "delegated retriever output 'documents' must be a sequence or None"
            )
        return list(documents)

    def _run_sync(
        self,
        candidate: Any,
        policy_context: Any,
        retriever_inputs: Any,
    ) -> dict[str, Any]:
        if not isinstance(candidate, Candidate) or not isinstance(
            policy_context, PolicyContext
        ):
            return self._blocked_output(candidate, policy_context, None)
        if not isinstance(retriever_inputs, Mapping):
            return self._blocked_output(
                candidate,
                policy_context,
                Decision(DecisionResult.DEFER, "missing_candidate_facts"),
            )
        try:
            decision = self._evaluate_sync(candidate, policy_context)
        except Exception:
            return self._blocked_output(
                candidate,
                policy_context,
                Decision(DecisionResult.DEFER, "policy_evaluation_failed"),
            )
        if decision.result != DecisionResult.ALLOW:
            return self._blocked_output(candidate, policy_context, decision)

        base_record = self._record(
            candidate,
            policy_context,
            decision,
            adapter=self._adapter_action(),
        )
        started = time.perf_counter()
        try:
            output = self.retriever.run(**dict(retriever_inputs))
            if inspect.isawaitable(output):
                if inspect.iscoroutine(output):
                    output.close()
                raise HaystackAdapterError(
                    "async retriever delegates require Pipeline.run_async()"
                )
            if not isinstance(output, Mapping):
                raise HaystackAdapterError(
                    "delegated retriever must return a mapping"
                )
            documents = self._documents(output)
            status = self._classify_sync(output)
            outcome = Outcome(
                status=status,
                observed_at=_timestamp(self.clock),
                latency_ms=min(
                    3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)
                ),
            )
        except Exception:
            outcome = Outcome(
                status=OutcomeStatus.FAILED,
                observed_at=_timestamp(self.clock),
                latency_ms=min(
                    3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)
                ),
                error_code="adapter_error",
            )
            self._emit_sync(record_outcome(base_record, outcome))
            raise

        completed = record_outcome(base_record, outcome)
        self._emit_sync(completed)
        return {
            "documents": documents,
            "allowed": True,
            "decision_record": completed.to_dict(),
            "retriever_output": dict(output),
            "outcome_status": status.value,
        }

    async def _call_retriever_async(
        self, retriever_inputs: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        async_method = getattr(self.retriever, "run_async", None)
        if callable(async_method):
            if _is_async_callable(async_method):
                output = await async_method(**dict(retriever_inputs))
            else:
                output = await asyncio.to_thread(
                    async_method, **dict(retriever_inputs)
                )
                if inspect.isawaitable(output):
                    output = await output
        else:
            output = await asyncio.to_thread(
                self.retriever.run, **dict(retriever_inputs)
            )
        if not isinstance(output, Mapping):
            raise HaystackAdapterError("delegated retriever must return a mapping")
        return output

    async def _run_async(
        self,
        candidate: Any,
        policy_context: Any,
        retriever_inputs: Any,
    ) -> dict[str, Any]:
        if not isinstance(candidate, Candidate) or not isinstance(
            policy_context, PolicyContext
        ):
            return await self._blocked_output_async(candidate, policy_context, None)
        if not isinstance(retriever_inputs, Mapping):
            return await self._blocked_output_async(
                candidate,
                policy_context,
                Decision(DecisionResult.DEFER, "missing_candidate_facts"),
            )
        try:
            decision = await self._evaluate_async(candidate, policy_context)
        except asyncio.CancelledError:
            record = self._record(
                candidate,
                policy_context,
                Decision(DecisionResult.DEFER, "request_cancelled"),
                outcome=Outcome(
                    status=OutcomeStatus.CANCELLED,
                    observed_at=_timestamp(self.clock),
                    error_code="request_cancelled",
                ),
            )
            await self._emit_async(record)
            raise
        except Exception:
            return await self._blocked_output_async(
                candidate,
                policy_context,
                Decision(DecisionResult.DEFER, "policy_evaluation_failed"),
            )
        if decision.result != DecisionResult.ALLOW:
            return await self._blocked_output_async(
                candidate, policy_context, decision
            )

        base_record = self._record(
            candidate,
            policy_context,
            decision,
            adapter=self._adapter_action(),
        )
        started = time.perf_counter()
        try:
            output = await self._call_retriever_async(retriever_inputs)
            documents = self._documents(output)
            status = await self._classify_async(output)
            outcome = Outcome(
                status=status,
                observed_at=_timestamp(self.clock),
                latency_ms=min(
                    3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)
                ),
            )
        except asyncio.CancelledError:
            outcome = Outcome(
                status=OutcomeStatus.CANCELLED,
                observed_at=_timestamp(self.clock),
                latency_ms=min(
                    3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)
                ),
                error_code="request_cancelled",
            )
            await self._emit_async(record_outcome(base_record, outcome))
            raise
        except Exception:
            outcome = Outcome(
                status=OutcomeStatus.FAILED,
                observed_at=_timestamp(self.clock),
                latency_ms=min(
                    3_600_000.0, max(0.0, (time.perf_counter() - started) * 1000)
                ),
                error_code="adapter_error",
            )
            await self._emit_async(record_outcome(base_record, outcome))
            raise

        completed = record_outcome(base_record, outcome)
        await self._emit_async(completed)
        return {
            "documents": documents,
            "allowed": True,
            "decision_record": completed.to_dict(),
            "retriever_output": dict(output),
            "outcome_status": status.value,
        }

    def as_component(self) -> Any:
        """Return a runtime-only Haystack Component wrapping the delegated retriever.

        The returned component closes over this adapter and its live retriever and
        evaluator. It is intentionally not serializable as a standalone pipeline
        definition; construct it in application code at pipeline startup.
        """
        self._require_haystack_version()
        try:
            from haystack import Document, component
        except ImportError as exc:
            raise HaystackDependencyError(
                'install "prefetchguard-haystack[haystack]" to create a Haystack component'
            ) from exc

        adapter = self

        @component
        class GuardedSpeculativeRetriever:
            @component.output_types(
                documents=list[Document],
                allowed=bool,
                decision_record=dict,
                retriever_output=dict,
                outcome_status=str,
            )
            def run(
                self,
                candidate: Candidate,
                policy_context: PolicyContext,
                retriever_inputs: dict[str, Any],
            ) -> dict[str, Any]:
                return adapter._run_sync(candidate, policy_context, retriever_inputs)

            @component.output_types(
                documents=list[Document],
                allowed=bool,
                decision_record=dict,
                retriever_output=dict,
                outcome_status=str,
            )
            async def run_async(
                self,
                candidate: Candidate,
                policy_context: PolicyContext,
                retriever_inputs: dict[str, Any],
            ) -> dict[str, Any]:
                return await adapter._run_async(
                    candidate, policy_context, retriever_inputs
                )

        return GuardedSpeculativeRetriever()
