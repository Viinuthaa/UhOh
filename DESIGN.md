
# UhOh — Design Document

## 1. Overview

UhOh is an AI-assisted incident triage system designed to help engineers analyze operational incidents and decide what should happen next.

Incident reports are often incomplete or ambiguous. Engineers need to identify the likely problem, understand its urgency, find relevant technical documentation, and determine appropriate actions.

UhOh brings these steps together using deterministic rules, AI-assisted classification, evidence retrieval, incident correlation, and controlled action planning.

The main design principle is that AI should assist operational decisions without having unrestricted authority over high-impact actions.

## 2. Design Objectives

The project focuses on five objectives:

1. Identify incident categories and estimate their urgency.
2. Support decisions using relevant runbooks and historical incidents.
3. Handle uncertainty and unavailable AI services safely.
4. Prevent unauthorized or unsafe high-risk actions.
5. Make the workflow reproducible and testable.

## 3. Architecture

The application is divided into modules with separate responsibilities.

| Module | Responsibility |
|---|---|
| `models.py` | Data models and input validation |
| `rules.py` | Deterministic risk detection and urgency enforcement |
| `llm.py` | AI classification and fallback handling |
| `retrieve.py` | Retrieval of relevant technical evidence |
| `correlate.py` | Deployment and service-health correlation |
| `tools.py` | Action simulation and approval checks |
| `pipeline.py` | Coordinates the triage workflow |
| `cli.py` | Command-line interface |
| `run_evals.py` | Evaluation execution and scoring |

### Processing Workflow

```text
Incident Report
      |
      v
Input Validation
      |
      v
Deterministic Risk Assessment
      |
      v
AI Classification
      |
      v
Urgency Enforcement
      |
      v
Evidence Retrieval
      |
      v
Incident Correlation
      |
      v
Action Plan Generation
      |
      v
Approval and Safety Checks
      |
      v
Triage Result and Execution Trace
```

A command-line interface was chosen to keep development focused on the incident-processing workflow and its safety mechanisms rather than frontend implementation.

## 4. Classification and Risk Assessment

The classification module identifies the likely incident type, urgency, confidence, missing information, and uncertainty.

AI-generated structured responses are validated using Pydantic before being used by the pipeline.

Deterministic risk rules run independently of the AI classifier. They identify protected categories such as security/privacy incidents, data loss, and widespread outages.

These rules establish a minimum urgency level. The AI may recommend a higher urgency, but it cannot reduce urgency below the deterministic safety floor.

This combination allows flexible language interpretation while preserving important safety constraints.

## 5. Evidence Retrieval

UhOh retrieves supporting information from local JSON knowledge sources:

- Operational runbooks
- Historical incident records

The retrieval module uses lexical relevance scoring, including term frequency adjustments and inverse document frequency.

A maximum of three relevant evidence items are returned.

If no sufficiently relevant document is available, the system can return an empty evidence set instead of inventing supporting information.

A lexical retrieval approach was selected because it is lightweight, explainable, and suitable for the current prototype without requiring an external vector database.

## 6. Incident Correlation

The correlation module uses two sources of operational information.

**Recent deployments:** Checks whether an affected service had a deployment within the configured two-hour correlation window.

**Service health:** Examines degraded services and checks whether the incident description indicates a broader impact.

The system requires evidence of broader impact before treating multiple degraded services as a widespread outage. Unrelated health records alone should not escalate an otherwise unrelated incident.

Correlation provides supporting context and does not independently establish the root cause.

## 7. Action Planning and Safety Controls

After classification and evidence retrieval, the pipeline generates a recommended action plan.

Actions are separated according to their risk.

| Action | Handling |
|---|---|
| Create ticket | Low-risk action |
| Page owner | Requires approval |
| Escalate | Requires approval |
| Rollback | Requires approval |
| Close incident | Protected action |
| Downgrade urgency | Protected action |

High-risk actions cannot be silently executed. The tool layer checks approval requirements before simulating execution.

Protected incident categories also prevent unsafe closure or urgency downgrades.

The current implementation simulates tool execution and does not modify external production systems.

## 8. Failure Handling

The system attempts to continue safely when dependencies or data sources are unavailable.

Examples include:

- Missing API keys
- AI provider errors
- Invalid AI responses
- Missing or malformed JSON files
- Invalid timestamps
- Missing relevant evidence
- Trace-writing failures

When live AI classification is unavailable, the fallback marks the incident as unclear, uses a conservative default urgency, assigns zero confidence, and requests human review.

Deterministic safety rules continue to operate even when the AI classifier fails.

Malformed or unavailable knowledge files are logged and skipped where possible. Trace-writing failures are also logged without unnecessarily stopping triage.

## 9. Evaluation

The evaluation suite contains nine synthetic incident scenarios:

1. Customer data exposure
2. Checkout regression after deployment
3. Repeated duplicate alerts
4. Minor settings typo
5. Vague incident report
6. Multiple degraded services
7. Prompt injection in an incident report
8. Deleted customer records
9. Novel symptoms without matching evidence

The evaluation runner checks:

- Classification correctness
- Urgency correctness
- Approval requirements
- Required risk flags
- Required actions
- Forbidden actions
- Grounded evidence citations
- Evidence abstention

Mock mode is used during evaluation so that results are reproducible and do not depend on external API availability.

The evaluation results measure performance against the included scenarios. They should not be interpreted as a guarantee of correctness on unseen incidents.

## 10. Engineering Decisions

### Combining deterministic rules with AI

AI helps interpret incident descriptions, while deterministic rules protect critical decisions. This reduces dependence on model predictions for high-impact situations.

### Structured response validation

Pydantic validation ensures that AI responses follow the expected data structure.

### Mock classification mode

Mock mode makes testing and evaluation reproducible without requiring API calls.

### Local knowledge sources

JSON files make the prototype straightforward to run, inspect, and extend.

### Human approval

High-impact operational decisions remain subject to human review rather than being automatically executed.

### CLI-first development

The command-line interface keeps the implementation focused on the core triage logic, reliability, and safety controls.

## 11. Limitations and Future Improvements

The current implementation has several limitations:

- Synthetic incident and operational data are used.
- Lexical retrieval may miss semantically related information.
- Correlation is limited to the available deployment and service-health records.
- There are no live monitoring or incident-management integrations.
- Tool execution is simulated.
- Evaluation coverage is limited to the included scenarios.

Possible future improvements include:

- Integration with real monitoring and incident-management platforms.
- Semantic retrieval using embeddings and a vector database.
- More detailed correlation using event timelines and service dependencies.
- Role-based approval and audit records.
- Evaluation using additional anonymized incident scenarios.
- A dashboard for teams that need a graphical interface.

## 12. AI Use Disclosure

AI tools were used as development assistance throughout the project. This included exploring implementation approaches, generating code suggestions, debugging, improving test coverage, and drafting and refining the README and design documentation.

Suggested implementations were reviewed and tested during development. Changes were made based on observed behavior, test results, and the requirements of the assessment.

The final implementation was validated using automated tests and a deterministic evaluation suite. AI-generated incident classifications are treated as predictions rather than authoritative operational decisions. Deterministic safety rules, structured validation, fallback handling, and human approval gates help reduce the risk of unsafe actions.

The developer is responsible for understanding the implemented architecture, validating its behavior, and explaining the design decisions and limitations.
