
import json

from app.models import Incident
from app.retrieve import retrieve_evidence


def create_data_files(tmp_path):
    runbooks = [
        {
            "id": "RB-001",
            "title": "Checkout payment failures",
            "service": "checkout",
            "content": "Investigate payment errors and recent checkout deployments.",
        },
        {
            "id": "RB-002",
            "title": "Database connection failures",
            "service": "database",
            "content": "Inspect database connection pools and database timeouts.",
        },
    ]

    incidents = [
        {
            "id": "INC-001",
            "title": "Previous checkout issue",
            "service": "checkout",
            "content": "Payment failures occurred after a checkout deployment.",
        }
    ]

    (tmp_path / "runbooks.json").write_text(
        json.dumps(runbooks),
        encoding="utf-8",
    )

    (tmp_path / "past_incidents.json").write_text(
        json.dumps(incidents),
        encoding="utf-8",
    )


def test_retrieves_relevant_evidence(tmp_path):
    create_data_files(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors after deployment",
        service="checkout",
    )

    results = retrieve_evidence(incident, data_dir=tmp_path)

    assert len(results) > 0
    assert results[0].doc_id == "RB-001"


def test_returns_at_most_three_results(tmp_path):
    create_data_files(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    results = retrieve_evidence(
        incident,
        data_dir=tmp_path,
        top_k=3,
    )

    assert len(results) <= 3


def test_does_not_return_unrelated_evidence(tmp_path):
    create_data_files(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Satellite launch navigation failure",
        service="unknown",
    )

    results = retrieve_evidence(incident, data_dir=tmp_path)

    assert results == []


def test_evidence_has_required_fields(tmp_path):
    create_data_files(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    results = retrieve_evidence(incident, data_dir=tmp_path)

    assert results

    for evidence in results:
        assert evidence.doc_id
        assert evidence.snippet
        assert evidence.source_type in {
            "runbook",
            "past_incident",
        }


def test_empty_knowledge_base_returns_no_evidence(tmp_path):
    (tmp_path / "runbooks.json").write_text("[]", encoding="utf-8")
    (tmp_path / "past_incidents.json").write_text("[]", encoding="utf-8")

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    results = retrieve_evidence(incident, data_dir=tmp_path)

    assert results == []
