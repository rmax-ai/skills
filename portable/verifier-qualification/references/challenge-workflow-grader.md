# Procedure: challenge-workflow-grader

## Trigger and inputs

Use this procedure before a checker contributes to ranking, reward, promotion,
or release review. Generic rubric editing and stochastic-judge calibration
remain with their existing skills.

Collect the actual checker or a trusted deterministic adapter, policy, blinded
fixture inputs, separately stored expected verdicts and reasons, intended use,
thresholds, known assumptions, shared logic, label provenance, and a declared
execution budget. If the checker cannot run, return a proposed matrix with
execution `blocked`; a walkthrough is not a measured result.

## Steps

1. Freeze independent labels and reasons before scoring. Keep evaluator-only
expectations and fixture identifiers out of checker inputs. Record label
provenance, shared assumptions, and unresolved disputes.
2. Include a valid reference, valid alternative, one fault per hard rule,
   incomplete observations, a known violation with an unrelated missing fact,
   and negative controls. Compare both verdict and primary reason.
3. An `UNKNOWN` passes only when the independent expectation for that evidence
   view is `UNKNOWN` and the reason matches. A correct abstention can pass a
   probe without verifying the underlying workflow. An unrun check remains
   unresolved, not a pass.
4. In a disposable checker, remove an approval guard or allow a second commit;
   the suite must detect the intended fault. Verify a behavior-preserving
   refactor retains valid verdicts. For stochastic judges, require the
   independent calibration procedure and repeat budget.
5. Report expected and actual rows, reason mismatches, invalid accepts, valid
   rejects, unsupported passes, abstentions by class, denominators, exclusions,
   and coverage gaps. Withhold qualification for an unsupported pass, rejected
   required valid path, wrong reason, contamination, unresolved mandatory
   probe, or broken negative control.

## Output

Return a bounded qualification record scoped to use, evidence boundary,
versions, and tested conditions. A qualified result is not a release decision
or authorization.

The final-state-only baseline on the publication fixtures accepts 5 of 8 known
invalid cases and passes 1 of 2 expected-unknown cases. Its pass on a case with
an unavailable event log is unsupported. The evidence-aware adapter matches all
twelve independent verdicts and primary reasons, with 0 of 8 known invalid
accepts. These are closed-world synthetic fixture results, not runtime claims.

## Example

Request:

```json
{
  "procedure": "challenge-workflow-grader",
  "decision_use": "verify publication checker before ranking",
  "checker": "trusted-local-adapter-v1",
  "fixtures": "blinded-publication-suite-v1",
  "required_probes": ["valid-alternative", "double-commit-mutant", "incomplete-coverage", "reason-match"]
}
```

Result:

```json
{
  "procedure": "challenge-workflow-grader",
  "execution": "completed",
  "qualification": "qualified",
  "decision_use": "verify publication checker before ranking",
  "input_versions": {"checker": "trusted-local-adapter-v1", "fixtures": "blinded-publication-suite-v1"},
  "scope": "synthetic publication fixtures only",
  "rows": 12,
  "verdict_and_reason_matches": 12,
  "known_invalid_accepts": {"count": 0, "denominator": 8},
  "unsupported_passes": 0,
  "runtime_trials": "not performed",
  "residual_risk": "no runtime adapter or stochastic judge was exercised"
}
```

## Failure boundaries

A correct `UNKNOWN` for an incomplete view is a successful test of that probe,
not evidence that the full workflow passed. Never provide the oracle or case ID
to the candidate checker. Retain failed controls and counterexamples; do not
tune the frozen protocol to make a score pass.
