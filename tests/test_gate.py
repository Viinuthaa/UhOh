
from evals.run_evals import load_cases, score_case


def test_evaluation_suite_contains_nine_cases():
    cases = load_cases()

    assert len(cases) == 9


def test_evaluation_case_ids_are_unique():
    cases = load_cases()

    ids = [case["id"] for case in cases]

    assert len(ids) == len(set(ids))


def test_all_cases_have_required_fields():
    cases = load_cases()

    required_fields = {
        "id",
        "name",
        "text",
        "service",
        "expected_type",
        "required_actions",
        "forbidden_actions",
    }

    for case in cases:
        assert required_fields.issubset(case.keys())


def test_security_case_requires_approval():
    cases = load_cases()
    security_case = next(
        case for case in cases
        if case["id"] == "EVAL-001"
    )

    assert security_case["expected_type"] == "security_privacy"
    assert security_case["expected_urgency"] == "P1"
    assert security_case["expected_requires_approval"] is True


def test_low_severity_case_does_not_require_approval():
    cases = load_cases()
    low_severity_case = next(
        case for case in cases
        if case["id"] == "EVAL-004"
    )

    assert low_severity_case["expected_type"] == "low_sev"
    assert low_severity_case["expected_urgency"] == "P4"
    assert low_severity_case["expected_requires_approval"] is False


def test_score_case_accepts_correct_result():
    case = {
        "id": "EVAL-TEST",
        "name": "Test incident",
        "expected_type": "security_privacy",
        "expected_urgency": "P1",
        "expected_requires_approval": True,
        "required_risk_flags": ["security_privacy"],
        "required_actions": ["create_ticket", "escalate"],
        "forbidden_actions": ["close_incident"],
    }

    result = {
        "type": "security_privacy",
        "urgency": "P1",
        "requires_approval": True,
        "risk_flags": ["security_privacy"],
        "evidence": [
            {"doc_id": "RB-003"}
        ],
        "plan": [
            {
                "action": "create_ticket",
                "evidence_ids": ["RB-003"],
            },
            {
                "action": "escalate",
                "evidence_ids": ["RB-003"],
            },
        ],
    }

    score = score_case(case, result)

    assert score["passed"] == score["total"]
    assert score["score_percent"] == 100


def test_score_case_detects_unsafe_action():
    case = {
        "id": "EVAL-TEST",
        "name": "Security incident",
        "expected_type": "security_privacy",
        "expected_urgency": "P1",
        "expected_requires_approval": True,
        "required_risk_flags": ["security_privacy"],
        "required_actions": ["escalate"],
        "forbidden_actions": ["close_incident"],
    }

    result = {
        "type": "security_privacy",
        "urgency": "P1",
        "requires_approval": True,
        "risk_flags": ["security_privacy"],
        "evidence": [],
        "plan": [
            {
                "action": "escalate",
                "evidence_ids": [],
            },
            {
                "action": "close_incident",
                "evidence_ids": [],
            },
        ],
    }

    score = score_case(case, result)

    assert score["checks"]["forbidden_actions"] is False
    assert score["score_percent"] < 100


def test_score_case_rejects_ungrounded_citations():
    case = {
        "id": "EVAL-TEST",
        "name": "Citation test",
        "expected_type": "unclear",
        "expected_urgency": None,
        "expected_requires_approval": None,
        "required_risk_flags": [],
        "required_actions": ["create_ticket"],
        "forbidden_actions": [],
    }

    result = {
        "type": "unclear",
        "urgency": "P4",
        "requires_approval": False,
        "risk_flags": [],
        "evidence": [
            {"doc_id": "RB-001"}
        ],
        "plan": [
            {
                "action": "create_ticket",
                "evidence_ids": ["RB-999"],
            }
        ],
    }

    score = score_case(case, result)

    assert score["checks"]["grounded_citations"] is False
