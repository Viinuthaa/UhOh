# UhOh — AI Incident Triage Assistant
**One-Page Design Note**

## Problem and Product Framing
Operational incident reports are often incomplete, ambiguous, or urgent. Engineers must classify incidents, assess severity, find relevant evidence, and decide what action is safe. UhOh is a CLI-first decision-support assistant that brings these steps into one reproducible workflow.

## Architecture and Workflow
1. Validate the incident input.
2. Apply deterministic risk rules.
3. Use AI-assisted classification with structured response validation.
4. Enforce deterministic urgency floors.
5. Retrieve relevant runbooks and historical incidents.
6. Correlate recent deployments and service-health information.
7. Generate an evidence-linked action plan.
8. Execute permitted low-risk mock actions and gate high-risk actions behind approval.
9. Return the triage result and write a JSONL execution trace.

## Key Engineering Decisions
- **Rules plus AI:** AI interprets incident descriptions; deterministic rules protect security, data-loss, and widespread-outage decisions.
- **Grounded retrieval:** Lexical retrieval selects relevant local evidence. Plans can cite only retrieved evidence; the system can abstain when no useful evidence is found.
- **Controlled actions:** The pipeline invokes a simulated tool executor. Low-risk ticket creation can execute; sensitive actions require approval. No external production system is modified.
- **Failure handling:** If live AI classification fails, a conservative fallback is used while deterministic safety rules remain active.
- **Reproducibility:** Mock mode, JSON fixtures, automated tests, and a deterministic evaluation runner make behavior repeatable.

## Evaluation
The evaluation pack contains nine synthetic scenarios, including data exposure, regression, duplicate alerts, vague reports, widespread degradation, prompt injection, data loss, and unfamiliar symptoms. It checks classification, urgency, approval, risk flags, required and forbidden actions, grounded citations, and evidence abstention. The current run passed **57 of 57 checks across 9 cases**. This result applies only to the included evaluation scenarios.

## Limitations and Next Steps
The prototype uses synthetic data, lexical retrieval, and a CLI. It is not connected to live monitoring, ticketing, paging, or deployment platforms. Tool execution is simulated. Further work could add anonymized real-world evaluations, role-based approval, richer event correlation, semantic retrieval, and carefully controlled integrations.

## AI Use Disclosure
AI tools assisted with implementation exploration, code suggestions, debugging, test development, and documentation. Suggested changes were reviewed and tested. The developer remains responsible for understanding the implementation, validating its behavior, and explaining its design decisions and limitations.