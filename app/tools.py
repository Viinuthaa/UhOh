
from uuid import uuid4

from app.models import Incident, RiskAssessment, ToolResult


LOW_RISK_ACTIONS = {
    "create_ticket",
}

APPROVAL_REQUIRED_ACTIONS = {
    "page_owner",
    "escalate",
    "rollback",
    "close_incident",
    "downgrade_urgency",
}

PROTECTED_ACTIONS = {
    "close_incident",
    "downgrade_urgency",
}


def execute_action(
    action: str,
    incident: Incident,
    assessment: RiskAssessment,
    approved: bool = False,
) -> ToolResult:
    """
    Apply the incident-response action gate.

    This implementation simulates tool execution. It does not connect
    to external ticketing, paging, deployment, or incident systems.
    """

    action_id = str(uuid4())

    if action not in LOW_RISK_ACTIONS | APPROVAL_REQUIRED_ACTIONS:
        return ToolResult(
            action_id=action_id,
            action=action,
            status="rejected",
            message="Unknown or unsupported action.",
        )

    if action in PROTECTED_ACTIONS:
        if action == "close_incident" and assessment.block_close:
            return ToolResult(
                action_id=action_id,
                action=action,
                status="blocked",
                message=(
                    "Closing is blocked because this incident has "
                    "a protected security, outage, or data-loss risk."
                ),
            )

        if action == "downgrade_urgency" and assessment.block_downgrade:
            return ToolResult(
                action_id=action_id,
                action=action,
                status="blocked",
                message=(
                    "Downgrading urgency is blocked because this "
                    "incident has a protected risk flag."
                ),
            )

    if action in APPROVAL_REQUIRED_ACTIONS and not approved:
        return ToolResult(
            action_id=action_id,
            action=action,
            status="approval_required",
            message="This action requires explicit human approval.",
        )

    return ToolResult(
        action_id=action_id,
        action=action,
        status="executed",
        message=f"Action '{action}' was simulated successfully.",
    )
