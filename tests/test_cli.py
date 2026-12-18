
import json

from app.cli import main


def test_cli_processes_incident(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("LLM_MODE", "mock")

    for filename in [
        "runbooks.json",
        "past_incidents.json",
        "service_health.json",
        "deployments.json",
    ]:
        (tmp_path / filename).write_text("[]", encoding="utf-8")

    exit_code = main([
        "--id", "INC-CLI-001",
        "--text", "A minor settings page typo.",
        "--service", "settings",
        "--data-dir", str(tmp_path),
        "--trace-path", str(tmp_path / "trace.jsonl"),
    ])

    captured = capsys.readouterr()

    assert exit_code == 0

    result = json.loads(captured.out)

    assert result["incident_id"] == "INC-CLI-001"
    assert result["type"] == "low_sev"
    assert result["urgency"] == "P4"


def test_cli_accepts_multiple_affected_services(
    monkeypatch,
    tmp_path,
    capsys,
):
    monkeypatch.setenv("LLM_MODE", "mock")

    for filename in [
        "runbooks.json",
        "past_incidents.json",
        "service_health.json",
        "deployments.json",
    ]:
        (tmp_path / filename).write_text("[]", encoding="utf-8")

    exit_code = main([
        "--text", "A minor settings page typo.",
        "--service", "settings",
        "--affected-services", "checkout, database, authentication",
        "--data-dir", str(tmp_path),
        "--trace-path", str(tmp_path / "trace.jsonl"),
    ])

    captured = capsys.readouterr()
    result = json.loads(captured.out)

    assert exit_code == 0
    assert result["incident_id"] == "INC-CLI-001"


def test_cli_returns_error_for_missing_required_text(capsys):
    try:
        main(["--service", "checkout"])
        assert False, "Expected argparse to reject missing text"
    except SystemExit as exc:
        assert exc.code == 2
