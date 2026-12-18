
import json
import logging
import math
import re
from pathlib import Path

from app.models import Evidence, Incident


logger = logging.getLogger(__name__)

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by",
    "for", "from", "has", "have", "in", "is", "it", "of",
    "on", "or", "that", "the", "this", "to", "was", "were",
    "what", "when", "where", "which", "with", "our", "we",
    "i", "my", "me", "after", "before", "there", "their",
    "they", "them", "can", "could", "would", "should",
    "also", "only", "not", "no", "all", "some",
    "very", "more", "most", "other", "same", "one",
    "error", "errors", "failure", "failures", "failed",
    "failing", "broken", "issue", "issues", "problem",
    "problems", "incident", "incidents", "report",
    "reports", "something", "working", "users", "user",
    "service", "services", "specific", "identified",
    "unknown", "minor", "appears", "appear",
}

SYNONYMS = {
    "outage": "down",
    "unavailable": "down",
    "slow": "latency",
    "slowness": "latency",
    "deleted": "delete",
    "deletion": "delete",
    "removed": "delete",
    "exposed": "exposure",
    "leaked": "exposure",
    "breach": "exposure",
    "payments": "payment",
    "records": "record",
    "customers": "customer",
    "credentials": "credential",
    "deployments": "deployment",
    "deployed": "deployment",
    "notifications": "notification",
    "repeated": "repeat",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    tokens = []

    for word in words:
        word = SYNONYMS.get(word, word)

        if word in STOP_WORDS:
            continue

        if len(word) > 1:
            tokens.append(word)

    return tokens


def load_documents(data_dir: Path | str = DEFAULT_DATA_DIR) -> list[dict]:
    data_dir = Path(data_dir)
    documents = []

    sources = [
        ("runbooks.json", "runbook"),
        ("past_incidents.json", "past_incident"),
    ]

    for filename, source_type in sources:
        file_path = data_dir / filename

        try:
            with file_path.open("r", encoding="utf-8") as file:
                records = json.load(file)

        except FileNotFoundError:
            logger.warning("Knowledge-base file is missing: %s", file_path)
            continue
        except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
            logger.warning(
                "Could not read knowledge-base file %s: %s",
                file_path,
                exc,
            )
            continue

        if not isinstance(records, list):
            logger.warning(
                "Skipping %s: expected a JSON list at the root.",
                filename,
            )
            continue

        for index, record in enumerate(records):
            if not isinstance(record, dict):
                logger.warning(
                    "Skipping invalid record %s in %s: expected an object.",
                    index,
                    filename,
                )
                continue

            doc_id = record.get("id")
            content = record.get("content")

            if not isinstance(doc_id, str) or not doc_id.strip():
                logger.warning(
                    "Skipping record %s in %s: missing a valid ID.",
                    index,
                    filename,
                )
                continue

            if not isinstance(content, str) or not content.strip():
                logger.warning(
                    "Skipping record %s in %s: missing valid content.",
                    index,
                    filename,
                )
                continue

            title = record.get("title", "")
            service = record.get("service", "")

            documents.append({
                "id": doc_id.strip(),
                "title": title.strip() if isinstance(title, str) else "",
                "service": (
                    service.strip() if isinstance(service, str) else ""
                ),
                "content": content.strip(),
                "source_type": source_type,
            })

    return documents


def retrieve_evidence(
    incident: Incident,
    data_dir: Path | str = DEFAULT_DATA_DIR,
    top_k: int = 3,
    min_score: float = 0.30,
) -> list[Evidence]:

    if top_k <= 0:
        return []

    query_parts = [incident.text]

    if incident.service.strip().lower() not in {"", "unknown"}:
        query_parts.append(incident.service)

    query_parts.extend(incident.affected_services)

    query_tokens = set(tokenize(" ".join(query_parts)))

    if not query_tokens:
        return []

    documents = load_documents(data_dir)

    if not documents:
        return []

    tokenized_documents = []

    for document in documents:
        searchable_text = " ".join([
            document["title"],
            document["service"],
            document["content"],
        ])

        tokenized_documents.append(set(tokenize(searchable_text)))

    document_count = len(documents)
    document_frequency = {}

    for tokens in tokenized_documents:
        for token in tokens:
            document_frequency[token] = (
                document_frequency.get(token, 0) + 1
            )

    known_query_tokens = query_tokens.intersection(document_frequency)

    if len(known_query_tokens) < 2:
        return []

    idf = {
        token: math.log(
            1 + document_count / document_frequency[token]
        )
        for token in known_query_tokens
    }

    maximum_score = sum(idf.values())

    if maximum_score <= 0:
        return []

    scored_documents = []

    for document, tokens in zip(documents, tokenized_documents):
        matched_tokens = known_query_tokens.intersection(tokens)

        if len(matched_tokens) < 2:
            continue

        score = sum(idf[token] for token in matched_tokens)
        normalized_score = score / maximum_score

        if normalized_score < min_score:
            continue

        scored_documents.append((normalized_score, document))

    scored_documents.sort(
        key=lambda item: (
            -item[0],
            0 if item[1]["source_type"] == "runbook" else 1,
            item[1]["id"],
        )
    )

    return [
        Evidence(
            doc_id=document["id"],
            snippet=document["content"],
            source_type=document["source_type"],
        )
        for _, document in scored_documents[:top_k]
    ]
