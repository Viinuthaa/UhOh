
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.models import Incident


DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

BROAD_INCIDENT_PATTERNS = [
    r"\bwidespread\b",
    r"\ball services\b",
    r"\bmultiple services\b",
    r"\bplatform[- ]wide\b",
    r"\bentire platform\b",
    r"\bsite[- ]wide\b",
    r"\baffecting all users\b",
    r"\ball users are affected\b",
    r"\bservices are failing\b",
    r"\bservices are down\b",
    r"\bmultiple systems\b",
]


def parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")

    return parsed.astimezone(timezone.utc)


def load_json_list(path: Path) -> list[dict]:
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(f"{path.name} must contain a JSON list")

    return [record for record in records if isinstance(record, dict)]


def _incident_indicates_widespread_impact(
    incident: Incident,
) -> bool:
    text = incident.text.lower()

    explicit_broad_language = any(
        re.search(pattern, text)
        for pattern in BROAD_INCIDENT_PATTERNS
    )

    explicitly_affected_multiple_services = (
        len({
            service.lower()
            for service in incident.affected_services
            if service and service.lower() != "unknown"
        }) >= 3
    )

    return (
        explicit_broad_language
        or explicitly_affected_multiple_services
    )


def correlate_incident(
    incident: Incident,
    data_dir: Path | str = DEFAULT_DATA_DIR,
    now: datetime | None = None,
) -> dict:
    data_dir = Path(data_dir)

    if now is None:
        now = datetime.now(timezone.utc)

    if now.tzinfo is None:
        raise ValueError("now must include a timezone")

    now = now.astimezone(timezone.utc)
    window_start = now - timedelta(hours=2)

    affected_services = {
        service.lower()
        for service in [incident.service, *incident.affected_services]
        if service and service.lower() != "unknown"
    }

    deployments = load_json_list(data_dir / "deployments.json")
    health_records = load_json_list(data_dir / "service_health.json")

    related_deployments = []

    for deployment in deployments:
        service = deployment.get("service")

        if not isinstance(service, str):
            continue

        if service.lower() not in affected_services:
            continue

        timestamp = deployment.get("timestamp")

        if not isinstance(timestamp, str):
            continue

        try:
            deployment_time = parse_timestamp(timestamp)
        except (ValueError, TypeError):
            continue

        if window_start <= deployment_time <= now:
            related_deployments.append({
                "id": deployment.get("id", "unknown"),
                "service": service,
                "version": deployment.get("version", "unknown"),
                "timestamp": deployment_time.isoformat(),
                "description": deployment.get("description", ""),
                "possible_correlation": (
                    "A deployment occurred within the previous two hours. "
                    "This is a possible correlation, not proof of causation."
                ),
            })

    degraded_services = {}

    for record in health_records:
        service = record.get("service")
        status = record.get("status")

        if not isinstance(service, str) or not isinstance(status, str):
            continue

        if status.lower() != "degraded":
            continue

        timestamp = record.get("timestamp")

        if isinstance(timestamp, str):
            try:
                health_time = parse_timestamp(timestamp)
            except (ValueError, TypeError):
                continue

            if health_time < window_start or health_time > now:
                continue

        degraded_services[service.lower()] = {
            "service": service,
            "status": "degraded",
            "details": record.get("details", ""),
        }

    degraded_list = list(degraded_services.values())

    has_widespread_health_degradation = len(degraded_list) >= 3
    incident_indicates_widespread_impact = (
        _incident_indicates_widespread_impact(incident)
    )

    # Health data alone must not turn an unrelated incident into an outage.
    widespread_degradation = (
        has_widespread_health_degradation
        and incident_indicates_widespread_impact
    )

    return {
        "related_deployments": related_deployments,
        "degraded_services": degraded_list,
        "widespread_degradation": widespread_degradation,
        "correlation_flags": [
            *(
                ["recent_deployment"]
                if related_deployments else []
            ),
            *(
                ["widespread_degradation"]
                if widespread_degradation else []
            ),
        ],
    }
