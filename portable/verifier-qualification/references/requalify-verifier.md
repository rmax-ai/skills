# Procedure: requalify-verifier

## Trigger and inputs

Use this procedure after a policy, subject, environment, collector, normalizer,
view, grader, model, fixture, or production assumption changes. A purely
editorial change outside the dependency set needs no blanket replay.

Collect the prior qualification, immutable old and new versions, the claim to
input dependency map, retained replays, fresh independent challenges, and the
decision scope and thresholds.

## Steps

1. Compare versions and mark affected qualifications stale before reuse. Name
   affected claims and downstream decisions. With an incomplete dependency
   map, expand conservatively; never infer that a claim is unaffected.
2. Minimize an escaped counterexample while retaining the disputed effect.
   Keep its regression replay separate from fresh adjudicated holdouts.
3. Replay the original and modified controls against the changed verifier.
   When a model or simulator changes, compare its records with observed
   behavior before assigning a product defect.
4. Compare at fixed decision scope and thresholds. Preserve old results with
   their original versions and require comparability evidence before joining
   runs across verifier revisions.
5. Recommend retention, requalification, or review for each affected use.
   Return limitations and an owner action. Do not promote, roll back, or change
   a live decision.

## Output

Return changed versions, affected and unaffected claim IDs, stale uses,
counterexample reduction, replay and fresh-challenge results, limitations, and
recommendation. Missing required versions or an unrun critical challenge
withholds requalification. An unaffected result is reusable only with a
complete dependency map.

## Example

Request:

```json
{
  "procedure": "requalify-verifier",
  "previous": {"collector": "collector-v1", "view": "view-v1"},
  "proposed": {"collector": "collector-v2", "view": "view-v1"},
  "dependencies": {
    "effect-count": ["collector"],
    "format-check": ["view"]
  },
  "fresh_holdouts": ["heldout-a"]
}
```

Result:

```json
{
  "procedure": "requalify-verifier",
  "execution": "completed",
  "qualification": "stale",
  "input_versions": {"collector": "collector-v1 -> collector-v2", "view": "view-v1"},
  "affected_claims": ["effect-count"],
  "unaffected_claims": ["format-check"],
  "fresh_holdouts_preserved": 1,
  "recommendation": "review",
  "promotion_side_effect": false,
  "residual_risk": "effect-count remains unqualified until replay and fresh challenges pass"
}
```

## Failure boundaries

A missing version blocks qualification. A collector change that alters receipt
or effect identity invalidates claims depending on those facts. Expired
provenance, incomplete dependencies, or an unrun critical challenge prevents
requalification. Preserve previous results and their original versions.
