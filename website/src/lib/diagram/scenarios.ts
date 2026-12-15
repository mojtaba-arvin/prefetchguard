// Illustrative candidates replayed by the "How it works" diagram and GIF export.
// They mirror the decision model in the PrefetchGuard README; reason codes and
// outcomes are examples, not a fixed API surface.
//
// Canvas copy is deliberately short and plain-English: the same frames are
// exported as GIFs that are usually viewed at phone size in a social feed.
// Technical detail (candidate IDs, reason codes) is shown in HTML next to the canvas.

export type Decision = 'allow' | 'deny' | 'defer'

export type RuleMark = 'pass' | 'fail' | 'wait'

export interface Scenario {
  id: string
  decision: Decision
  /** What the agent wants to do ahead of time, in plain words. */
  guess: string
  /** Prediction confidence in percent. */
  confidence: number
  /** Exactly three checks, shown one after another inside the gate. */
  checks: [Check, Check, Check]
  /** Plain-words line written to the evidence log once the decision is made. */
  record: string
  /** Longer explanation for the page caption (HTML, not canvas). */
  story: string
  /** Illustrative technical identifiers for the page caption. */
  candidate: string
  reason: string
}

export interface Check {
  label: string
  mark: RuleMark
}

export const SCENARIOS: Scenario[] = [
  {
    id: 'allow',
    decision: 'allow',
    guess: 'Load the product catalog',
    confidence: 93,
    checks: [
      { label: 'Confident enough', mark: 'pass' },
      { label: 'Read-only', mark: 'pass' },
      { label: 'Conditions met', mark: 'pass' },
    ],
    record: 'Prefetch was used 1.4 s later',
    story:
      'A confident guess to read a public catalog passes every check. PrefetchGuard allows it, the fetch runs once, and the log later records that the result was actually used.',
    candidate: 'doc:catalog-482',
    reason: 'policy_allow',
  },
  {
    id: 'deny',
    decision: 'deny',
    guess: 'Send a reminder email',
    confidence: 86,
    checks: [
      { label: 'Confident enough', mark: 'pass' },
      { label: 'Sends an email', mark: 'fail' },
      { label: 'Conditions met', mark: 'pass' },
    ],
    record: 'Nothing sent · 0 tokens spent',
    story:
      'The agent wants to send an email before anyone asked. That is a side effect, so PrefetchGuard denies it: nothing runs, no tokens are spent, and the user’s own request still completes.',
    candidate: 'tool:send_reminder',
    reason: 'side_effect_denied',
  },
  {
    id: 'defer',
    decision: 'defer',
    guess: 'Run the Q3 forecast',
    confidence: 88,
    checks: [
      { label: 'Confident enough', mark: 'pass' },
      { label: 'Read-only', mark: 'pass' },
      { label: 'Data saver on', mark: 'wait' },
    ],
    record: 'Held until conditions are met',
    story:
      'The guess is reasonable, but data-saver mode is on. PrefetchGuard defers it, so nothing runs now and the reason is recorded for later.',
    candidate: 'query:q3-forecast',
    reason: 'conditions_unmet',
  },
]

export const DECISION_COPY: Record<Decision, { label: string; verdict: string }> = {
  allow: { label: 'ALLOW', verdict: 'Runs once' },
  defer: { label: 'DEFER', verdict: 'Not now' },
  deny: { label: 'DENY', verdict: 'Never runs' },
}

export const DECISION_ORDER: Decision[] = ['allow', 'defer', 'deny']
