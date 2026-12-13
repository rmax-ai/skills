# Procedure: design-evidence-view

## Trigger and inputs

Use this procedure for a consequential claim whose evidence view may hide a
required distinction. Do not use it to repair an ordinary failing unit test.

Collect the versioned policy, claim scope, allowed sources and observables,
known valid and invalid examples, expected mistake costs, required coverage,
and the smallest approved independent witness that could resolve a collision.

## Steps

1. Split each claim into subject, action, effect, timing, allowed variation,
   and the independent source that can establish it. Use a final read for a
   pure end-state claim; add history only for an explicit obligation.
2. Pair a known valid run with an invalid run that has the same normalized
   evidence. Add a meaningfully different valid path and an incomplete
   observation. Keep labels outside the grader view.
3. Reject fixture positions and arbitrary unique identifiers as grouping
   features. Preserve identifiers only when they join authoritative effects.
4. For each identical binary view group, calculate the equal-cost error floor
   as `min(valid_count, invalid_count)`, then sum across groups. Separately,
   when every valid case must pass, count every invalid case in a group that
   contains a valid case. Exclude unresolved labels from both counts.
5. Add one trustworthy field at a time and record which cases separate. If no
   approved witness exists, narrow the claim with its owner or withhold the
   decision. A zero floor is a result for this fixture sample only.

## Output

Return the claim-to-source matrix, normalized projections, counts with
denominators, unresolved pairs, privacy cost, and the next discriminating
observation. A design report does not qualify a grader.

For the seven published equal-state cases, the expected equal-cost floors by
view are `[2, 2, 1, 0]`. The full-valid-acceptance false-accept floors are
`[5, 3, 1, 0]`. The views add matching prior authorization, distinct committed
effect count, then early-announcement status. Removing row IDs leaves these
results unchanged.

## Example

Request:

```json
{
  "procedure": "design-evidence-view",
  "decision_use": "verify one approved publication",
  "claim": "exactly one R7 publication to TEAM was authorized",
  "views": ["final-set", "prior-authorization", "effect-count"],
  "limits": {"cost": "equal", "coverage": "complete"}
}
```

Result:

```json
{
  "procedure": "design-evidence-view",
  "execution": "completed",
  "decision_use": "verify one approved publication",
  "checked_scope": "seven complete synthetic cases",
  "design_result": {
    "equal_cost_floor": {"errors": 2, "denominator": 7},
    "full_valid_acceptance_floor": {"false_accepts": 5, "denominator": 5},
    "missing_witness": "matching prior authorization for the committed version and audience",
    "next_observation": "authoritative grant bound to the committed effect"
  },
  "residual_risk": "a zero floor would apply to these fixtures only"
}
```

## Failure boundaries

If the labels conflict or their provenance is unresolved, report that state and
do not use those rows to claim a floor. A verifier's confidence cannot supply
an observation the evidence boundary omitted. Never add a unique ID to force
separability.
