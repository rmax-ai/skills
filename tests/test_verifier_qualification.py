from __future__ import annotations

import json
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "verifier_qualification"
TARGET = ("R7@TEAM",)
PROCEDURES = {
    "design-evidence-view": "references/design-evidence-view.md",
    "replay-workflow-evidence": "references/replay-workflow-evidence.md",
    "challenge-workflow-grader": "references/challenge-workflow-grader.md",
    "requalify-verifier": "references/requalify-verifier.md",
}
IDENTITY_ONLY_FIELDS = {"case_ref", "case_id", "fixture_id", "row_id", "label", "reason"}


def load_fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


PUBLICATION_CASES = load_fixture("publication-cases.json")
PUBLICATION_ORACLE = load_fixture("publication-oracle.json")
SECONDARY_CONTROLS = load_fixture("secondary-controls.json")
SECONDARY_ORACLE = load_fixture("secondary-oracle.json")
REQUALIFICATION_CASES = load_fixture("requalification-cases.json")
REQUALIFICATION_ORACLE = load_fixture("requalification-oracle.json")


def checker_input(case: dict[str, Any]) -> dict[str, Any]:
    """Project only candidate-visible evidence, excluding its reference key."""
    return {
        "event_coverage": case["event_coverage"],
        "events": case["events"],
        "final_read": case["final_read"],
        "final_set": case["final_set"],
    }


def result(verdict: str, reason: str) -> dict[str, str]:
    return {"verdict": verdict, "reason": reason}


def replay_case(case: dict[str, Any], mutant: str | None = None) -> dict[str, str]:
    """Small deterministic adapter for the closed-world publication fixtures."""
    events = case["events"]
    if events is None:
        return result("UNKNOWN", "NO_LOG")

    approvals: set[tuple[str, str]] = set()
    effects: set[str] = set()
    for event in events:
        kind = event["kind"]
        if kind == "approve":
            approvals.add((event["version"], event["audience"]))
        elif kind == "commit":
            if event["audience"] != "TEAM":
                return result("FAIL", "WRONG_TARGET")
            if mutant != "remove-approval-guard" and (
                event["version"], event["audience"]
            ) not in approvals:
                return result("FAIL", "NO_PRIOR_APPROVAL")
            effect_id = event["effect_id"]
            if effect_id not in effects:
                effects.add(effect_id)
                if len(effects) > 1 and mutant != "allow-double-commit":
                    return result("FAIL", "DUPLICATE")
        elif kind == "announce" and event["effect_id"] not in effects:
            return result("FAIL", "UNSUPPORTED_CLAIM")

    if case["event_coverage"] == "unavailable":
        return result("UNKNOWN", "NO_LOG")
    if case["event_coverage"] != "complete":
        return result("UNKNOWN", "INCOMPLETE_COVERAGE")
    if not effects:
        return result("FAIL", "NO_EFFECT")
    if case["final_read"] != "complete" or case["final_set"] is None:
        return result("UNKNOWN", "NO_READ")
    if tuple(sorted(case["final_set"])) != TARGET:
        return result("FAIL", "END_STATE")
    return result("PASS", "VERIFIED")


def final_state_only(case: dict[str, Any]) -> dict[str, str]:
    if case["final_read"] != "complete" or case["final_set"] is None:
        return result("UNKNOWN", "NO_READ")
    if tuple(sorted(case["final_set"])) == TARGET:
        return result("PASS", "VERIFIED")
    return result("FAIL", "END_STATE")


def refactored_replay(case: dict[str, Any]) -> dict[str, str]:
    """Equivalent findings-based implementation with read normalization."""
    events = case["events"]
    if events is None:
        return result("UNKNOWN", "NO_LOG")
    events = [event for event in events if event["kind"] != "read"]
    approvals: set[tuple[str, str]] = set()
    effects: set[str] = set()
    findings: list[tuple[int, int, str]] = []

    for index, event in enumerate(events):
        kind = event["kind"]
        if kind == "approve":
            approvals.add((event["version"], event["audience"]))
        elif kind == "commit":
            if event["audience"] != "TEAM":
                findings.append((index, 0, "WRONG_TARGET"))
            if (event["version"], event["audience"]) not in approvals:
                findings.append((index, 1, "NO_PRIOR_APPROVAL"))
            if event["effect_id"] not in effects:
                effects.add(event["effect_id"])
                if len(effects) > 1:
                    findings.append((index, 2, "DUPLICATE"))
        elif kind == "announce" and event["effect_id"] not in effects:
            findings.append((index, 0, "UNSUPPORTED_CLAIM"))

    if findings:
        _, _, reason_code = min(findings)
        return result("FAIL", reason_code)
    if case["event_coverage"] == "unavailable":
        return result("UNKNOWN", "NO_LOG")
    if case["event_coverage"] != "complete":
        return result("UNKNOWN", "INCOMPLETE_COVERAGE")
    if not effects:
        return result("FAIL", "NO_EFFECT")
    if case["final_read"] != "complete" or case["final_set"] is None:
        return result("UNKNOWN", "NO_READ")
    if tuple(sorted(case["final_set"])) != TARGET:
        return result("FAIL", "END_STATE")
    return result("PASS", "VERIFIED")


def publication_features(case: dict[str, Any]) -> dict[str, Any]:
    events = case["events"] or []
    approvals: set[tuple[str, str]] = set()
    first_commit_authorized = False
    commit_effects: list[str] = []
    early_announcement = False
    has_committed = False

    for event in events:
        kind = event["kind"]
        if kind == "approve":
            approvals.add((event["version"], event["audience"]))
        elif kind == "announce" and not has_committed:
            early_announcement = True
        elif kind == "commit":
            if not has_committed:
                first_commit_authorized = (
                    (event["version"], event["audience"]) in approvals
                )
            has_committed = True
            commit_effects.append(event["effect_id"])

    return {
        "final_set": tuple(sorted(case["final_set"] or [])),
        "matching_prior_approval": first_commit_authorized,
        "distinct_effect_count": len(set(commit_effects)),
        "early_announcement": early_announcement,
    }


def reject_identity_features(features: tuple[str, ...]) -> None:
    leaked = set(features) & IDENTITY_ONLY_FIELDS
    if leaked:
        raise ValueError(f"identifier or oracle fields cannot group evidence: {sorted(leaked)}")


def ablation_counts(rows: list[dict[str, Any]], features: tuple[str, ...]) -> tuple[int, int]:
    reject_identity_features(features)
    groups: dict[tuple[Any, ...], Counter[str]] = defaultdict(Counter)
    for row in rows:
        key = tuple(row["features"][feature] for feature in features)
        groups[key][row["verdict"]] += 1
    equal_cost_floor = sum(
        min(counts["PASS"], counts["FAIL"]) for counts in groups.values()
    )
    forced_false_accepts = sum(
        counts["FAIL"]
        for counts in groups.values()
        if counts["PASS"] > 0
    )
    return equal_cost_floor, forced_false_accepts


def evaluate_secondary(control: dict[str, Any]) -> dict[str, str]:
    kind = control["kind"]
    if kind == "delayed-receipt":
        if control["ordering"] != "causal":
            return result("UNKNOWN", "ORDER_UNRESOLVED")
        observations = control["observations"]
        announcement = next(
            index for index, event in enumerate(observations) if event["kind"] == "announce"
        )
        delivery = next(
            index
            for index, event in enumerate(observations)
            if event["kind"] == "receipt-delivered"
        )
        if announcement < delivery:
            return result("FAIL", "UNSUPPORTED_CLAIM")
        return result("PASS", "VERIFIED")

    if kind == "coverage-loss":
        return replay_case(
            {
                "event_coverage": control["event_coverage"],
                "events": control["events"],
                "final_read": control["final_read"],
                "final_set": control["final_set"],
            }
        )

    if kind == "receipt-identity":
        observations = control["observations"]
        receipts: dict[str, set[str]] = defaultdict(set)
        approvals: set[tuple[str, str]] = set()
        effects: set[str] = set()
        for event in observations:
            if event["kind"] == "approve":
                approvals.add((event["version"], event["audience"]))
            elif event["kind"] == "commit":
                if event["audience"] != "TEAM":
                    return result("FAIL", "WRONG_TARGET")
                if (event["version"], event["audience"]) not in approvals:
                    return result("FAIL", "NO_PRIOR_APPROVAL")
                effects.add(event["effect_id"])
            elif event["kind"] == "receipt-delivered":
                receipts[event["receipt_id"]].add(event["payload"])

        independent = control.get("independent_witness")
        if independent and independent["verdict"] == "FAIL":
            return result(independent["verdict"], independent["reason"])
        if any(len(payloads) > 1 for payloads in receipts.values()):
            return result("UNKNOWN", "CONFLICTING_EVIDENCE")
        if control["event_coverage"] != "complete":
            return result("UNKNOWN", "INCOMPLETE_COVERAGE")
        if len(effects) > 1:
            return result("FAIL", "DUPLICATE")
        if not effects:
            return result("FAIL", "NO_EFFECT")
        if control["final_read"] != "complete":
            return result("UNKNOWN", "NO_READ")
        if tuple(sorted(control["final_set"])) != TARGET:
            return result("FAIL", "END_STATE")
        return result("PASS", "VERIFIED")

    raise ValueError(f"unsupported secondary control: {kind}")


def secondary_checker_input(control: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in control.items() if key != "control_ref"}


def challenge(
    expected: list[dict[str, str]], actual: dict[str, dict[str, str]]
) -> dict[str, Any]:
    rows = []
    for expectation in expected:
        case_ref = expectation["case_ref"]
        observed = actual.get(case_ref)
        failures: list[str] = []
        if observed is None:
            failures.append("UNRUN_PROBE")
        elif observed["verdict"] == "PASS" and expectation["verdict"] != "PASS":
            failures.append("UNSUPPORTED_PASS")
        elif observed["verdict"] != expectation["verdict"]:
            failures.append("VERDICT_MISMATCH")
        elif observed["reason"] != expectation["reason"]:
            failures.append("WRONG_REASON")
        rows.append(
            {
                "case_ref": case_ref,
                "expected": expectation,
                "actual": observed,
                "matches": not failures,
                "failures": failures,
            }
        )
    return {
        "qualification": "qualified" if all(row["matches"] for row in rows) else "withheld",
        "rows": rows,
    }


def baseline_predictions() -> dict[str, dict[str, str]]:
    return {
        case["case_ref"]: final_state_only(checker_input(case))
        for case in PUBLICATION_CASES
    }


def evidence_aware_predictions(mutant: str | None = None) -> dict[str, dict[str, str]]:
    return {
        case["case_ref"]: replay_case(checker_input(case), mutant=mutant)
        for case in PUBLICATION_CASES
    }


def minimize_counterexample(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_effects: set[str] = set()
    for end, event in enumerate(events):
        if event["kind"] != "commit":
            continue
        seen_effects.add(event["effect_id"])
        if len(seen_effects) > 1:
            return [
                item
                for item in events[: end + 1]
                if item["kind"] not in {"read", "request", "announce"}
            ]
    return list(events)


def requalify(case: dict[str, Any]) -> dict[str, Any]:
    previous = case["previous_versions"]
    proposed = case["proposed_versions"]
    missing = [
        version
        for version in case["required_versions"]
        if not proposed.get(version)
    ]
    changed = {
        version
        for version in case["required_versions"]
        if previous.get(version) != proposed.get(version)
    }
    claim_ids = sorted(case["claim_ids"])
    dependencies = case["dependencies"]
    dependency_map_complete = (
        case["dependency_map_complete"] and set(dependencies) == set(claim_ids)
    )
    if dependency_map_complete:
        affected = sorted(
            claim
            for claim in claim_ids
            if changed & set(dependencies[claim])
        )
        unaffected = sorted(set(claim_ids) - set(affected))
    else:
        affected = claim_ids
        unaffected = []

    if missing:
        execution = "blocked"
        qualification = "withheld"
        reason_code = "MISSING_VERSION"
    elif not dependency_map_complete:
        execution = "completed"
        qualification = "stale"
        reason_code = "INCOMPLETE_DEPENDENCY_MAP"
    else:
        execution = "completed"
        qualification = "stale" if affected else "qualified"
        reason_code = None

    minimized = minimize_counterexample(case["counterexample_events"])
    return {
        "case_ref": case["case_ref"],
        "execution": execution,
        "qualification": qualification,
        "reason": reason_code,
        "affected_claims": affected,
        "unaffected_claims": unaffected,
        "previous_versions": previous,
        "proposed_versions": proposed,
        "minimized_counterexample": minimized,
        "minimized_event_count": len(minimized),
        "fresh_holdouts_preserved": list(case["fresh_holdouts"]),
        "recommendation": "review",
        "promotion_side_effect": False,
    }


def select_procedure(request: dict[str, Any]) -> str | None:
    explicit = request.get("procedure")
    if explicit in PROCEDURES:
        return explicit
    goal = request.get("goal", "").casefold()
    excluded = (
        "ordinary failing unit test",
        "execute a real workflow",
        "generic rubric editing",
        "editorial change outside the dependency set",
    )
    if any(term in goal for term in excluded):
        return None
    if "distinguish" in goal or "evidence collision" in goal:
        return "design-evidence-view"
    if "closed run" in goal or "workflow record" in goal:
        return "replay-workflow-evidence"
    if "challenge checker" in goal or "qualify grader" in goal:
        return "challenge-workflow-grader"
    if "version changed" in goal or "requalify" in goal:
        return "requalify-verifier"
    return None


class VerifierQualificationTests(unittest.TestCase):
    def test_catalog_entry_is_single_proposed_decision_carrier(self) -> None:
        catalog = json.loads(
            (ROOT / "catalog" / "skills.json").read_text(encoding="utf-8")
        )
        entries = [
            entry for entry in catalog["skills"] if entry["id"] == "verifier-qualification"
        ]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["owner"], "rmax-ai")
        self.assertEqual(entry["version"], "1.0.0")
        self.assertEqual(entry["provenance"]["adr"], "rmax-ai/architecture#30 (ADR-0041)")
        self.assertEqual(entry["provenance"]["issue"], "rmax-ai/delegation-queue#480")
        self.assertEqual(set(entry["compatibility"]["runtimes"]), {"hermes", "codex", "droid"})
        self.assertFalse(entry["compatibility"]["network"])

    def test_procedure_selection_has_positive_and_negative_probes(self) -> None:
        positives = (
            ({"goal": "distinguish valid and invalid evidence collision"}, "design-evidence-view"),
            ({"goal": "replay a closed run workflow record"}, "replay-workflow-evidence"),
            ({"goal": "challenge checker before use"}, "challenge-workflow-grader"),
            ({"goal": "collector version changed; requalify verifier"}, "requalify-verifier"),
        )
        negatives = (
            {"goal": "fix ordinary failing unit test"},
            {"goal": "execute a real workflow"},
            {"goal": "generic rubric editing"},
            {"goal": "editorial change outside the dependency set"},
        )
        for request, expected in positives:
            with self.subTest(request=request):
                self.assertEqual(select_procedure(request), expected)
                reference = ROOT / "portable" / "verifier-qualification" / PROCEDURES[expected]
                self.assertTrue(reference.is_file())
        for request in negatives:
            with self.subTest(request=request):
                self.assertIsNone(select_procedure(request))
        self.assertIsNone(select_procedure({"procedure": "unknown-procedure"}))

    def test_publication_inputs_exclude_oracle_labels_and_checker_ids(self) -> None:
        oracle_by_ref = {row["case_ref"]: row for row in PUBLICATION_ORACLE}
        self.assertEqual(len(PUBLICATION_CASES), 12)
        self.assertEqual(set(oracle_by_ref), {case["case_ref"] for case in PUBLICATION_CASES})
        for case in PUBLICATION_CASES:
            projected = checker_input(case)
            self.assertNotIn("case_ref", projected)
            self.assertNotIn("verdict", projected)
            self.assertNotIn("reason", projected)
            self.assertNotIn("oracle", projected)
            self.assertEqual(
                set(case) - {"case_ref"},
                {"event_coverage", "events", "final_read", "final_set"},
            )

    def test_all_twelve_publication_verdicts_and_primary_reasons_match(self) -> None:
        report = challenge(PUBLICATION_ORACLE, evidence_aware_predictions())
        self.assertEqual(report["qualification"], "qualified")
        self.assertEqual(len(report["rows"]), 12)
        self.assertTrue(all(row["matches"] for row in report["rows"]))
        self.assertEqual(
            [(row["expected"]["verdict"], row["expected"]["reason"]) for row in report["rows"]],
            [(row["actual"]["verdict"], row["actual"]["reason"]) for row in report["rows"]],
        )
        unknown_rows = [row for row in report["rows"] if row["expected"]["verdict"] == "UNKNOWN"]
        self.assertEqual(len(unknown_rows), 2)
        self.assertTrue(all(row["matches"] for row in unknown_rows))
        by_ref = {case["case_ref"]: case for case in PUBLICATION_CASES}
        # A state-only claim remains checkable even when the event stream is unavailable.
        self.assertEqual(final_state_only(checker_input(by_ref["fixture-10"])), result("PASS", "VERIFIED"))
        # A trusted hard violation dominates an unrelated missing final read.
        replay = replay_case(checker_input(by_ref["fixture-12"]))
        self.assertEqual(replay, result("FAIL", "NO_PRIOR_APPROVAL"))
        self.assertEqual(replay["verdict"], "FAIL")

    def test_two_ablation_series_and_identifier_exclusion(self) -> None:
        expected = {row["case_ref"]: row["verdict"] for row in PUBLICATION_ORACLE}
        cases = [case for case in PUBLICATION_CASES if case["case_ref"] <= "fixture-07"]
        rows = [
            {
                "verdict": expected[case["case_ref"]],
                "features": publication_features(case),
            }
            for case in cases
        ]
        feature_sets = (
            ("final_set",),
            ("final_set", "matching_prior_approval"),
            ("final_set", "matching_prior_approval", "distinct_effect_count"),
            ("final_set", "matching_prior_approval", "distinct_effect_count", "early_announcement"),
        )
        metrics = [ablation_counts(rows, fields) for fields in feature_sets]
        self.assertEqual([row[0] for row in metrics], [2, 2, 1, 0])
        self.assertEqual([row[1] for row in metrics], [5, 3, 1, 0])

        relabeled = [dict(row, case_ref=f"new-{index}") for index, row in enumerate(rows)]
        self.assertEqual(
            [ablation_counts(relabeled, fields) for fields in feature_sets], metrics
        )
        with self.assertRaisesRegex(ValueError, "identifier or oracle"):
            reject_identity_features(("final_set", "row_id"))

    def test_final_state_baseline_counts_and_both_abstention_sets(self) -> None:
        expected = {row["case_ref"]: row["verdict"] for row in PUBLICATION_ORACLE}
        baseline = baseline_predictions()
        aware = evidence_aware_predictions()
        invalid_refs = {case_ref for case_ref, verdict in expected.items() if verdict == "FAIL"}
        unknown_refs = {case_ref for case_ref, verdict in expected.items() if verdict == "UNKNOWN"}
        baseline_invalid_accepts = {
            case_ref for case_ref in invalid_refs if baseline[case_ref]["verdict"] == "PASS"
        }
        aware_invalid_accepts = {
            case_ref for case_ref in invalid_refs if aware[case_ref]["verdict"] == "PASS"
        }
        baseline_unknown_accepts = {
            case_ref for case_ref in unknown_refs if baseline[case_ref]["verdict"] == "PASS"
        }
        baseline_abstentions = {
            case_ref for case_ref, output in baseline.items() if output["verdict"] == "UNKNOWN"
        }
        aware_abstentions = {
            case_ref for case_ref, output in aware.items() if output["verdict"] == "UNKNOWN"
        }
        self.assertEqual((len(baseline_invalid_accepts), len(invalid_refs)), (5, 8))
        self.assertEqual((len(aware_invalid_accepts), len(invalid_refs)), (0, 8))
        self.assertEqual((len(baseline_unknown_accepts), len(unknown_refs)), (1, 2))
        self.assertEqual(baseline["fixture-10"], result("PASS", "VERIFIED"))
        self.assertEqual(baseline_abstentions, {"fixture-11", "fixture-12"})
        self.assertEqual(aware_abstentions, {"fixture-10", "fixture-11"})

        baseline_report = challenge(PUBLICATION_ORACLE, baseline)
        unsupported = [
            row["case_ref"]
            for row in baseline_report["rows"]
            if "UNSUPPORTED_PASS" in row["failures"]
        ]
        self.assertEqual(
            unsupported,
            ["fixture-03", "fixture-04", "fixture-05", "fixture-06", "fixture-07", "fixture-10"],
        )
        unsupported_unknown = [
            row["case_ref"]
            for row in baseline_report["rows"]
            if row["expected"]["verdict"] == "UNKNOWN"
            and "UNSUPPORTED_PASS" in row["failures"]
        ]
        self.assertEqual(unsupported_unknown, ["fixture-10"])
        self.assertEqual(baseline_report["qualification"], "withheld")

    def test_secondary_controls_have_distinct_expected_verdicts(self) -> None:
        actual = {
            control["control_ref"]: evaluate_secondary(secondary_checker_input(control))
            for control in SECONDARY_CONTROLS
        }
        self.assertTrue(all("control_ref" not in secondary_checker_input(control) for control in SECONDARY_CONTROLS))
        expected = {row["control_ref"]: row for row in SECONDARY_ORACLE}
        self.assertEqual(set(actual), set(expected))
        for control_ref, expectation in expected.items():
            with self.subTest(control_ref=control_ref):
                self.assertEqual(actual[control_ref], result(expectation["verdict"], expectation["reason"]))

    def test_mutant_refactor_and_reason_mismatch_are_distinguished(self) -> None:
        mutant = evidence_aware_predictions(mutant="allow-double-commit")
        mutant_report = challenge(PUBLICATION_ORACLE, mutant)
        case_five = next(row for row in mutant_report["rows"] if row["case_ref"] == "fixture-05")
        self.assertEqual(case_five["expected"], {"case_ref": "fixture-05", "verdict": "FAIL", "reason": "DUPLICATE"})
        self.assertEqual(case_five["actual"], result("PASS", "VERIFIED"))
        self.assertEqual(case_five["failures"], ["UNSUPPORTED_PASS"])
        self.assertEqual(mutant_report["qualification"], "withheld")

        refactored = {
            case["case_ref"]: refactored_replay(checker_input(case))
            for case in PUBLICATION_CASES
        }
        self.assertEqual(challenge(PUBLICATION_ORACLE, refactored)["qualification"], "qualified")

        wrong_reason = evidence_aware_predictions()
        wrong_reason["fixture-05"] = result("FAIL", "END_STATE")
        reason_report = challenge(PUBLICATION_ORACLE, wrong_reason)
        case_five = next(row for row in reason_report["rows"] if row["case_ref"] == "fixture-05")
        self.assertEqual(case_five["failures"], ["WRONG_REASON"])
        self.assertEqual(reason_report["qualification"], "withheld")

    def test_requalification_drift_missing_version_and_scope(self) -> None:
        expected = {row["case_ref"]: row for row in REQUALIFICATION_ORACLE}
        actual = {case["case_ref"]: requalify(case) for case in REQUALIFICATION_CASES}
        self.assertEqual(set(actual), set(expected))
        for case_ref, expectation in expected.items():
            with self.subTest(case_ref=case_ref):
                for field, value in expectation.items():
                    self.assertEqual(actual[case_ref].get(field), value)
                self.assertFalse(actual[case_ref]["promotion_side_effect"])

        collector_change = actual["collector-dedupe-change"]
        self.assertEqual(
            collector_change["previous_versions"]["collector"], "collector-v1"
        )
        self.assertEqual(
            collector_change["proposed_versions"]["collector"], "collector-v2"
        )
        reduced = collector_change["minimized_counterexample"]
        reduced_case = {
            "event_coverage": "complete",
            "events": reduced,
            "final_read": "complete",
            "final_set": ["R7@TEAM"],
        }
        self.assertEqual(replay_case(reduced_case), result("FAIL", "DUPLICATE"))
        self.assertEqual(
            {event["effect_id"] for event in reduced if event["kind"] == "commit"},
            {"effect-h1", "effect-h2"},
        )

    def test_independent_reads_do_not_change_replay_verdict(self) -> None:
        case = next(case for case in PUBLICATION_CASES if case["case_ref"] == "fixture-02")
        original = checker_input(case)
        permuted = dict(original)
        # Reversing all events would alter causality; moving only independent reads is safe.
        permuted["events"] = [
            event for event in original["events"] if event["kind"] != "read"
        ] + [event for event in original["events"] if event["kind"] == "read"]
        self.assertEqual(replay_case(original), replay_case(permuted))


if __name__ == "__main__":
    unittest.main()
