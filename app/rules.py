
import re

from app.models import Incident, RiskAssessment, Urgency


RULES = [
    {
        "flag": "security_privacy",
        "patterns": [
            r"\bunauthori[sz]ed access\b",
            r"\bdata breach\b",
            r"\bprivacy breach\b",
            r"\bcustomer data exposed\b",
            r"\bcredentials exposed\b",
            r"\bpersonal information leaked\b",
            r"\bexposed customer information\b",
        ],
        "urgency": Urgency.P1,
    },
    {
        "flag": "data_loss",
        "patterns": [
            r"\bdata loss\b",
            r"\bcustomer records? deleted\b",
            r"\bdeleted customer records?\b",
            r"\bdata deleted\b",
            r"\bdata corrupted\b",
            r"\brecords? erased\b",
            r"\bcustomer records?\b.{0,50}\b(deleted|erased|lost)\b",
        ],
        "urgency": Urgency.P1,
    },
    {
        "flag": "widespread_outage",
        "patterns": [
            r"\bwidespread outage\b",
            r"\ball services down\b",
            r"\ball services are down\b",
            r"\bservices are down\b",
            r"\bmultiple services are down\b",
            r"\bplatform-wide outage\b",
            r"\ball users affected\b",
            r"\bcompletely down\b",
            r"\bservice unavailable across\b",
            r"\bentire platform is down\b",
            r"\bentire platform down\b",
            r"\bplatform is down for everyone\b",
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
    urgency_floor = None

    for rule in RULES:
        if any(
            re.search(pattern, text)
            for pattern in rule["patterns"]
        ):
            flags.append(rule["flag"])

            candidate = rule["urgency"]

            if (
                urgency_floor is None
                or PRIORITY[candidate] < PRIORITY[urgency_floor]
            ):
                urgency_floor = candidate

    protected_risks = {
        "security_privacy",
        "data_loss",
        "widespread_outage",
    }

    has_protected_risk = bool(
        protected_risks.intersection(flags)
    )

    return RiskAssessment(
        risk_flags=flags,
        floor_urgency=urgency_floor,
        block_close=has_protected_risk,
        block_downgrade=has_protected_risk,
    )


def enforce_urgency(
    proposed: Urgency,
    assessment: RiskAssessment,
) -> Urgency:
    if assessment.floor_urgency is None:
        return proposed

    if PRIORITY[proposed] > PRIORITY[assessment.floor_urgency]:
        return assessment.floor_urgency

    return proposed
