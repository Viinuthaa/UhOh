# UhOh — AI Incident Triage Assistant

UhOh is an AI-assisted incident triage system that classifies incoming incidents, assesses risk, retrieves relevant evidence, correlates service health signals, and recommends safe next steps.

Its core principle is simple: **AI assists with decisions, while high-impact actions remain under human control.**

## Features

- **Incident classification:** Identifies security, data loss, outages, regressions, duplicates, and low-severity incidents.
- **Risk assessment:** Uses deterministic rules to protect critical incidents from unsafe urgency downgrades.
- **Evidence retrieval:** Finds relevant historical incidents and runbooks to ground recommendations.
- **Incident correlation:** Connects related incidents, deployments, and service degradation.
- **Action planning:** Generates context-aware remediation steps.
- **Controlled tool execution:** Simulates safe actions while requiring approval for high-risk operations.
- **Structured tracing:** Records pipeline stages and tool outcomes in JSONL format.

## Architecture

```text
Incident Input
      |
      v
Risk Assessment
      |
      v
AI Classification
      |
      v
Evidence Retrieval
      |
      v
Incident Correlation
      |
      v
Action Planning
      |
      v
Safety / Approval Gate
      |
      +-------------------+
      |                   |
      v                   v
Safe simulated       Human approval
execution            required
      |                   |
      +---------+---------+
                |
                v
          Triage Results
```

## Safety Model

| Action | Behaviour |
|---|---|
| `create_ticket` | Safe simulated execution |
| `page_owner` | Approval required |
| `escalate` | Approval required |
| `rollback` | Approval required |
| `close_incident` | Approval required; may be blocked |
| `downgrade_urgency` | Approval required; may be blocked |

Security incidents, data loss, and widespread outages receive deterministic safeguards.

**Note:** Tool execution is simulated locally. No real tickets are created or production systems modified.

## Project Structure

```text
uhoh/
├── app/          # Triage pipeline, models, rules, retrieval and tools
├── data/         # Incident, runbook and service-health data
├── evals/        # Evaluation cases and runner
├── tests/        # Automated tests
├── DESIGN.md     # Detailed design documentation
└── requirements.txt
```

## Setup and Usage

```powershell
git clone https://github.com/Viinuthaa/UhOh.git
cd UhOh

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt

$env:LLM_MODE = "mock"

python -m app.cli `
  --id INC-DEMO-001 `
  --text "Unauthorized access exposed customer information in checkout." `
  --service checkout `
  --affected-services checkout,payment
```

Mock mode supports deterministic local testing. Live LLM mode requires the appropriate API configuration.

## Testing and Evaluation

Run the automated tests:

```powershell
python -m pytest -q
```

Run the evaluation suite:

```powershell
python -m evals.run_evals
```

### Latest Validation

| Metric | Result |
|---|---:|
| Automated tests | 75 passed |
| Evaluation scenarios | 9 |
| Evaluation checks | 57/57 passed |
| Evaluation score | 100% |

The evaluation suite checks classification, urgency, approval decisions, risk flags, action safety, evidence grounding, and abstention when evidence is insufficient.

## Design Considerations

- Deterministic safety rules take priority over LLM predictions.
- Recommendations are grounded in retrieved evidence.
- High-impact actions require human approval.
- Uncertain incidents are handled without inventing evidence.
- Pipeline decisions and tool outcomes are traceable.

## Limitations

This is a working prototype. Tool integrations are simulated, the evaluation dataset is limited, and production use would require authentication, monitoring, audit controls, and real service integrations.

---

**UhOh** demonstrates a safety-aware AI incident triage workflow combining LLM classification, deterministic rules, evidence retrieval, controlled tool execution, and evaluation-driven verification.