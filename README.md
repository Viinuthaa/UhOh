
# UhOh — AI Incident Triage Assistant

UhOh is a Python-based AI incident triage assistant that helps analyze operational incident reports, identify their severity, retrieve relevant technical evidence, and recommend appropriate next steps.

The project combines AI-assisted classification with deterministic safety rules so that important operational decisions are not left entirely to an AI model.

**Repository:** https://github.com/Viinuthaa/UhOh

## Features

- **Incident classification:** Identifies security/privacy incidents, regressions, outages, duplicate alerts, low-severity issues, data loss, and unclear reports.
- **Urgency assessment:** Assigns incident priorities from P1 to P4.
- **Deterministic safety rules:** Enforces minimum urgency levels for protected incident categories.
- **Evidence retrieval:** Finds relevant runbooks and historical incidents using lexical relevance scoring.
- **Incident correlation:** Checks recent deployments and service-health information for possible relationships.
- **Action planning:** Generates recommended next steps with references to supporting evidence.
- **Approval controls:** Requires human approval for high-risk actions.
- **Failure handling:** Uses a conservative fallback when live AI classification is unavailable.
- **Execution tracing:** Records pipeline events in JSONL format.
- **Evaluation suite:** Checks classification, urgency, approval decisions, evidence grounding, and unsafe actions.

## How It Works

The incident passes through the following stages:

1. Incident input and validation.
2. Deterministic risk assessment.
3. AI-assisted incident classification.
4. Urgency floor enforcement.
5. Retrieval of relevant runbooks and historical incidents.
6. Correlation with deployments and service health.
7. Recommended action-plan generation.
8. Human approval checks for high-risk actions.
9. Execution tracing and result generation.

## Project Structure

```text
uhoh/
├── app/
│   ├── models.py
│   ├── rules.py
│   ├── llm.py
│   ├── retrieve.py
│   ├── correlate.py
│   ├── tools.py
│   ├── pipeline.py
│   └── cli.py
├── data/
│   ├── runbooks.json
│   ├── past_incidents.json
│   ├── service_health.json
│   └── deployments.json
├── evals/
│   ├── cases.json
│   └── run_evals.py
├── tests/
├── traces/
├── requirements.txt
├── README.md
└── DESIGN.md
```

## Requirements

- Python 3.11 or later
- pip
- OpenAI API key for live AI classification (optional)

## Setup

Clone the repository:

```bash
git clone https://github.com/Viinuthaa/UhOh.git
cd UhOh
```

Create a virtual environment:

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

## Running the Application

### Mock Mode

Mock mode provides deterministic classification without requiring an API key.

```powershell
$env:LLM_MODE = "mock"

python -m app.cli --text "Checkout failures increased after the latest deployment." --service checkout
```

### Live AI Mode

For live classification using the OpenAI API:

```powershell
$env:LLM_MODE = "live"
$env:OPENAI_API_KEY = "your-api-key"

python -m app.cli --text "Customers are reporting repeated payment failures." --service checkout
```

Never commit API keys or secrets to the repository.

If live classification fails, the application uses a conservative fallback and requests human review. Deterministic safety rules remain active.

### Additional CLI Options

View available options:

```powershell
python -m app.cli --help
```

Supported arguments:

| Argument | Description |
|---|---|
| `--id` | Incident identifier |
| `--text` | Incident description (required) |
| `--service` | Primary affected service |
| `--affected-services` | Comma-separated affected services |
| `--data-dir` | Optional incident data directory |
| `--trace-path` | Optional JSONL trace output path |

Example:

```powershell
python -m app.cli `
  --id INC-101 `
  --text "Checkout and payment services are failing after deployment." `
  --service checkout `
  --affected-services checkout,payment,database `
  --trace-path traces/demo.jsonl
```

## Running Tests

Run the complete automated test suite:

```powershell
python -m pytest -v
```

The tests cover input validation, risk rules, classification, retrieval, correlation, fallback behavior, action approval, and pipeline execution.

## Running Evaluations

Run the evaluation suite:

```powershell
python -m evals.run_evals
```

To save the results as a JSON report:

```powershell
python -m evals.run_evals --output evals/report.json
```

The evaluation runner uses mock mode to keep results reproducible and independent of API availability.

The evaluation suite contains nine incident scenarios and checks:

- Classification correctness
- Urgency correctness
- Approval requirements
- Required risk flags and actions
- Forbidden actions
- Grounded evidence citations
- Evidence abstention when relevant information is unavailable

## Safety Considerations

UhOh is designed as an incident decision-support system, not an autonomous production incident-management platform.

- Deterministic rules take precedence over AI predictions for protected risks.
- AI cannot lower urgency below the deterministic safety floor.
- High-risk actions require human approval.
- Protected incidents cannot be casually closed or downgraded.
- Action-plan citations must refer to retrieved evidence.
- Unavailable AI responses trigger conservative fallback behavior.
- Tool execution is simulated; no real production systems are modified.

## Limitations

- The included incident records and operational data are synthetic.
- Retrieval uses lexical scoring rather than a vector database.
- Correlation is limited to the available deployment and service-health records.
- The system is not connected to live monitoring, ticketing, or deployment platforms.
- Tool actions are simulated rather than executed against real services.
- The evaluation suite covers selected scenarios and does not guarantee correctness for every unseen incident.

## Documentation

See [DESIGN.md](DESIGN.md) for architecture, engineering decisions, safety controls, evaluation strategy, limitations, and AI-use disclosure.
