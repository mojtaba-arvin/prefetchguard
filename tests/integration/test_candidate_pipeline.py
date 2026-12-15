from examples.candidate_pipeline import run_scenario


def test_allowed_prefetch_is_measured_as_a_hit() -> None:
    result = run_scenario(next_intent="invoice_help")
    assert result["decision"]["result"] == "allow"
    assert result["speculative_fetches"] == 1
    assert result["primary_retrievals"] == 1
    assert result["outcome"]["status"] == "hit"
    assert result["usefulness"]["usefulness_rate"] == 1.0


def test_allowed_but_unused_prefetch_is_not_counted_as_useful() -> None:
    result = run_scenario(next_intent="refund_help")
    assert result["decision"]["result"] == "allow"
    assert result["speculative_fetches"] == 1
    assert result["primary_retrievals"] == 1
    assert result["outcome"]["status"] == "unused"
    assert result["usefulness"]["useful_prefetches"] == 0
    assert result["usefulness"]["usefulness_rate"] == 0.0


def test_denied_prefetch_never_runs_and_primary_retrieval_continues() -> None:
    result = run_scenario(
        next_intent="invoice_help",
        minimum_confidence=0.95,
    )
    assert result["decision"]["result"] == "deny"
    assert result["speculative_fetches"] == 0
    assert result["primary_retrievals"] == 1
    assert result["primary_result"] == "How to find and download an invoice"
    assert result["outcome"] is None
    assert result["usefulness"]["status"] == "not_executed"
