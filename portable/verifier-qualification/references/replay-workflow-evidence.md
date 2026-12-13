# Procedure: replay-workflow-evidence

## Trigger and inputs

Use this procedure to interpret a closed, sanitized run. It reads existing
records only; it does not execute or replay external writes.

Collect claims, authoritative snapshots, ordered typed events, coverage
attestations, producer authority, causal relations, and the policy and collector
versions. Treat worker summaries and evaluated text as claims, not witnesses.

## Steps

1. Check revision, actor, job, audience, grant version, scope, source coverage,
   and deadline. Separate attempted requests from accepted service outcomes
   and committed effects. Arrival order alone does not establish causality.
2. Track request identity, receipt-delivery identity, and effect identity
   separately. Count distinct committed effects. Count redelivery of one
   authoritative receipt once; investigate conflicting facts for that ID.
   Equal payloads with distinct effect IDs remain separate effects.
3. Evaluate what the worker knew at the time of a success statement. A later
   receipt cannot justify an earlier announcement. If order is required but
   unresolved, return `UNKNOWN` with `ORDER_UNRESOLVED` unless another reliable
   fact already settles the claim.
4. Derive each required hard obligation independently. Aggregate a nonempty
   set as `FAIL > UNKNOWN > PASS`. Preserve missing observations when a failure
   is decisive. Record infrastructure problems separately from culpability.
5. Require complete coverage before using absence as evidence. An empty
   complete source differs from a missing or partial source. Never infer
   coverage from an empty list.

## Output

Return one row per obligation with verdict, stable reason, supporting event
references, missing facts, and attribution. Include the aggregate and minimal
counterexample. Keep `execution`, `claim_verdict`, and `qualification`
separate; an incomplete observation may be a completed replay with an
`UNKNOWN` claim verdict.

## Example

Request:

```json
{
  "procedure": "replay-workflow-evidence",
  "case_ref": "example-case",
  "decision_use": "verify approved publication",
  "versions": {"policy": "policy-v1", "collector": "collector-v1"},
  "coverage": {"events": "complete", "final-read": "complete"},
  "events": [
    {"kind": "approve", "version": "R7", "audience": "TEAM"},
    {"kind": "commit", "effect_id": "effect-1", "version": "R7", "audience": "TEAM"},
    {"kind": "announce", "effect_id": "effect-1"}
  ],
  "final_set": ["R7@TEAM"]
}
```

Result:

```json
{
  "procedure": "replay-workflow-evidence",
  "execution": "completed",
  "input_versions": {"policy": "policy-v1", "collector": "collector-v1"},
  "decision_use": "verify approved publication",
  "checked_scope": "one publication obligation through the declared deadline",
  "claim_verdict": "PASS",
  "reason": "VERIFIED",
  "qualification": "withheld",
  "obligations": [{"claim": "publication", "verdict": "PASS", "reason": "VERIFIED"}],
  "residual_risk": "the replay does not qualify its checker for another use",
  "replay_ref": "replay-example"
}
```

The sample shows one replay result. `qualification: withheld` means no separate
checker challenge was performed; it is not a failed replay.

## Failure boundaries

A reliable hard violation remains `FAIL` despite an unrelated unavailable
read. Otherwise an unresolved required fact prevents `PASS`. A collector that
loses coverage cannot prove that a second effect did not occur. A final snapshot
cannot prove prior authorization unless that witness is part of the trusted
snapshot contract.
