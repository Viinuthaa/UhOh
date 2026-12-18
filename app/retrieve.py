
import json
import math
import re
from pathlib import Path

from app.models import Evidence, Incident


DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by",
    "for", "from", "has", "have", "in", "is", "it", "of",
    "on", "or", "that", "the", "this", "to", "was", "were",
    "what", "when", "where", "which", "with", "our", "we",
    "i", "my", "me", "after", "before", "there", "their",
    "they", "them", "can", "could", "would", "should",

    # Generic incident words are weak retrieval signals.
    "error", "errors", "failure", "failures", "failed",
    "failing", "broken", "issue", "issues", "problem",
    "problems", "incident", "incidents",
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

        if not file_path.exists():
            continue

        with file_path.open("r", encoding="utf-8") as file:
            records = json.load(file)

        if not isinstance(records, list):
            raise ValueError(f"{filename} must contain a JSON list")

        for record in records:
            if not isinstance(record, dict):
                continue

            doc_id = record.get("id")
            content = record.get("content")

            if not isinstance(doc_id, str) or not isinstance(content, str):
                continue

            documents.append({
                "id": doc_id,
                "title": str(record.get("title", "")),
                "service": str(record.get("service", "")),
                "content": content,
                "source_type": source_type,
            })

    return documents


def retrieve_evidence(
    incident: Incident,
    data_dir: Path | str = DEFAULT_DATA_DIR,
    top_k: int = 3,
    min_score: float = 0.25,
) -> list[Evidence]:

    if top_k <= 0:
        return []

    query_text = " ".join([
        incident.text,
        incident.service,
        " ".join(incident.affected_services),
    ])

    query_tokens = set(tokenize(query_text))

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

    if not known_query_tokens:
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

        if not matched_tokens:
            continue

        score = sum(idf[token] for token in matched_tokens)
        normalized_score = score / maximum_score

        if normalized_score < min_score:
            continue

        scored_documents.append((normalized_score, document))

    # Prefer operational runbooks over historical examples.
    # Relevance is still checked before a document is included.
    scored_documents.sort(
        key=lambda item: (
            0 if item[1]["source_type"] == "runbook" else 1,
            -item[0],
            item[1]["id"],
        )
    )

    return [
        Evidence(
            doc_id=document["id"],
            snippet=document["content"].strip(),
            source_type=document["source_type"],
        )
        for _, document in scored_documents[:top_k]
    ]
