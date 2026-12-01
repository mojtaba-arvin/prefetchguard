import {
  AdapterAction,
  Candidate,
  CostEstimate,
  Decision,
  DecisionInput,
  DecisionRecord,
  DecisionResult,
  Outcome,
  OutcomeStatus,
  PolicyContext,
  PolicyContextInput,
  createDecisionRecord,
  recordOutcome,
} from "../../../../typescript/prefetchguard-core/dist/index.js";

type CandidateMetadata = Candidate | {
  candidateId: string;
  predictorName?: string;
  predictorVersion?: string;
  predictor?: { name: string; version: string };
  resourceCategory: string;
  confidence?: number;
  estimatedCosts?: Array<{ resource: string; amount: number; unit: string }>;
};

export interface PrefetchMetadata {
  readonly speculative: boolean;
  readonly candidate: CandidateMetadata;
  readonly policyContext: PolicyContext | PolicyContextInput;
  readonly traceId?: string;
  readonly parentDecisionId?: string;
}

export interface McpRequestLike {
  readonly id: string | number;
  readonly method?: string;
  readonly params?: Record<string, unknown>;
  readonly _meta?: Record<string, unknown>;
  readonly [key: string]: unknown;
}

export interface HandlerContext {
  readonly signal: AbortSignal;
}

export type ToolHandler<TRequest extends McpRequestLike = McpRequestLike, TResult = unknown> =
  (request: TRequest, context: HandlerContext) => Promise<TResult> | TResult;

export interface MiddlewareOptions<TRequest extends McpRequestLike = McpRequestLike> {
  readonly evaluate: (
    candidate: Candidate,
    policyContext: PolicyContext,
    request: TRequest,
  ) => Promise<Decision | DecisionInput> | Decision | DecisionInput;
  readonly adapterName?: string;
  readonly adapterVersion?: string;
  readonly timeoutMs?: number;
  readonly policyTimeoutMs?: number;
  readonly maxConcurrentPolicyEvaluations?: number;
  readonly telemetryTimeoutMs?: number;
  readonly maxRetries?: number;
  readonly idempotent?: boolean;
  readonly maxCacheEntries?: number;
  readonly clock?: () => Date;
  readonly idProvider?: () => string;
  readonly onRecord?: (record: DecisionRecord) => void | Promise<void>;
  readonly isRetryable?: (error: unknown) => boolean;
}

interface CacheEntry<TResult> {
  readonly fingerprint: string;
  promise?: Promise<TResult>;
  settled: boolean;
}

export class PolicyBlockedError extends Error {
  readonly decisionRecord: DecisionRecord;

  constructor(record: DecisionRecord) {
    super(`speculative MCP request blocked by policy: ${record.decision.reasonCode}`);
    this.name = "PolicyBlockedError";
    this.decisionRecord = record;
  }
}

export class DuplicateRequestIdError extends Error {
  constructor(message = "MCP request ID was already used within the idempotency window") {
    super(message);
    this.name = "DuplicateRequestIdError";
  }
}

export class AdapterTimeoutError extends Error {
  constructor() {
    super("MCP adapter timed out");
    this.name = "AdapterTimeoutError";
  }
}

export class PolicyEvaluationTimeoutError extends Error {
  constructor() {
    super("MCP policy evaluation timed out; optional prefetch was denied");
    this.name = "PolicyEvaluationTimeoutError";
  }
}

export class RequestCancelledError extends Error {
  constructor() {
    super("MCP request was cancelled");
    this.name = "RequestCancelledError";
  }
}

export class MiddlewareConfigurationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "MiddlewareConfigurationError";
  }
}

function getPrefetchMetadata(request: McpRequestLike): PrefetchMetadata | undefined {
  const paramsMeta = request.params?._meta;
  const paramsPrefetch = (
    paramsMeta && typeof paramsMeta === "object"
      ? (paramsMeta as Record<string, unknown>).prefetchguard
      : undefined
  );
  const requestPrefetch = request._meta?.prefetchguard;
  const value = paramsPrefetch ?? requestPrefetch;
  if (!value || typeof value !== "object") return undefined;
  return value as PrefetchMetadata;
}

function toCandidate(value: CandidateMetadata): Candidate {
  if (value instanceof Candidate) return value;
  const predictor = value.predictor;
  const estimatedCosts = (value.estimatedCosts ?? []).map(
    (item) => new CostEstimate(item),
  );
  return new Candidate({
    candidateId: value.candidateId,
    predictorName: value.predictorName ?? predictor?.name ?? "",
    predictorVersion: value.predictorVersion ?? predictor?.version ?? "",
    resourceCategory: value.resourceCategory,
    ...(value.confidence !== undefined ? { confidence: value.confidence } : {}),
    estimatedCosts,
  });
}

function toPolicyContext(value: PolicyContext | PolicyContextInput): PolicyContext {
  return value instanceof PolicyContext ? value : new PolicyContext(value);
}

function requestKey(id: string | number): string {
  if (typeof id === "string" && id.length > 0 && id.length <= 128) return `string:${id}`;
  if (typeof id === "number" && Number.isSafeInteger(id)) return `number:${id}`;
  throw new MiddlewareConfigurationError("MCP request ID must be a non-empty string or safe integer");
}

async function fingerprintRequest(request: McpRequestLike): Promise<string> {
  let serialized: string;
  try {
    serialized = JSON.stringify(request);
  } catch {
    throw new MiddlewareConfigurationError("MCP request must be JSON serializable");
  }
  if (typeof serialized !== "string") {
    throw new MiddlewareConfigurationError("MCP request must be JSON serializable");
  }
  const cryptoApi = globalThis.crypto;
  if (!cryptoApi?.subtle) {
    throw new MiddlewareConfigurationError("Web Crypto SHA-256 is required for request idempotency");
  }
  const digest = await cryptoApi.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(serialized),
  );
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function nowMs(): number {
  return globalThis.performance?.now?.() ?? Date.now();
}

function timestamp(clock: () => Date): string {
  const value = clock();
  if (!(value instanceof Date) || !Number.isFinite(value.getTime())) {
    throw new MiddlewareConfigurationError("clock must return a valid Date");
  }
  return value.toISOString();
}

function errorCode(error: unknown, signal?: AbortSignal): string {
  if (signal?.aborted || error instanceof RequestCancelledError) return "request_cancelled";
  if (error instanceof AdapterTimeoutError) return "adapter_timeout";
  const candidate = error as { name?: string; code?: string } | null;
  if (candidate?.name === "ProtocolError" || candidate?.code === "MCP_PROTOCOL_ERROR") {
    return "protocol_error";
  }
  return "adapter_error";
}

function defaultRetryable(error: unknown): boolean {
  const code = (error as { code?: string } | null)?.code;
  return code === "ETIMEDOUT" || code === "ECONNRESET" || code === "EAI_AGAIN";
}

function invokeWithTimeout<TRequest extends McpRequestLike, TResult>(
  request: TRequest,
  handler: ToolHandler<TRequest, TResult>,
  externalSignal: AbortSignal | undefined,
  timeoutMs: number,
): Promise<TResult> {
  return new Promise((resolve, reject) => {
    if (externalSignal?.aborted) {
      reject(new RequestCancelledError());
      return;
    }
    const controller = new AbortController();
    let settled = false;
    let timedOut = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const cleanup = () => {
      if (timer !== undefined) clearTimeout(timer);
      externalSignal?.removeEventListener("abort", onExternalAbort);
      controller.signal.removeEventListener("abort", onAbort);
    };
    const finish = (callback: (value: any) => void, value: any) => {
      if (settled) return;
      settled = true;
      cleanup();
      callback(value);
    };
    const onAbort = () => {
      if (!timedOut) finish(reject, new RequestCancelledError());
    };
    const onExternalAbort = () => controller.abort(externalSignal?.reason);

    controller.signal.addEventListener("abort", onAbort, { once: true });
    externalSignal?.addEventListener("abort", onExternalAbort, { once: true });
    timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
      finish(reject, new AdapterTimeoutError());
    }, timeoutMs);

    Promise.resolve()
      .then(() => handler(request, { signal: controller.signal }))
      .then(
        (result) => finish(resolve, result),
        (error) => finish(reject, error),
      );
  });
}

export function createMcpPrefetchMiddleware<
  TRequest extends McpRequestLike = McpRequestLike,
  TResult = unknown,
>(options: MiddlewareOptions<TRequest>) {
  const timeoutMs = options.timeoutMs ?? 5_000;
  const policyTimeoutMs = options.policyTimeoutMs ?? 1_000;
  const maxConcurrentPolicyEvaluations = options.maxConcurrentPolicyEvaluations ?? 128;
  const telemetryTimeoutMs = options.telemetryTimeoutMs ?? 100;
  const maxRetries = options.maxRetries ?? 0;
  const maxCacheEntries = options.maxCacheEntries ?? 1_024;
  const idempotent = options.idempotent ?? false;
  if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) {
    throw new MiddlewareConfigurationError("timeoutMs must be positive and finite");
  }
  if (!Number.isFinite(policyTimeoutMs) || policyTimeoutMs <= 0) {
    throw new MiddlewareConfigurationError("policyTimeoutMs must be positive and finite");
  }
  if (!Number.isInteger(maxConcurrentPolicyEvaluations) || maxConcurrentPolicyEvaluations < 1) {
    throw new MiddlewareConfigurationError("maxConcurrentPolicyEvaluations must be a positive integer");
  }
  if (!Number.isFinite(telemetryTimeoutMs) || telemetryTimeoutMs <= 0) {
    throw new MiddlewareConfigurationError("telemetryTimeoutMs must be positive and finite");
  }
  if (!Number.isInteger(maxRetries) || maxRetries < 0 || maxRetries > 3) {
    throw new MiddlewareConfigurationError("maxRetries must be an integer from 0 to 3");
  }
  if (maxRetries > 0 && !idempotent) {
    throw new MiddlewareConfigurationError("retries require an explicitly idempotent tool");
  }
  if (!Number.isInteger(maxCacheEntries) || maxCacheEntries < 1) {
    throw new MiddlewareConfigurationError("maxCacheEntries must be a positive integer");
  }

  const clock = options.clock ?? (() => new Date());
  const cache = new Map<string, CacheEntry<TResult>>();
  let telemetryBusy = false;
  let telemetryDropped = 0;
  let telemetryFailed = 0;
  let telemetryTimedOut = 0;
  let policyInFlight = 0;
  let policyTimedOut = 0;
  let policyFailed = 0;
  let policySaturated = 0;

  async function emitRecord(record: DecisionRecord): Promise<void> {
    if (!options.onRecord) return;
    if (telemetryBusy) {
      telemetryDropped += 1;
      return;
    }
    telemetryBusy = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const delivery = Promise.resolve().then(() => options.onRecord?.(record));
    void delivery.then(
      () => { telemetryBusy = false; },
      () => {
        telemetryFailed += 1;
        telemetryBusy = false;
      },
    );
    const timeout = new Promise<boolean>((resolve) => {
      timer = setTimeout(() => resolve(true), telemetryTimeoutMs);
    });
    const timedOut = await Promise.race([
      delivery.then(() => false, () => false),
      timeout,
    ]);
    if (timer !== undefined) clearTimeout(timer);
    if (timedOut) telemetryTimedOut += 1;
  }

  async function execute(
    request: TRequest,
    metadata: PrefetchMetadata,
    fingerprint: string,
    handler: ToolHandler<TRequest, TResult>,
    signal?: AbortSignal,
  ): Promise<TResult> {
    const candidate = toCandidate(metadata.candidate);
    const policyContext = toPolicyContext(metadata.policyContext);
    if (policyInFlight >= maxConcurrentPolicyEvaluations) {
      policySaturated += 1;
      throw new MiddlewareConfigurationError("policy evaluator capacity is exhausted; optional prefetch was denied");
    }
    policyInFlight += 1;
    const evaluation = Promise.resolve().then(() => options.evaluate(candidate, policyContext, request));
    void evaluation.then(
      () => { policyInFlight -= 1; },
      () => { policyInFlight -= 1; },
    );
    let policyTimer: ReturnType<typeof setTimeout> | undefined;
    const policyTimeout = new Promise<never>((_resolve, reject) => {
      policyTimer = setTimeout(() => reject(new PolicyEvaluationTimeoutError()), policyTimeoutMs);
    });
    let decision: Decision;
    try {
      const evaluated = await Promise.race([evaluation, policyTimeout]);
      decision = evaluated instanceof Decision ? evaluated : new Decision(evaluated);
    } catch (error) {
      if (error instanceof PolicyEvaluationTimeoutError) policyTimedOut += 1;
      else policyFailed += 1;
      throw error;
    } finally {
      if (policyTimer !== undefined) clearTimeout(policyTimer);
    }
    const recordOptions = {
      clock,
      ...(options.idProvider ? { idProvider: options.idProvider } : {}),
      ...(metadata.traceId ? { traceId: metadata.traceId } : {}),
      ...(metadata.parentDecisionId ? { parentDecisionId: metadata.parentDecisionId } : {}),
    };

    if (decision.result !== DecisionResult.ALLOW) {
      const blockedRecord = createDecisionRecord(candidate, policyContext, decision, recordOptions);
      await emitRecord(blockedRecord);
      throw new PolicyBlockedError(blockedRecord);
    }

    const toolName =
      options.adapterName
      ?? (typeof request.params?.name === "string" ? request.params.name : "mcp_tool");
    const adapter = new AdapterAction({
      name: toolName,
      version: options.adapterVersion ?? "1.0.0",
      actionId: `mcp-${fingerprint.slice(0, 20)}`,
    });
    const baseRecord = createDecisionRecord(candidate, policyContext, decision, {
      ...recordOptions,
      adapter,
    });

    const started = nowMs();
    let attempt = 0;
    while (true) {
      try {
        const result = await invokeWithTimeout(request, handler, signal, timeoutMs);
        const protocolFailure = Boolean(
          result && typeof result === "object" && (result as { isError?: boolean }).isError,
        );
        const outcome = new Outcome({
          status: protocolFailure ? OutcomeStatus.FAILED : OutcomeStatus.HIT,
          observedAt: timestamp(clock),
          latencyMs: Math.min(3_600_000, Math.max(0, nowMs() - started)),
          ...(protocolFailure ? { errorCode: "protocol_error" } : {}),
        });
        await emitRecord(recordOutcome(baseRecord, outcome));
        return result;
      } catch (error) {
        const retryable = (options.isRetryable ?? defaultRetryable)(error);
        if (
          attempt < maxRetries
          && idempotent
          && retryable
          && !signal?.aborted
        ) {
          attempt += 1;
          continue;
        }
        const cancelled = signal?.aborted || error instanceof RequestCancelledError;
        const outcome = new Outcome({
          status: cancelled ? OutcomeStatus.CANCELLED : OutcomeStatus.FAILED,
          observedAt: timestamp(clock),
          latencyMs: Math.min(3_600_000, Math.max(0, nowMs() - started)),
          errorCode: errorCode(error, signal),
        });
        await emitRecord(recordOutcome(baseRecord, outcome));
        throw error;
      }
    }
  }

  const middleware = async function middleware(
    request: TRequest,
    handler: ToolHandler<TRequest, TResult>,
    signal?: AbortSignal,
  ): Promise<TResult> {
    const metadata = getPrefetchMetadata(request);
    if (!metadata || metadata.speculative !== true) {
      return handler(request, { signal: signal ?? new AbortController().signal });
    }
    if (!metadata.candidate || !metadata.policyContext) {
      throw new MiddlewareConfigurationError(
        "speculative requests require candidate and policyContext metadata",
      );
    }
    const key = requestKey(request.id);
    const fingerprint = await fingerprintRequest(request);
    const existing = cache.get(key);
    if (existing) {
      if (existing.fingerprint !== fingerprint) {
        throw new DuplicateRequestIdError("MCP request ID was reused with different request data");
      }
      if (existing.settled || !existing.promise) {
        throw new DuplicateRequestIdError();
      }
      cache.delete(key);
      cache.set(key, existing);
      return existing.promise;
    }

    while (cache.size >= maxCacheEntries) {
      const oldestSettled = [...cache.entries()].find(([, entry]) => entry.settled);
      if (!oldestSettled) {
        throw new MiddlewareConfigurationError("idempotency cache is full of in-flight requests");
      }
      cache.delete(oldestSettled[0]);
    }

    const entry: CacheEntry<TResult> = {
      fingerprint,
      settled: false,
    };
    const operation = execute(request, metadata, fingerprint, handler, signal);
    entry.promise = operation;
    cache.set(key, entry);
    void operation.finally(() => {
      entry.settled = true;
      entry.promise = undefined;
    }).catch(() => undefined);
    return operation;
  };

  return Object.assign(middleware, {
    getTelemetryStats: () => ({
      dropped: telemetryDropped,
      failed: telemetryFailed,
      timedOut: telemetryTimedOut,
    }),
    getPolicyStats: () => ({
      inFlight: policyInFlight,
      failed: policyFailed,
      saturated: policySaturated,
      timedOut: policyTimedOut,
    }),
    getIdempotencyStats: () => ({
      entries: cache.size,
      inFlight: [...cache.values()].filter((entry) => !entry.settled && Boolean(entry.promise)).length,
      settled: [...cache.values()].filter((entry) => entry.settled).length,
      keys: [...cache.keys()],
      states: [...cache.entries()].map(([key, entry]) => ({
        key, settled: entry.settled, hasPromise: Boolean(entry.promise),
      })),
    }),
  });
}
