
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.models import Incident


logger = logging.getLogger(__name__)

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
    try:
        with path.open("r", encoding="utf-8") as file:
            records = json.load(file)

    except FileNotFoundError:
        logger.warning("Correlation data file is missing: %s", path)
        return []
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        logger.warning(
            "Could not read correlation data file %s: %s",
            path,
            exc,
        )
        return []

    if not isinstance(records, list):
        logger.warning(
            "Skipping %s: expected a JSON list at the root.",
            path.name,
        )
        return []

    valid_records = []

    for index, record in enumerate(records):
        if isinstance(record, dict):
            valid_records.append(record)
        else:
            logger.warning(
                "Skipping invalid record %s in %s: expected an object.",
                index,
                path.name,
            )

    return valid_records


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
            logger.warning(
                "Skipping deployment with invalid timestamp: %s",
                deployment.get("id", "unknown"),
            )
            continue

        if window_start <= deployment_time <= now:
            deployment_id = deployment.get("id", "unknown")
            version = deployment.get("version", "unknown")
            description = deployment.get("description", "")

            related_deployments.append({
                "id": (
                    deployment_id
                    if isinstance(deployment_id, str)
                    else "unknown"
                ),
                "service": service,
                "version": (
                    version if isinstance(version, str) else "unknown"
                ),
                "timestamp": deployment_time.isoformat(),
                "description": (
                    description if isinstance(description, str) else ""
                ),
                "possible_correlation": (
                    "A deployment occurred within the previous two hours. "
                    "This is a possible correlation, not proof of causation."
                ),
            })

    degraded_services = {}

    for record in health_records:
        service = record.get("service")
        status = record.get("status")

        if not isinstance(service, str) or not service.strip():
            continue

        if not isinstance(status, str) or status.lower() != "degraded":
            continue

        timestamp = record.get("timestamp")

        if timestamp is not None:
            if not isinstance(timestamp, str):
                continue

            try:
                health_time = parse_timestamp(timestamp)
            except (ValueError, TypeError):
                logger.warning(
                    "Skipping health record with invalid timestamp for %s.",
                    service,
                )
                continue

            if health_time < window_start or health_time > now:
                continue

        details = record.get("details", "")

        degraded_services[service.lower()] = {
            "service": service,
            "status": "degraded",
            "details": details if isinstance(details, str) else "",
        }

    degraded_list = list(degraded_services.values())

    has_widespread_health_degradation = len(degraded_list) >= 3
    incident_indicates_widespread_impact = (
        _incident_indicates_widespread_impact(incident)
    )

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
