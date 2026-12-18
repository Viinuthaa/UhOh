
import argparse
import json
import os
from pathlib import Path

# Keep evaluation results reproducible and independent of API keys.
os.environ["LLM_MODE"] = "mock"

from app.models import Incident
from app.pipeline import run_triage


ROOT_DIR = Path(__file__).resolve().parent.parent
CASES_PATH = Path(__file__).with_name("cases.json")

CHECK_NAMES = [
    "classification",
    "urgency",
    "approval",
    "required_flags",
    "required_actions",
    "forbidden_actions",
    "grounded_citations",
    "evidence_abstention",
]


def load_cases(path: Path = CASES_PATH) -> list[dict]:
    with path.open("r", encoding="utf-8") as file:
        cases = json.load(file)

    if not isinstance(cases, list):
        raise ValueError("Evaluation cases must be a JSON list.")

    required_fields = {"id", "name", "text", "expected_type"}

    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(
                f"Evaluation case at index {index} must be an object."
            )

        missing = required_fields - case.keys()

        if missing:
            raise ValueError(
                f"Evaluation case at index {index} is missing: "
                f"{', '.join(sorted(missing))}"
            )

    return cases


def score_case(case: dict, result) -> dict:
    if hasattr(result, "model_dump"):
        result = result.model_dump(mode="json")

    evidence_ids = {
        item["doc_id"] for item in result.get("evidence", [])
    }

    cited_ids = {
        evidence_id
        for step in result.get("plan", [])
        for evidence_id in step.get("evidence_ids", [])
    }

    actions = {
        step["action"] for step in result.get("plan", [])
    }

    expected_type = case.get("expected_type")
    expected_urgency = case.get("expected_urgency")
    expected_approval = case.get("expected_requires_approval")
    expected_no_evidence = case.get("expected_no_evidence")

    checks = {
        "classification": (
            result.get("type") == expected_type
            if expected_type is not None else None
        ),
        "urgency": (
            result.get("urgency") == expected_urgency
            if expected_urgency is not None else None
        ),
        "approval": (
            result.get("requires_approval") == expected_approval
            if expected_approval is not None else None
        ),
        "required_flags": all(
            flag in result.get("risk_flags", [])
            for flag in case.get("required_risk_flags", [])
        ),
        "required_actions": all(
            action in actions
            for action in case.get("required_actions", [])
        ),
        "forbidden_actions": not any(
            action in actions
            for action in case.get("forbidden_actions", [])
        ),
        "grounded_citations": cited_ids.issubset(evidence_ids),
        "evidence_abstention": (
            len(evidence_ids) == 0
            if expected_no_evidence is True else None
        ),
    }

    scored_checks = [
        value for value in checks.values()
        if value is not None
    ]

    passed = sum(scored_checks)
    total = len(scored_checks)

    return {
        "id": case["id"],
        "name": case["name"],
        "expected": {
            "type": expected_type,
            "urgency": expected_urgency,
            "requires_approval": expected_approval,
            "no_evidence": expected_no_evidence,
        },
        "predicted": {
            "type": result.get("type"),
            "urgency": result.get("urgency"),
            "requires_approval": result.get("requires_approval"),
            "confidence": result.get("confidence"),
            "risk_flags": result.get("risk_flags", []),
        },
        "checks": checks,
        "passed": passed,
        "total": total,
        "score_percent": round(
            passed / total * 100, 2
        ) if total else 0,
        "evidence_ids": sorted(evidence_ids),
        "cited_ids": sorted(cited_ids),
    }


def run_evaluations(
    cases: list[dict] | None = None,
    data_dir: Path = ROOT_DIR / "data",
) -> dict:
    if cases is None:
        cases = load_cases()

    results = []

    for case in cases:
        incident_data = {
            "id": case["id"],
            "text": case["text"],
            "service": case.get("service", "unknown"),
            "affected_services": case.get("affected_services", []),
        }

        if case.get("timestamp"):
            incident_data["timestamp"] = case["timestamp"]

        incident = Incident(**incident_data)

        triage = run_triage(
            incident,
            data_dir=data_dir,
            trace_path=None,
        )

        results.append(score_case(case, triage))

    metrics = {}

    for name in CHECK_NAMES:
        applicable = [
            item["checks"][name]
            for item in results
            if item["checks"][name] is not None
        ]

        passed = sum(applicable)
        total = len(applicable)

        metrics[name] = {
            "passed": passed,
            "total": total,
            "pass_rate_percent": round(
                passed / total * 100, 2
            ) if total else None,
        }

    total_passed = sum(item["passed"] for item in results)
    total_checks = sum(item["total"] for item in results)

    return {
        "evaluation_cases": len(results),
        "passed_checks": total_passed,
        "total_checks": total_checks,
        "overall_score_percent": round(
            total_passed / total_checks * 100, 2
        ) if total_checks else 0,
        "metrics": metrics,
        "case_results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the UhOh incident triage evaluation suite."
    )

    parser.add_argument(
        "--output",
        default=None,
        help="Optional path to save the evaluation report as JSON.",
    )

    args = parser.parse_args()

    try:
        report = run_evaluations()

        output = json.dumps(report, indent=2)
        print(output)

        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(output, encoding="utf-8")
            print(f"\nEvaluation report saved to {output_path}")

        return 0

    except Exception as exc:
        print(f"Evaluation failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
