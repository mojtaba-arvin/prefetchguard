// Site copy and illustrative data, kept in one module so it is easy to edit.
// Facts are taken from the PrefetchGuard README (v1.1.2).

export const LINKS = {
  github: 'https://github.com/mojtaba-arvin/prefetchguard',
  pypi: 'https://pypi.org/project/prefetchguard-policy/',
  release: 'https://github.com/mojtaba-arvin/prefetchguard/releases/tag/v1.1.2',
  dataset:
    'https://huggingface.co/datasets/mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload',
  gettingStarted:
    'https://github.com/mojtaba-arvin/prefetchguard/blob/main/docs/getting-started.md',
  endToEnd:
    'https://github.com/mojtaba-arvin/prefetchguard/blob/main/docs/integrations/candidate-producer-end-to-end.md',
  compatibility:
    'https://github.com/mojtaba-arvin/prefetchguard/blob/main/docs/compatibility.md',
  threatModel:
    'https://github.com/mojtaba-arvin/prefetchguard/blob/main/docs/security/threat-model.md',
  license: 'https://github.com/mojtaba-arvin/prefetchguard/blob/main/LICENSE',
}

export const VERSION = '1.1.2'
export const CONTRACT_VERSION = '1.0.0'
export const INSTALL_CMD = `python -m pip install "prefetchguard-policy[core]==${VERSION}"`

export type StreamDecision = 'allow' | 'deny' | 'defer'

export interface StreamRecord {
  decision: StreamDecision
  candidate: string
  reason: string
  latency: string
}

/** Illustrative records cycled through the hero's decision stream. */
export const STREAM: StreamRecord[] = [
  { decision: 'allow', candidate: 'doc:catalog-482', reason: 'policy_allow', latency: '0.41ms' },
  { decision: 'deny', candidate: 'tool:send_reminder', reason: 'side_effect_denied', latency: '0.37ms' },
  { decision: 'allow', candidate: 'retrieve:sku-7731', reason: 'policy_allow', latency: '0.52ms' },
  { decision: 'defer', candidate: 'query:q3-forecast', reason: 'data_saver_active', latency: '0.44ms' },
  { decision: 'deny', candidate: 'doc:hr-salary-204', reason: 'category_denied', latency: '0.29ms' },
  { decision: 'allow', candidate: 'doc:faq-returns', reason: 'policy_allow', latency: '0.38ms' },
  { decision: 'deny', candidate: 'retrieve:inv-9917', reason: 'missing_facts', latency: '0.21ms' },
  { decision: 'defer', candidate: 'tool:quote_preview', reason: 'budget_window', latency: '0.47ms' },
  { decision: 'deny', candidate: 'query:vendor-list', reason: 'low_confidence', latency: '0.33ms' },
  { decision: 'allow', candidate: 'doc:pricing-tiers', reason: 'policy_allow', latency: '0.36ms' },
]

export const PROBLEMS = [
  {
    n: '01',
    title: 'Wrong guesses still cost money',
    body: 'Every missed prediction burns compute, memory, network bandwidth, and token budget on work nobody asked for.',
    stat: 'compute · tokens · bandwidth',
  },
  {
    n: '02',
    title: 'Some guesses have side effects',
    body: 'A speculative tool call can touch real systems. Without a boundary that runs before execution, “just prefetching” can send, write, or read what it shouldn’t.',
    stat: 'tools · access · writes',
  },
  {
    n: '03',
    title: 'Nobody can explain what happened',
    body: 'Scattered if/else checks, custom wrappers, and ad-hoc logs differ in every app. They can’t prove a denied operation was actually prevented.',
    stat: 'audit · provenance · usefulness',
  },
]

export const STEPS = [
  {
    title: 'Propose',
    body: 'Your predictor or app logic proposes an explicitly marked optional candidate with a stable ID, type, bounded resource metadata, and provenance.',
  },
  {
    title: 'Evaluate',
    body: 'PrefetchGuard checks candidate metadata and runtime facts against a versioned, deterministic policy. Missing facts, timeouts, or errors fail closed.',
  },
  {
    title: 'Enforce',
    body: 'The integration enforces the decision before the speculative side effect: invoke once, don’t invoke, or not now.',
  },
  {
    title: 'Record',
    body: 'Decision, policy provenance, and observed outcome are stored as bounded, privacy-filtered metadata, including whether the prefetch was actually used.',
  },
]

export const DECISIONS = [
  {
    id: 'allow' as const,
    meaning: 'The speculative operation satisfies policy.',
    enforcement: 'Invoke the guarded operation once.',
  },
  {
    id: 'deny' as const,
    meaning: 'The operation violates policy or is not permitted.',
    enforcement: 'Do not invoke it.',
  },
  {
    id: 'defer' as const,
    meaning: 'Required conditions are not currently satisfied.',
    enforcement: 'Do not invoke it now.',
  },
]

export const IS = [
  'A pre-execution policy boundary for speculative work',
  'Deterministic, versioned, fail-closed policies',
  'Privacy-filtered decision, provenance, and outcome records',
  'Framework-neutral Python and TypeScript SDKs',
]

export const IS_NOT = [
  'A predictor. It never guesses what comes next',
  'A RAG library, retriever, or vector database',
  'A model you train or host',
  'A gate on mandatory work the current request needs',
]

export const INTEGRATIONS = [
  { name: 'LangChain', lang: 'Python', kind: 'Optional adapter', governs: 'Explicitly guarded retriever calls' },
  { name: 'LlamaIndex', lang: 'Python', kind: 'Optional adapter', governs: 'Speculative retriever wrapper' },
  { name: 'Haystack', lang: 'Python', kind: 'Optional component', governs: 'Explicitly wired speculative pipeline branch' },
  { name: 'Langflow', lang: 'Docker', kind: 'Server component + image', governs: 'Retrieval paths wired through PrefetchGuard Retriever' },
  { name: 'MCP', lang: 'TypeScript', kind: 'Optional middleware', governs: 'Tool calls explicitly marked speculative' },
  { name: 'Core SDKs', lang: 'Python · TS', kind: 'Framework-neutral', governs: 'Decision, policy, provenance, outcome contracts' },
]

export const AUDIENCE = [
  { role: 'Backend & platform engineers', need: 'Integrating predictive retrieval or tool prefetch into RAG and agent apps.' },
  { role: 'SRE & operations', need: 'Watching decision rates, outcomes, resource impact, and failure behavior.' },
  { role: 'Security & governance', need: 'Reviewing why speculative operations were allowed, denied, or deferred.' },
  { role: 'Framework developers', need: 'Adding one consistent pre-execution boundary to retrieval and tool pipelines.' },
]

export const POLICY_YAML = `schemaVersion: "1.0.0"
policyId: example
version: "1"
defaultAction: deny
rules:
  - id: allow-public-prefetch
    priority: 10
    enabled: true
    when:
      minConfidence: 0.8
      resourceCategories: [public_catalog]
    then:
      result: allow
      reasonCode: policy_allow`

export const EVALUATE_PY = `from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy

policy = parse_policy(open("policy.yaml").read())

result = evaluate_policy(
    policy,
    EvaluationContext(
        confidence=0.93,
        resource_category="public_catalog",
        data_saver_mode=False,
    ),
)

decision, policy_context = result.to_core_types()
print(decision.result, decision.reason_code)
# -> allow policy_allow`
