# Inference-serving and KV-cache integration assessment

**Scope:** research-only assessment for issue [#417](https://github.com/mojtaba-arvin/prefetchguard/issues/417), under ecosystem roadmap [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414).  
**Evidence cut-off:** 2026-12-14.  
**Evidence class:** official documentation and upstream source inspection only. No serving engine was installed, no GPU workload was run, and no cache connector was exercised. This document does not establish compatibility, performance, or production readiness.

## Executive decision

The serving engines already perform substantial **request-driven** cache reuse, cache transfer, admission, batching, and offload. Those features are not equivalent to a PrefetchGuard candidate that is predicted before a request or resource load.

- **vLLM:** external KV transfer connectors are documented, but their purpose is transferring KV for real producer/consumer requests. Prefix-aware admission is built in; no stable external predictive-candidate admission hook was identified.
- **SGLang:** RadixCache and HiCache include internal storage prefetch for an already-known request and external-linker integration. The inspected scheduler/cache hooks are internal runtime implementation, not a stable external policy boundary.
- **Text Generation Inference (TGI):** the router owns request buffering, batching, queues, and dispatch to model servers. No documented public pre-execution cache-prefetch hook or external candidate API was identified.
- **TensorRT-LLM:** the KV Cache Connector is a data-plane extension for loading/saving/managing KV blocks; KV events can inform an external router, and disk prefetch can stage blocks for queued requests. These are not a general external candidate-decision API. KV cache manager V1 is deprecated as of 1.4 (2026-11); V2 is the forward path.
- **Model-weight loading and KV/prefix-cache warming are different resource classes.** Weight loading is generally an engine/process lifecycle or deployment-orchestrator concern; KV cache is request-, model-, token-, attention-layout-, and tenant-dependent runtime state.
- **No new serving-engine adapter is recommended.** Continue framework-neutral contracts and the existing PrefetchGuard adapters. Revisit only when a real external predictor, stable upstream extension point, resource budget, and product use case are demonstrated.

## Evidence and version discipline

| Engine | Source inspected | Version status | What this assessment proves |
|---|---|---|---|
| vLLM | Current official docs and upstream source | Current docs/source snapshot; no immutable release tag pinned or installed | Documented connector and scheduler concepts, not a stable PrefetchGuard hook |
| SGLang | Current upstream scheduler/cache source and 2026 Unified Radix Cache article | Current main snapshot; no release tag pinned or installed | Internal request-driven cache prefetch and component architecture |
| TGI | Official architecture docs and router source | Current docs/source snapshot; no image digest or package version pinned | Router/batcher call path; no public predictive-prefetch seam identified |
| TensorRT-LLM | Current KV-cache and connector docs/release notes | Docs identify 1.4 (2026-11) and V2 as the forward path; no runtime/image pinned or installed | KV data-plane connector, cache events, prefix-aware admission and memory controls |

The version references above are research anchors only. Any implementation must pin an exact container digest, engine release, model build, CUDA/runtime stack, GPU architecture, and connector version before claiming compatibility.

## Resource taxonomy

| Resource | Lifetime and identity | Appropriate owner | PrefetchGuard boundary |
|---|---|---|---|
| Model weights / engine plan | Process or deployment lifecycle; tied to model, quantization, engine build, hardware and sharding | Deployment/orchestration layer and serving engine startup | Not a request-level adapter. A separate orchestrator integration would need its own product decision and resource-budget contract. |
| KV / prefix cache | Runtime request state; keyed by token prefix plus model/attention layout and often tenant/security salt | Serving engine cache manager and optional cache connector | Candidate integration only if a trusted external predictor can name a future request/prefix before load and the engine exposes a supported pre-execution hook. |
| Host/NVMe cache tier | Evicted or staged KV blocks; capacity and I/O contention shared with live work | Engine cache manager and storage connector | Must not bypass engine eviction, leases, ownership, or memory accounting. |
| Request queue / admission | Live requests awaiting GPU budget and scheduler capacity | Serving router/scheduler | A gateway can gate requests, but ordinary request admission is not predictive prefetch and must not be marketed as such. |

## Engine evidence matrix

| Engine | Existing cache/scheduling capability | Extension boundary found | Predictive candidate boundary? | Disposition |
|---|---|---|---|---|
| **vLLM** | Automatic Prefix Caching reuses matching prompt prefixes. Prefix-aware admission can look ahead within a bounded waiting window. Disaggregated prefill moves KV between prefill and decode instances. | The documented disaggregated-prefill abstractions include Connector, LookupBuffer, and Pipe. Scheduler connectors schedule transfer operations; worker connectors execute them. Third-party connectors can be customized, with explicit future-version compatibility risk. | **Not demonstrated.** The connector contract transfers KV for a batch of producer/consumer requests; the docs do not establish an external pre-request predictor or a policy hook that can deny/defer a predicted cache load before resource allocation. | **No adapter now.** A connector may be a future data-plane integration only after an external predictor and stable admission hook are demonstrated. |
| **SGLang** | RadixCache shares matching prefixes. HiCache adds host/storage tiers and supports prefetch/load-back. Unified Radix Cache supports multiple state types and pluggable internal tree components. | The inspected scheduler has an internal prefetch path for an already-received request and can call an external cache linker. Unified cache components are runtime cache-type components. | **Not demonstrated as a public policy API.** The inspected scheduler method and cache/linker internals do not establish a supported external decision boundary for predicted future requests. | **No adapter now.** Do not couple PrefetchGuard to private scheduler/cache internals. |
| **TGI** | The router receives client requests, buffers them, batches them, queues/schedules work, and sends gRPC requests to model servers. The model server owns inference execution. | Router CLI/configuration and HTTP/gRPC call path are documented. A separate reverse proxy could gate a live request. | **No cache-prefetch hook identified.** A proxy sees a real request and can reject/admit it; this is not a future candidate or KV cache manager interface. | **No adapter now.** A generic HTTP proxy would duplicate request admission and would not control engine KV state. |
| **TensorRT-LLM** | KV cache reuses matching prefixes across requests; blocks have priorities and eviction. Prefix-aware scheduling uses reuse estimates. Host and disk offload are available; disk prefetch can stage blocks for queued context requests. | KV Cache Connector allows custom load/save/manage behavior for KV blocks. KV cache events expose block lifecycle to an external cache-aware router. | **Not demonstrated as a general policy gate.** Connector docs describe data-plane operations; events are observations; disk prefetch is tied to queued real requests. None establishes a trusted external predicted-candidate API that can deny/defer before allocation. | **No adapter now.** Keep connector work inside the serving engine or a dedicated infrastructure project; do not make a generic PrefetchGuard adapter over private manager APIs. |

## Engine-specific findings

### vLLM

The official disaggregated-prefill documentation describes a scheduler connector and worker connectors. The connector transfers KV cache between producer and consumer requests, and third-party implementations may be fully customized, database-like, or distributed P2P. The documentation explicitly warns that fully customized connectors risk incompatibility with future vLLM versions.

The engine-argument documentation also describes a bounded cache-aware admission window that can prioritize waiting requests expected to reuse cached prefixes. This is an engine-native scheduler optimization, not an external prediction API.

**Implication:** a PrefetchGuard wrapper around a connector would be too late or too low-level unless it can receive a trusted future candidate before the engine starts allocation/transfer. A connector that only stores or retrieves cache blocks is not the policy boundary.

### SGLang

The current scheduler source contains an internal request prefetch path that can call the configured external cache linker. The Unified Radix Cache is a component-based internal cache architecture, with resource isolation and eviction responsibilities inside the engine. The September 2026 SGLang engineering article describes unified prefix reuse across full attention, sliding-window attention, and Mamba/SSM state.

**Implication:** the presence of the word prefetch in the runtime is not evidence of predictive request generation. The inspected path is driven by an existing request and engine scheduler state. Reusing private scheduler/cache methods would couple PrefetchGuard to internal data structures, locks, memory pools, and release cadence.

### Text Generation Inference

The official architecture describes a router/webserver that accepts client requests, buffers them, creates batches, and sends gRPC calls to model servers. The router and model server may be deployed separately. The router controls queueing and batching, while model servers process inference.

**Implication:** an external gateway can gate a real incoming request, but this is request admission. The reviewed public architecture does not expose a predictive KV-cache warming interface or a stable external candidate hook. Do not build a TGI adapter that only wraps HTTP admission and labels it prefetch.

### TensorRT-LLM

The KV Cache Connector is explicitly designed for external access to KV cache, including offload and disaggregated serving. KV cache events can inform an external cache-aware router. The KV cache system supports prioritized eviction, host offload, cache salting, and prefix-aware scheduling. Current documentation says KV cache manager V1 is deprecated as of 1.4 (2026-11) and V2 is the forward path.

**Implication:** this is the strongest data-plane extension surface in the set, but it is not itself a predictive candidate decision API. An external router could observe cache events and steer real requests; disk prefetch can stage blocks for already queued context requests. PrefetchGuard would still need an upstream candidate, a safe admission hook, and a bounded reservation protocol before an adapter is justified.

## Safety and failure modes

| Risk | Why it matters for serving engines | Required evidence before any integration |
|---|---|---|
| GPU memory overcommit | KV blocks compete with active requests, model workspace, graph capture, and other engine allocations. | Reserve a strict byte/token budget; never allocate outside engine accounting; prove active-request headroom and graceful refusal. |
| Wrong cache identity | KV depends on tokenization, model revision, layer/head layout, attention windows, dtype, adapters, and sometimes recurrent state. | Bind cache identity to immutable model/engine metadata and exact prompt/token identity; reject mismatches. |
| Cross-tenant reuse | Prefix reuse can expose another tenant's state or timing information if cache keys are not isolated. | Use engine-supported salting/tenant isolation; test same-prefix cross-tenant non-reuse and event redaction. |
| Eviction and pinning | A prefetched block can evict useful live state or remain pinned past its budget. | Use engine-owned retention/priority/lease controls; bound TTL and bytes; verify eviction under pressure. |
| Duplicate transfer | Retries and concurrent requests can start the same transfer more than once. | Atomic candidate claim, idempotent transfer IDs, cancellation-safe completion, and retry/replay tests. |
| Partial or failed load | A partially restored prefix can be mistaken for a usable cache hit. | Keep cache state unknown until the engine confirms a complete, compatible restore; fail closed to normal computation. |
| Cancellation after transfer starts | GPU/CPU/NVMe/network operations may continue after the client disconnects. | Explicit transfer lifecycle and cleanup; do not assume cancellation reverses DMA or storage side effects. |
| Scheduler interference | Speculative work can consume token budget, queue slots, CPU, network, or GPU bandwidth needed by live requests. | Measure P50/P95/P99 TTFT and throughput under load; enforce separate speculative quotas and immediate backpressure. |
| Model-weight vs KV confusion | Loading a model is a deployment operation; KV warming is request state. | Keep separate resource types, budgets, policies, telemetry, and product claims. |

## Go / no-go and implementation gates

| Candidate | Decision | Narrowest safe next step |
|---|---|---|
| vLLM | **No adapter now** | Only reopen if an external predictor can submit a stable future-request candidate to a documented scheduler/connector boundary before allocation; pin exact vLLM and connector versions. |
| SGLang | **No adapter now** | Do not call private scheduler/cache methods. Reopen only if SGLang documents a stable external candidate admission contract with cache-budget ownership. |
| TGI | **No adapter now** | Do not wrap HTTP request admission and call it predictive prefetch. Reopen only if a public router/model-server extension exposes a future candidate and cache control. |
| TensorRT-LLM | **Research candidate, no adapter now** | If a real product use case appears, prototype an external router + KV Cache Connector with manager V2, strict tenant salting, resource reservations, and cache-event reconciliation. |
| Model-weight preloading | **Separate deployment/orchestration scope** | Requires a deployment-level issue, cold-start measurements, model artifact identity, disk/host/GPU capacity, and rollback policy. Not part of a serving-engine adapter. |

Before any implementation issue is opened, require all of the following:

1. A real external predictor that emits a future candidate before the engine allocates or loads the resource.
2. An upstream-supported, version-pinned hook; no private scheduler/cache methods.
3. An explicit resource reservation and backpressure contract owned by the serving engine.
4. Tenant isolation and immutable cache identity.
5. Tests for hit/miss, partial prefix, wrong model/dtype, eviction, capacity exhaustion, cancellation, retry, duplicate transfer, and concurrent requests.
6. Load tests proving speculative work does not regress live-request P95/P99 latency, throughput, or OOM rate.
7. Separate telemetry for predicted, admitted, loaded, reused, evicted, and actually useful resources.

## Sources

Primary upstream documentation/source inspected:

- [vLLM automatic prefix caching](https://docs.vllm.ai/en/latest/features/automatic_prefix_caching/) and [engine arguments / cache-aware admission](https://docs.vllm.ai/en/latest/configuration/engine_args/).
- [vLLM disaggregated prefilling and connector abstractions](https://docs.vllm.ai/en/latest/features/disagg_prefill/) — documents scheduler/worker connectors and warns that fully custom connectors may be incompatible with future releases.
- [SGLang scheduler source](https://github.com/sgl-project/sglang/blob/main/python/sglang/srt/managers/scheduler.py) and [Unified Radix Cache components](https://github.com/sgl-project/sglang/blob/main/python/sglang/srt/mem_cache/unified_cache/components/README.md) — current main snapshots; internal implementation, not stable public extension guarantees.
- [SGLang Unified Radix Cache engineering article](https://www.sglang.io/blog/unified-radix-cache) — 2026-09-23; describes hybrid prefix-cache design.
- [TGI architecture](https://huggingface.co/docs/text-generation-inference/architecture) and [router source](https://github.com/huggingface/text-generation-inference/blob/main/router/README.md) — documents router queueing/batching and model-server separation.
- [TensorRT-LLM KV Cache Connector](https://nvidia.github.io/TensorRT-LLM/features/kv-cache-connector.html) — external cache data-plane interface.
- [TensorRT-LLM KV Cache System](https://nvidia.github.io/TensorRT-LLM/latest/features/kvcache.html) and [release notes](https://nvidia.github.io/TensorRT-LLM/latest/release-notes.html) — cache reuse, prefix-aware scheduling, offload, cache manager V2, and V1 deprecation.

## Limitations

This is a documentation/source assessment, not an installation, integration, benchmark, GPU test, performance claim, or security audit. No engine package, model, CUDA stack, connector, or GPU was installed or exercised. Reassess the exact engine release, image digest, model architecture, and extension API before implementation.
