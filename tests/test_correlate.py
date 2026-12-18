
import json
from datetime import datetime, timezone

from app.models import Incident
from app.correlate import correlate_incident


FIXED_NOW = datetime(
    2026, 12, 18, 21, 0,
    tzinfo=timezone.utc,
)


def create_correlation_data(tmp_path):
    deployments = [
        {
            "id": "DEP-001",
            "service": "checkout",
            "version": "2.4.1",
            "timestamp": "2026-12-18T20:00:00+00:00",
            "description": "Updated payment processing",
        },
        {
            "id": "DEP-OLD",
            "service": "checkout",
            "version": "2.3.0",
            "timestamp": "2026-12-18T18:00:00+00:00",
            "description": "Older deployment",
        },
        {
            "id": "DEP-OTHER",
            "service": "settings",
            "version": "1.2.0",
            "timestamp": "2026-12-18T20:30:00+00:00",
            "description": "Settings update",
        },
    ]

    health = [
        {
            "service": "checkout",
            "status": "degraded",
            "details": "Payment errors",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
        {
            "service": "database",
            "status": "degraded",
            "details": "High latency",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
        {
            "service": "authentication",
            "status": "degraded",
            "details": "Authentication timeouts",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
        {
            "service": "settings",
            "status": "healthy",
            "details": "Operating normally",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
    ]

    (tmp_path / "deployments.json").write_text(
        json.dumps(deployments),
        encoding="utf-8",
    )

    (tmp_path / "service_health.json").write_text(
        json.dumps(health),
        encoding="utf-8",
    )


def test_detects_recent_deployment(tmp_path):
    create_correlation_data(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert len(result["related_deployments"]) == 1
    assert result["related_deployments"][0]["id"] == "DEP-001"


def test_ignores_old_and_unrelated_deployments(tmp_path):
    create_correlation_data(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Checkout errors",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    deployment_ids = [
        deployment["id"]
        for deployment in result["related_deployments"]
    ]

    assert "DEP-OLD" not in deployment_ids
    assert "DEP-OTHER" not in deployment_ids


def test_detects_widespread_degradation(tmp_path):
    create_correlation_data(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Multiple services are failing",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert len(result["degraded_services"]) == 3
    assert result["widespread_degradation"] is True
    assert "widespread_degradation" in result["correlation_flags"]


def test_does_not_flag_fewer_than_three_degraded_services(tmp_path):
    create_correlation_data(tmp_path)

    health = [
        {
            "service": "checkout",
            "status": "degraded",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
        {
            "service": "database",
            "status": "healthy",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
    ]

    (tmp_path / "service_health.json").write_text(
        json.dumps(health),
        encoding="utf-8",
    )

    incident = Incident(
        id="INC-TEST",
        text="Checkout issue",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert result["widespread_degradation"] is False


def test_no_correlation_when_data_is_empty(tmp_path):
    (tmp_path / "deployments.json").write_text("[]", encoding="utf-8")
    (tmp_path / "service_health.json").write_text("[]", encoding="utf-8")

    incident = Incident(
        id="INC-TEST",
        text="Unknown issue",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert result["related_deployments"] == []
    assert result["degraded_services"] == []
    assert result["correlation_flags"] == []


def test_rejects_naive_current_time(tmp_path):
    incident = Incident(
        id="INC-TEST",
        text="Checkout issue",
        service="checkout",
    )

    naive_time = datetime(2026, 12, 18, 21, 0)

    try:
        correlate_incident(
            incident,
            data_dir=tmp_path,
            now=naive_time,
        )
        assert False, "Expected a timezone validation error"
    except ValueError as error:
        assert "timezone" in str(error)


def test_unrelated_health_degradation_does_not_escalate_settings_typo(
    tmp_path,
):
    create_correlation_data(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Settings page has a minor typo",
        service="settings",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert len(result["degraded_services"]) == 3
    assert result["widespread_degradation"] is False
    assert "widespread_degradation" not in result["correlation_flags"]


def test_unrelated_health_degradation_does_not_escalate_security_incident(
    tmp_path,
):
    create_correlation_data(tmp_path)

    incident = Incident(
        id="INC-TEST",
        text="Unauthorized access exposed customer information",
        service="authentication",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert result["widespread_degradation"] is False

def test_malformed_deployment_json_does_not_crash(tmp_path):
    (tmp_path / "deployments.json").write_text(
        "{invalid json",
        encoding="utf-8",
    )
    (tmp_path / "service_health.json").write_text(
        "[]",
        encoding="utf-8",
    )

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert result["related_deployments"] == []
    assert result["degraded_services"] == []
    assert result["widespread_degradation"] is False


def test_wrong_json_root_type_does_not_crash_correlation(tmp_path):
    (tmp_path / "deployments.json").write_text(
        '{"id": "DEP-001"}',
        encoding="utf-8",
    )
    (tmp_path / "service_health.json").write_text(
        "[]",
        encoding="utf-8",
    )

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert result["related_deployments"] == []
    assert result["degraded_services"] == []


def test_skips_invalid_correlation_records_and_keeps_valid_ones(
    tmp_path,
):
    deployments = [
        None,
        {"id": "DEP-BAD", "service": "checkout"},
        {
            "id": "DEP-VALID",
            "service": "checkout",
            "version": "2.4.1",
            "timestamp": "2026-12-18T20:00:00+00:00",
            "description": "Updated payment processing",
        },
    ]

    health = [
        None,
        {"service": 123, "status": "degraded"},
        {
            "service": "checkout",
            "status": "degraded",
            "details": "Payment errors",
            "timestamp": "2026-12-18T20:30:00+00:00",
        },
    ]

    (tmp_path / "deployments.json").write_text(
        json.dumps(deployments),
        encoding="utf-8",
    )
    (tmp_path / "service_health.json").write_text(
        json.dumps(health),
        encoding="utf-8",
    )

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert len(result["related_deployments"]) == 1
    assert result["related_deployments"][0]["id"] == "DEP-VALID"
    assert len(result["degraded_services"]) == 1
    assert result["degraded_services"][0]["service"] == "checkout"


def test_invalid_deployment_timestamp_is_skipped(tmp_path):
    deployments = [
        {
            "id": "DEP-BAD",
            "service": "checkout",
            "version": "2.4.1",
            "timestamp": "not-a-valid-timestamp",
            "description": "Invalid timestamp deployment",
        }
    ]

    (tmp_path / "deployments.json").write_text(
        json.dumps(deployments),
        encoding="utf-8",
    )
    (tmp_path / "service_health.json").write_text(
        "[]",
        encoding="utf-8",
    )

    incident = Incident(
        id="INC-TEST",
        text="Checkout payment errors",
        service="checkout",
    )

    result = correlate_incident(
        incident,
        data_dir=tmp_path,
        now=FIXED_NOW,
    )

    assert result["related_deployments"] == []
