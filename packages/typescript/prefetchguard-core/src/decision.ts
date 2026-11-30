/** Framework-neutral, metadata-only decision record primitives. */
export const SCHEMA_VERSION = "1.0.0" as const;

const IDENTIFIER = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/;
const REASON_CODE = /^[a-z][a-z0-9_]{0,63}$/;
const SHA256 = /^[a-f0-9]{64}$/;
const RFC3339 = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})$/;

export class DecisionValidationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "DecisionValidationError";
  }
}

export enum DecisionResult {
  ALLOW = "allow",
  DENY = "deny",
  DEFER = "defer",
}

export enum OutcomeStatus {
  HIT = "hit",
  MISS = "miss",
  UNUSED = "unused",
  FAILED = "failed",
  CANCELLED = "cancelled",
  UNKNOWN = "unknown",
}

export enum CostResource {
  TOKENS = "tokens",
  CPU = "cpu",
  MEMORY = "memory",
  NETWORK = "network",
  MONEY = "money",
}

const COST_UNITS: Readonly<Record<CostResource, string>> = Object.freeze({
  [CostResource.TOKENS]: "token",
  [CostResource.CPU]: "cpu_millisecond",
  [CostResource.MEMORY]: "byte",
  [CostResource.NETWORK]: "byte",
  [CostResource.MONEY]: "microdollar",
});

function identifier(value: unknown, fieldName: string): asserts value is string {
  if (typeof value !== "string" || !IDENTIFIER.test(value)) {
    throw new DecisionValidationError(`${fieldName} must be a bounded opaque identifier`);
  }
}

function boundedString(value: unknown, fieldName: string, limit = 128): asserts value is string {
  if (typeof value !== "string" || value.length < 1 || value.length > limit) {
    throw new DecisionValidationError(`${fieldName} must contain 1..${limit} characters`);
  }
}

function timestamp(value: unknown, fieldName: string): asserts value is string {
  if (typeof value !== "string") {
    throw new DecisionValidationError(`${fieldName} must be RFC 3339 with an explicit timezone`);
  }
  const match = RFC3339.exec(value);
  if (!match) {
    throw new DecisionValidationError(`${fieldName} must be RFC 3339 with an explicit timezone`);
  }
  const [, yearText, monthText, dayText, hourText, minuteText, secondText, zone] = match;
  const calendar = new Date(0);
  calendar.setUTCFullYear(Number(yearText), Number(monthText) - 1, Number(dayText));
  calendar.setUTCHours(Number(hourText), Number(minuteText), Number(secondText), 0);
  if (
    calendar.getUTCFullYear() !== Number(yearText) ||
    calendar.getUTCMonth() !== Number(monthText) - 1 ||
    calendar.getUTCDate() !== Number(dayText) ||
    Number(hourText) > 23 ||
    Number(minuteText) > 59 ||
    Number(secondText) > 59 ||
    !Number.isFinite(Date.parse(value)) ||
    (zone !== "Z" && (Number(zone.slice(1, 3)) > 23 || Number(zone.slice(4, 6)) > 59))
  ) {
    throw new DecisionValidationError(`${fieldName} is not a valid timestamp`);
  }
}

function finiteNonnegative(value: unknown, fieldName: string): asserts value is number {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
    throw new DecisionValidationError(`${fieldName} must be finite and non-negative`);
  }
}

function formatDate(value: Date): string {
  if (!(value instanceof Date) || !Number.isFinite(value.getTime())) {
    throw new DecisionValidationError("clock must return a valid Date");
  }
  const rendered = value.toISOString();
  return value.getUTCMilliseconds() === 0 ? rendered.replace(".000Z", "Z") : rendered;
}

export interface CostEstimateInput {
  readonly resource: CostResource | string;
  readonly amount: number;
  readonly unit: string;
}

export class CostEstimate {
  readonly resource: CostResource;
  readonly amount: number;
  readonly unit: string;

  constructor(input: CostEstimateInput) {
    if (!Object.values(CostResource).includes(input.resource as CostResource)) {
      throw new DecisionValidationError("unsupported cost resource");
    }
    const resource = input.resource as CostResource;
    finiteNonnegative(input.amount, "estimated cost amount");
    if (input.unit !== COST_UNITS[resource]) {
      throw new DecisionValidationError("cost resource and unit do not match");
    }
    this.resource = resource;
    this.amount = input.amount;
    this.unit = input.unit;
    Object.freeze(this);
  }

  toJSON(): { resource: string; amount: number; unit: string } {
    return { resource: this.resource, amount: this.amount, unit: this.unit };
  }
}

export interface CandidateInput {
  readonly candidateId: string;
  readonly predictorName: string;
  readonly predictorVersion: string;
  readonly resourceCategory: string;
  readonly confidence?: number;
  readonly estimatedCosts?: readonly CostEstimate[];
}

export class Candidate {
  readonly candidateId: string;
  readonly predictorName: string;
  readonly predictorVersion: string;
  readonly resourceCategory: string;
  readonly confidence?: number;
  readonly estimatedCosts: readonly CostEstimate[];

  constructor(input: CandidateInput) {
    identifier(input.candidateId, "candidate_id");
    boundedString(input.predictorName, "predictor_name");
    boundedString(input.predictorVersion, "predictor_version", 64);
    if (!/^[a-z][a-z0-9._-]{0,63}$/.test(input.resourceCategory)) {
      throw new DecisionValidationError("resource_category must be a lowercase category slug");
    }
    if (input.confidence !== undefined) {
      if (
        typeof input.confidence !== "number" ||
        !Number.isFinite(input.confidence) ||
        input.confidence < 0 ||
        input.confidence > 1
      ) {
        throw new DecisionValidationError("confidence must be between 0 and 1");
      }
    }
    const costs = input.estimatedCosts ?? [];
    if (!Array.isArray(costs) || costs.length > 16 || !costs.every((item) => item instanceof CostEstimate)) {
      throw new DecisionValidationError("estimated_costs must contain at most 16 CostEstimate values");
    }
    this.candidateId = input.candidateId;
    this.predictorName = input.predictorName;
    this.predictorVersion = input.predictorVersion;
    this.resourceCategory = input.resourceCategory;
    if (input.confidence !== undefined) this.confidence = input.confidence;
    this.estimatedCosts = Object.freeze([...costs]);
    Object.freeze(this);
  }

  toJSON(): Record<string, unknown> {
    const result: Record<string, unknown> = {
      candidateId: this.candidateId,
      predictor: { name: this.predictorName, version: this.predictorVersion },
      resourceCategory: this.resourceCategory,
    };
    if (this.confidence !== undefined) result.confidence = this.confidence;
    if (this.estimatedCosts.length > 0) result.estimatedCosts = this.estimatedCosts;
    return result;
  }
}

export interface PolicyContextInput {
  readonly policyId: string;
  readonly version: string;
  readonly sha256: string;
}

export class PolicyContext {
  readonly policyId: string;
  readonly version: string;
  readonly sha256: string;

  constructor(input: PolicyContextInput) {
    identifier(input.policyId, "policy_id");
    boundedString(input.version, "policy version", 64);
    if (!SHA256.test(input.sha256)) {
      throw new DecisionValidationError("policy sha256 must be 64 lowercase hexadecimal characters");
    }
    this.policyId = input.policyId;
    this.version = input.version;
    this.sha256 = input.sha256;
    Object.freeze(this);
  }

  toJSON(): { policyId: string; version: string; sha256: string } {
    return { policyId: this.policyId, version: this.version, sha256: this.sha256 };
  }
}

export interface DecisionInput {
  readonly result: DecisionResult | string;
  readonly reasonCode: string;
  readonly matchedRuleIds?: readonly string[];
}

export class Decision {
  readonly result: DecisionResult;
  readonly reasonCode: string;
  readonly matchedRuleIds: readonly string[];

  constructor(input: DecisionInput) {
    if (!Object.values(DecisionResult).includes(input.result as DecisionResult)) {
      throw new DecisionValidationError("decision result must be allow, deny, or defer");
    }
    if (!REASON_CODE.test(input.reasonCode)) {
      throw new DecisionValidationError("reason_code must be a stable lowercase code");
    }
    const ruleIds = input.matchedRuleIds ?? [];
    if (!Array.isArray(ruleIds) || ruleIds.length > 128) {
      throw new DecisionValidationError("matched_rule_ids cannot contain more than 128 items");
    }
    for (const ruleId of ruleIds) identifier(ruleId, "matched_rule_id");
    if (new Set(ruleIds).size !== ruleIds.length) {
      throw new DecisionValidationError("matched_rule_ids must be unique");
    }
    this.result = input.result as DecisionResult;
    this.reasonCode = input.reasonCode;
    this.matchedRuleIds = Object.freeze([...ruleIds]);
    Object.freeze(this);
  }

  toJSON(): { result: string; reasonCode: string; matchedRuleIds: readonly string[] } {
    return {
      result: this.result,
      reasonCode: this.reasonCode,
      matchedRuleIds: this.matchedRuleIds,
    };
  }
}

export interface AdapterActionInput {
  readonly name: string;
  readonly version: string;
  readonly actionId: string;
}

export class AdapterAction {
  readonly name: string;
  readonly version: string;
  readonly actionId: string;

  constructor(input: AdapterActionInput) {
    boundedString(input.name, "adapter name");
    boundedString(input.version, "adapter version", 64);
    identifier(input.actionId, "action_id");
    this.name = input.name;
    this.version = input.version;
    this.actionId = input.actionId;
    Object.freeze(this);
  }

  toJSON(): { name: string; version: string; actionId: string } {
    return { name: this.name, version: this.version, actionId: this.actionId };
  }
}

export interface OutcomeInput {
  readonly status: OutcomeStatus | string;
  readonly observedAt: string;
  readonly latencyMs?: number;
  readonly errorCode?: string;
}

export class Outcome {
  readonly status: OutcomeStatus;
  readonly observedAt: string;
  readonly latencyMs?: number;
  readonly errorCode?: string;

  constructor(input: OutcomeInput) {
    if (!Object.values(OutcomeStatus).includes(input.status as OutcomeStatus)) {
      throw new DecisionValidationError("unsupported outcome status");
    }
    timestamp(input.observedAt, "observed_at");
    if (input.latencyMs !== undefined) {
      finiteNonnegative(input.latencyMs, "latency_ms");
      if (input.latencyMs > 3_600_000) {
        throw new DecisionValidationError("latency_ms exceeds one hour");
      }
    }
    if (input.errorCode !== undefined && !REASON_CODE.test(input.errorCode)) {
      throw new DecisionValidationError("error_code must be a stable lowercase code");
    }
    this.status = input.status as OutcomeStatus;
    this.observedAt = input.observedAt;
    if (input.latencyMs !== undefined) this.latencyMs = input.latencyMs;
    if (input.errorCode !== undefined) this.errorCode = input.errorCode;
    Object.freeze(this);
  }

  toJSON(): Record<string, unknown> {
    const result: Record<string, unknown> = {
      status: this.status,
      observedAt: this.observedAt,
    };
    if (this.latencyMs !== undefined) result.latencyMs = this.latencyMs;
    if (this.errorCode !== undefined) result.errorCode = this.errorCode;
    return result;
  }
}

export interface DecisionRecordInput {
  readonly decisionId: string;
  readonly occurredAt: string;
  readonly candidate: Candidate;
  readonly policyContext: PolicyContext;
  readonly decision: Decision;
  readonly traceId?: string;
  readonly parentDecisionId?: string;
  readonly adapter?: AdapterAction;
  readonly outcome?: Outcome;
  readonly schemaVersion?: string;
}

export class DecisionRecord {
  readonly decisionId: string;
  readonly occurredAt: string;
  readonly candidate: Candidate;
  readonly policyContext: PolicyContext;
  readonly decision: Decision;
  readonly traceId?: string;
  readonly parentDecisionId?: string;
  readonly adapter?: AdapterAction;
  readonly outcome?: Outcome;
  readonly schemaVersion: string;

  constructor(input: DecisionRecordInput) {
    identifier(input.decisionId, "decision_id");
    timestamp(input.occurredAt, "occurred_at");
    if (input.traceId !== undefined) identifier(input.traceId, "trace_id");
    if (input.parentDecisionId !== undefined) identifier(input.parentDecisionId, "parent_decision_id");
    const version = input.schemaVersion ?? SCHEMA_VERSION;
    if (version !== SCHEMA_VERSION) throw new DecisionValidationError("unsupported decision schema version");
    if (!(input.candidate instanceof Candidate)) throw new DecisionValidationError("candidate must be a Candidate");
    if (!(input.policyContext instanceof PolicyContext)) throw new DecisionValidationError("policy_context must be a PolicyContext");
    if (!(input.decision instanceof Decision)) throw new DecisionValidationError("decision must be a Decision");
    if (input.adapter !== undefined && !(input.adapter instanceof AdapterAction)) {
      throw new DecisionValidationError("adapter must be an AdapterAction");
    }
    if (input.outcome !== undefined && !(input.outcome instanceof Outcome)) {
      throw new DecisionValidationError("outcome must be an Outcome");
    }
    this.decisionId = input.decisionId;
    this.occurredAt = input.occurredAt;
    this.candidate = input.candidate;
    this.policyContext = input.policyContext;
    this.decision = input.decision;
    if (input.traceId !== undefined) this.traceId = input.traceId;
    if (input.parentDecisionId !== undefined) this.parentDecisionId = input.parentDecisionId;
    if (input.adapter !== undefined) this.adapter = input.adapter;
    if (input.outcome !== undefined) this.outcome = input.outcome;
    this.schemaVersion = version;
    Object.freeze(this);
  }

  toJSON(): Record<string, unknown> {
    const result: Record<string, unknown> = {
      schemaVersion: this.schemaVersion,
      decisionId: this.decisionId,
      occurredAt: this.occurredAt,
      candidate: this.candidate,
      policyContext: this.policyContext,
      decision: this.decision,
    };
    if (this.traceId !== undefined) result.traceId = this.traceId;
    if (this.parentDecisionId !== undefined) result.parentDecisionId = this.parentDecisionId;
    if (this.adapter !== undefined) result.adapter = this.adapter;
    if (this.outcome !== undefined) result.outcome = this.outcome;
    return result;
  }
}

export interface CreateDecisionRecordOptions {
  readonly adapter?: AdapterAction;
  readonly outcome?: Outcome;
  readonly traceId?: string;
  readonly parentDecisionId?: string;
  readonly clock?: () => Date;
  readonly idProvider?: () => string;
  readonly occurredAt?: string;
}

function defaultIdProvider(): string {
  const provider = globalThis.crypto?.randomUUID;
  if (typeof provider !== "function") {
    throw new DecisionValidationError("id_provider is required when crypto.randomUUID is unavailable");
  }
  return provider.call(globalThis.crypto);
}

export function createDecisionRecord(
  candidate: Candidate,
  policyContext: PolicyContext,
  decision: Decision,
  options: CreateDecisionRecordOptions = {},
): DecisionRecord {
  const now = (options.clock ?? (() => new Date()))();
  const occurredAt = options.occurredAt ?? formatDate(now);
  const decisionId = (options.idProvider ?? defaultIdProvider)();
  if (typeof decisionId !== "string") {
    throw new DecisionValidationError("id_provider must return a string");
  }
  return new DecisionRecord({
    decisionId,
    occurredAt,
    candidate,
    policyContext,
    decision,
    ...(options.adapter !== undefined ? { adapter: options.adapter } : {}),
    ...(options.outcome !== undefined ? { outcome: options.outcome } : {}),
    ...(options.traceId !== undefined ? { traceId: options.traceId } : {}),
    ...(options.parentDecisionId !== undefined ? { parentDecisionId: options.parentDecisionId } : {}),
  });
}

export function recordOutcome(record: DecisionRecord, outcome: Outcome): DecisionRecord {
  if (!(record instanceof DecisionRecord)) {
    throw new DecisionValidationError("record must be a DecisionRecord");
  }
  if (record.outcome !== undefined) {
    throw new DecisionValidationError("an outcome is already attached to this decision");
  }
  if (!(outcome instanceof Outcome)) {
    throw new DecisionValidationError("outcome must be an Outcome");
  }
  return new DecisionRecord({
    decisionId: record.decisionId,
    occurredAt: record.occurredAt,
    candidate: record.candidate,
    policyContext: record.policyContext,
    decision: record.decision,
    ...(record.traceId !== undefined ? { traceId: record.traceId } : {}),
    ...(record.parentDecisionId !== undefined ? { parentDecisionId: record.parentDecisionId } : {}),
    ...(record.adapter !== undefined ? { adapter: record.adapter } : {}),
    outcome,
    schemaVersion: record.schemaVersion,
  });
}

export async function createDecisionRecordAsync(
  candidate: Candidate,
  policyContext: PolicyContext,
  decision: Decision,
  options: CreateDecisionRecordOptions = {},
): Promise<DecisionRecord> {
  return createDecisionRecord(candidate, policyContext, decision, options);
}

export async function recordOutcomeAsync(
  record: DecisionRecord,
  outcome: Outcome,
): Promise<DecisionRecord> {
  return recordOutcome(record, outcome);
}
