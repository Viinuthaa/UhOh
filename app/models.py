
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class IncidentType(str, Enum):
    SECURITY_PRIVACY = "security_privacy"
    REGRESSION = "regression"
    OUTAGE = "outage"
    DUPLICATE = "duplicate"
    LOW_SEV = "low_sev"
    DATA_LOSS = "data_loss"
    UNCLEAR = "unclear"


class Urgency(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class RiskLevel(str, Enum):
    LOW = "low"
    HIGH = "high"


class Incident(BaseModel):
    id: str = Field(min_length=1)
    source: str = "manual"
    text: str = Field(min_length=1)
    reporter: str = "unknown"
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    service: str = "unknown"
    affected_services: list[str] = Field(default_factory=list)

    @field_validator("id", "text", "source", "reporter", "service")
    @classmethod
    def strip_required_strings(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty or whitespace.")
        return value

    @field_validator("affected_services")
    @classmethod
    def clean_affected_services(cls, values: list[str]) -> list[str]:
        cleaned = []

        for value in values:
            if not isinstance(value, str):
                raise ValueError("Affected service names must be strings.")

            value = value.strip()

            if value and value.lower() != "unknown":
                cleaned.append(value)

        return list(dict.fromkeys(cleaned))


class RiskAssessment(BaseModel):
    risk_flags: list[str] = Field(default_factory=list)
    floor_urgency: Urgency | None = None
    block_close: bool = False
    block_downgrade: bool = False


class Evidence(BaseModel):
    doc_id: str
    snippet: str
    source_type: str


class PlanStep(BaseModel):
    action: str
    reason: str
    risk: RiskLevel
    evidence_ids: list[str] = Field(default_factory=list)


class ToolResult(BaseModel):
    action_id: str
    action: str
    status: str
    message: str


class TriageResult(BaseModel):
    incident_id: str
    type: IncidentType
    urgency: Urgency
    confidence: float = Field(ge=0, le=1)
    risk_flags: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)
    uncertainty: str = ""
    plan: list[PlanStep] = Field(default_factory=list)
    requires_approval: bool = False
    tool_results: list[ToolResult] = Field(default_factory=list)


class TraceEvent(BaseModel):
    step: str
    input_summary: str
    output: dict
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
