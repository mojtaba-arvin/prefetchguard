# Candidate producer to usefulness: end-to-end

This example demonstrates the complete lifecycle:

`Candidate Generation → PrefetchGuard → Retrieval → Outcome → Usefulness Measurement`

It is intentionally a small, runnable integration rather than a benchmark or a claim that PrefetchGuard ships a trained predictor.

## Run it

Install the framework-neutral evaluator and core record contract:

```bash
python -m pip install "prefetchguard-policy[core]==1.1.2"
python examples/candidate_pipeline.py
python -m unittest discover -s tests -p "test_candidate_pipeline.py" -v
```

Try an allowed but unused candidate:

```bash
python examples/candidate_pipeline.py --next-intent refund_help
```

Try a policy denial while preserving primary retrieval:

```bash
python examples/candidate_pipeline.py --minimum-confidence 0.95
```

## What is the Candidate Producer?

`TransitionTableProducer` is an application-owned, deterministic candidate producer. It derives the most likely next help resource from an application-maintained transition table and calculates confidence from observed transition frequencies. This makes the producer concrete and reproducible without pretending that the governance library itself predicts.

A production application can replace this producer with its existing ranking model, intent predictor, recommendation service, or workflow signal source while retaining the same candidate contract. No external predictor is required for this example.

## Execution and enforcement boundary

1. **Candidate Generation:** the producer emits an opaque candidate ID, producer name/version, resource category, and confidence. It does not send prompts, documents, embeddings, or user content.
2. **PrefetchGuard:** the policy evaluator evaluates the candidate and known runtime facts. The decision record captures candidate metadata and the exact policy provenance.
3. **Retrieval:** only an `allow` decision invokes the speculative retriever. `deny` and `defer` never invoke it.
4. **Primary retrieval:** the normal retrieval for the actual request always runs independently, including when speculative prefetch is denied.
5. **Outcome:** after actual demand is known, the example attaches `hit` if the prefetched resource was requested or `unused` if it was not. Denied work has no fabricated execution outcome.
6. **Usefulness Measurement:** the example reports useful prefetches divided by executed prefetches. An allow decision is not counted as useful by itself.

## Expected behavior

| Scenario | Speculative calls | Primary calls | Outcome | Usefulness |
|---|---:|---:|---|---:|
| Allowed candidate later requested | 1 | 1 | `hit` | 100% |
| Allowed candidate not requested | 1 | 1 | `unused` | 0% |
| Candidate denied by policy | 0 | 1 | Not executed | N/A |

The tests assert all three cases, including zero speculative calls on denial and continued primary retrieval.

## Replace the example components

- Replace `TransitionTableProducer` with the application's candidate producer.
- Replace `InMemoryRetriever.speculative_fetch` and `primary_retrieve` with the application's retrieval adapter.
- Keep the policy evaluation immediately before the speculative side effect.
- Attach outcomes only from observed execution results and later demand.
- Keep the producer's raw input and retrieved content outside PrefetchGuard metadata. Use opaque IDs and bounded categories.

This is a local synthetic integration test. It is not a deployed Vincio/AnythingLLM integration, a production pilot, or a measured performance result.
