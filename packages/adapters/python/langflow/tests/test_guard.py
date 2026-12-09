"""Synthetic tests for the optional Langflow guarded-retrieval boundary."""

import asyncio
import unittest

# isort: off
from prefetchguard_core.decision import Candidate, Decision, PolicyContext
from prefetchguard_langchain import AdapterError, PolicyBlockedError
from prefetchguard_langflow import guarded_aretrieve, guarded_invoke, guarded_retrieve
# isort: on


ALLOW_POLICY = """
schemaVersion: "1.0.0"
policyId: langflow-test-policy
version: "1"
defaultAction: deny
rules:
  - id: allow-safe-rag
    priority: 10
    enabled: true
    when:
      minConfidence: 0.8
      resourceCategories:
        - rag_document_reference
    then:
      result: allow
      reasonCode: safe_prefetch
"""

DENY_POLICY = """
schemaVersion: "1.0.0"
policyId: langflow-test-policy
version: "1"
defaultAction: deny
rules: []
"""


class CountingRetriever:
    def __init__(self, result=None):
        self.calls = 0
        self.result = result if result is not None else [{"page_content": "synthetic"}]

    def invoke(self, _query):
        self.calls += 1
        return self.result


def candidate():
    return Candidate(
        candidate_id="langflow-candidate",
        predictor_name="langflow",
        predictor_version="0.1.0",
        resource_category="rag_document_reference",
        confidence=0.95,
    )


def policy_context():
    return PolicyContext("langflow-test-policy", "1", "a" * 64)


class LangflowGuardTests(unittest.TestCase):
    def test_allow_invokes_real_retriever_exactly_once(self):
        retriever = CountingRetriever()
        result = guarded_retrieve(
            retriever,
            "synthetic query",
            ALLOW_POLICY,
            confidence=0.95,
            resource_category="rag_document_reference",
        )
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(result, retriever.result)

    def test_deny_and_defer_invoke_retriever_zero_times(self):
        for action in ("deny", "defer"):
            policy = DENY_POLICY.replace("defaultAction: deny", f"defaultAction: {action}")
            retriever = CountingRetriever()
            with self.assertRaises(PolicyBlockedError):
                guarded_retrieve(
                    retriever,
                    "synthetic query",
                    policy,
                    confidence=0.95,
                    resource_category="rag_document_reference",
                )
            self.assertEqual(retriever.calls, 0)

    def test_invalid_policy_fails_before_retriever(self):
        retriever = CountingRetriever()
        with self.assertRaises(ValueError):
            guarded_retrieve(
                retriever,
                "synthetic query",
                "not: [valid",
                confidence=0.95,
                resource_category="rag_document_reference",
            )
        self.assertEqual(retriever.calls, 0)

    def test_missing_retriever_fails_before_execution(self):
        with self.assertRaises(TypeError):
            guarded_invoke(
                object(),
                "synthetic query",
                candidate(),
                policy_context(),
                lambda _candidate, _policy: Decision("allow", "safe_prefetch"),
            )

    def test_unavailable_guard_fails_closed(self):
        retriever = CountingRetriever()
        with self.assertRaises(TypeError):
            guarded_invoke(
                retriever,
                "synthetic query",
                candidate(),
                policy_context(),
                None,
            )
        self.assertEqual(retriever.calls, 0)

    def test_malformed_decision_fails_closed(self):
        retriever = CountingRetriever()
        with self.assertRaises(AdapterError):
            guarded_invoke(
                retriever,
                "synthetic query",
                candidate(),
                policy_context(),
                lambda _candidate, _policy: {"result": "allow"},
            )
        self.assertEqual(retriever.calls, 0)

    def test_evaluator_exception_fails_closed(self):
        retriever = CountingRetriever()

        def fail(_candidate, _policy):
            raise RuntimeError("synthetic evaluator failure")

        with self.assertRaises(RuntimeError):
            guarded_invoke(
                retriever, "synthetic query", candidate(), policy_context(), fail
            )
        self.assertEqual(retriever.calls, 0)

    def test_policy_timeout_fails_closed(self):
        retriever = CountingRetriever()

        def slow(_candidate, _policy):
            import time

            time.sleep(0.05)
            return Decision("allow", "safe_prefetch")

        with self.assertRaisesRegex(AdapterError, "timed out"):
            guarded_invoke(
                retriever,
                "synthetic query",
                candidate(),
                policy_context(),
                slow,
                policy_timeout_seconds=0.001,
            )
        self.assertEqual(retriever.calls, 0)

    def test_async_allow_invokes_retriever_exactly_once(self):
        class AsyncRetriever(CountingRetriever):
            async def ainvoke(self, _query):
                self.calls += 1
                return self.result

        async def run():
            retriever = AsyncRetriever()
            result = await guarded_aretrieve(
                retriever,
                "synthetic query",
                ALLOW_POLICY,
                confidence=0.95,
                resource_category="rag_document_reference",
            )
            self.assertEqual(retriever.calls, 1)
            self.assertEqual(result, retriever.result)

        asyncio.run(run())

    def test_async_deny_invokes_retriever_zero_times(self):
        class AsyncRetriever(CountingRetriever):
            async def ainvoke(self, _query):
                self.calls += 1
                return self.result

        async def run():
            retriever = AsyncRetriever()
            with self.assertRaises(PolicyBlockedError):
                await guarded_aretrieve(
                    retriever,
                    "synthetic query",
                    DENY_POLICY,
                    confidence=0.95,
                    resource_category="rag_document_reference",
                )
            self.assertEqual(retriever.calls, 0)

        asyncio.run(run())

    def test_async_retriever_timeout_and_cancellation_propagate(self):
        class AsyncRetriever(CountingRetriever):
            def __init__(self):
                super().__init__()
                self.entered = asyncio.Event()
                self.release = asyncio.Event()

            async def ainvoke(self, _query):
                self.calls += 1
                self.entered.set()
                await self.release.wait()
                return self.result

        async def run():
            retriever = AsyncRetriever()
            with self.assertRaises(asyncio.TimeoutError):
                await guarded_aretrieve(
                    retriever,
                    "synthetic query",
                    ALLOW_POLICY,
                    confidence=0.95,
                    resource_category="rag_document_reference",
                    retriever_timeout_seconds=0.001,
                )
            self.assertEqual(retriever.calls, 1)

            retriever = AsyncRetriever()
            task = asyncio.create_task(
                guarded_aretrieve(
                    retriever,
                    "synthetic query",
                    ALLOW_POLICY,
                    confidence=0.95,
                    resource_category="rag_document_reference",
                    retriever_timeout_seconds=1.0,
                )
            )
            await retriever.entered.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(retriever.calls, 1)

        asyncio.run(run())

    def test_retriever_exception_is_propagated_after_one_allowed_call(self):
        class BrokenRetriever:
            calls = 0

            def invoke(self, _query):
                self.calls += 1
                raise RuntimeError("synthetic retriever failure")

        retriever = BrokenRetriever()
        with self.assertRaisesRegex(RuntimeError, "synthetic retriever failure"):
            guarded_retrieve(
                retriever,
                "synthetic query",
                ALLOW_POLICY,
                confidence=0.95,
                resource_category="rag_document_reference",
            )
        self.assertEqual(retriever.calls, 1)


if __name__ == "__main__":
    unittest.main()
