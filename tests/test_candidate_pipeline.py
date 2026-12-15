import unittest

from examples.candidate_pipeline import run_scenario


class CandidatePipelineTests(unittest.TestCase):
    def test_allowed_prefetch_is_measured_as_a_hit(self) -> None:
        result = run_scenario(next_intent="invoice_help")
        self.assertEqual(result["decision"]["result"], "allow")
        self.assertEqual(result["speculative_fetches"], 1)
        self.assertEqual(result["primary_retrievals"], 1)
        self.assertEqual(result["outcome"]["status"], "hit")
        self.assertEqual(result["usefulness"]["usefulness_rate"], 1.0)

    def test_allowed_but_unused_prefetch_is_not_useful(self) -> None:
        result = run_scenario(next_intent="refund_help")
        self.assertEqual(result["decision"]["result"], "allow")
        self.assertEqual(result["speculative_fetches"], 1)
        self.assertEqual(result["primary_retrievals"], 1)
        self.assertEqual(result["outcome"]["status"], "unused")
        self.assertEqual(result["usefulness"]["useful_prefetches"], 0)
        self.assertEqual(result["usefulness"]["usefulness_rate"], 0.0)

    def test_denial_skips_prefetch_but_keeps_primary_retrieval(self) -> None:
        result = run_scenario(
            next_intent="invoice_help",
            minimum_confidence=0.95,
        )
        self.assertEqual(result["decision"]["result"], "deny")
        self.assertEqual(result["speculative_fetches"], 0)
        self.assertEqual(result["primary_retrievals"], 1)
        self.assertEqual(
            result["primary_result"],
            "How to find and download an invoice",
        )
        self.assertIsNone(result["outcome"])
        self.assertEqual(result["usefulness"]["status"], "not_executed")


if __name__ == "__main__":
    unittest.main()
