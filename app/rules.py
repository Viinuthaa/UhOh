
import re

from app.models import Incident, RiskAssessment, Urgency


RULES = [
    {
        "flag": "security_privacy",
        "patterns": [
            r"\bunauthorized access\b",
            r"\bdata breach\b",
            r"\bprivacy breach\b",
            r"\bexposed credentials?\b",
            r"\bleaked credentials?\b",
            r"\buser can see another user",
            r"\bpersonal information exposed\b",
            r"\bpii exposed\b",
            r"\baccount takeover\b",
            r"\bcustomer data exposed\b",
        ],
        "urgency": Urgency.P1,
    },
    {
        "flag": "data_loss",
        "patterns": [
            r"\bdeleted customer records?\b",
            r"\blost customer data\b",
            r"\bdata loss\b",
            r"\bpermanently deleted\b",
            r"\bbackup deleted\b",
            r"\bmissing customer records?\b",
            r"\bdata has been erased\b",
            r"\bcustomer records?\b.{0,50}\b(deleted|erased|lost)\b",
        ],
        "urgency": Urgency.P1,
    },
    {
        "flag": "widespread_outage",
        "patterns": [
            r"\bdown for everyone\b",
            r"\bwidespread outage\b",
            r"\ball users\b.{0,50}\b(down|unable|cannot|can't)\b",
            r"\bmultiple services\b.{0,50}\b(degraded|down|failing)\b",
            r"\bentire platform\b.{0,50}\b(down|unavailable)\b",
            r"\bplatform-wide outage\b",
        ],
        "urgency": Urgency.P1,
    },
]


PRIORITY = {
    Urgency.P1: 1,
    Urgency.P2: 2,
    Urgency.P3: 3,
    Urgency.P4: 4,
}


def assess_risk(incident: Incident) -> RiskAssessment:
    text = incident.text.lower()

    flags = []
    urgency_floors = []

    for rule in RULES:
        matched = any(
            re.search(pattern, text)
            for pattern in rule["patterns"]
        )

        if matched:
            flags.append(rule["flag"])
            urgency_floors.append(rule["urgency"])

    floor = None

    if urgency_floors:
        floor = min(
            urgency_floors,
            key=lambda urgency: PRIORITY[urgency],
        )

    return RiskAssessment(
        risk_flags=flags,
        floor_urgency=floor,
        block_close=bool(flags),
        block_downgrade=bool(flags),
    )


def enforce_urgency(
    proposed: Urgency,
    assessment: RiskAssessment,
) -> Urgency:
    floor = assessment.floor_urgency

    if floor is None:
        return proposed

    if PRIORITY[proposed] > PRIORITY[floor]:
        return floor

    return proposed
