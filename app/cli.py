
import argparse
import json
import sys

from app.models import Incident
from app.pipeline import run_triage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="UhOh - AI Incident Triage Assistant"
    )

    parser.add_argument(
        "--id",
        default="INC-CLI-001",
        help="Incident identifier.",
    )

    parser.add_argument(
        "--text",
        required=True,
        help="Description of the incident.",
    )

    parser.add_argument(
        "--service",
        default="unknown",
        help="Primary affected service.",
    )

    parser.add_argument(
        "--affected-services",
        default="",
        help="Comma-separated list of affected services.",
    )

    parser.add_argument(
        "--data-dir",
        default=None,
        help="Optional path to the incident data directory.",
    )

    parser.add_argument(
        "--trace-path",
        default=None,
        help="Optional path for JSONL execution traces.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    affected_services = [
        service.strip()
        for service in args.affected_services.split(",")
        if service.strip()
    ]

    try:
        incident = Incident(
            id=args.id,
            text=args.text,
            service=args.service,
            affected_services=affected_services,
        )

        options = {}

        if args.data_dir:
            options["data_dir"] = args.data_dir

        if args.trace_path:
            options["trace_path"] = args.trace_path

        result = run_triage(incident, **options)

        print(
            json.dumps(
                result.model_dump(mode="json"),
                indent=2,
            )
        )

        return 0

    except Exception as exc:
        print(
            f"UhOh could not complete triage: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
