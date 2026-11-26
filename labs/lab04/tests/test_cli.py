"""CLI tests for local --input mode and file/JSON error handling."""

import json
from pathlib import Path
from typing import Any

import pytest

from labs.lab04 import main as cli

CVE_ID = "CVE-2099-10001"


def _make_sample_payload() -> dict[str, Any]:
    """Return a valid synthetic NVD payload for CLI testing."""
    return {
        "resultsPerPage": 1,
        "startIndex": 0,
        "totalResults": 1,
        "vulnerabilities": [
            {
                "cve": {
                    "id": CVE_ID,
                    "vulnStatus": "Analyzed",
                    "descriptions": [
                        {"lang": "en", "value": "Synthetic vulnerability for CLI testing."}
                    ],
                    "metrics": {
                        "cvssMetricV31": [
                            {
                                "source": "nvd@nist.gov",
                                "type": "Primary",
                                "cvssData": {
                                    "version": "3.1",
                                    "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
                                    "privilegesRequired": "NONE",
                                    "baseScore": 9.8,
                                },
                            }
                        ]
                    },
                }
            }
        ],
    }


def test_cli_local_input_success(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Valid local JSON file should print a JSON report to stdout and exit with 0."""
    input_file = tmp_path / "sample.json"
    input_file.write_text(json.dumps(_make_sample_payload()), encoding="utf-8")

    exit_code = cli.main(["--cve", CVE_ID, "--input", str(input_file)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    report = json.loads(captured.out)
    assert report["cve_id"] == CVE_ID
    assert report["variant"] == 3
    assert report["decision"] == "review"


def test_cli_missing_input_file_returns_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Non-existent --input file should print an error to stderr and exit with 1."""
    missing_file = tmp_path / "does_not_exist.json"

    exit_code = cli.main(["--cve", CVE_ID, "--input", str(missing_file)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() != ""


def test_cli_invalid_json_file_returns_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Broken JSON in --input file should print an error to stderr and exit with 1."""
    bad_file = tmp_path / "broken.json"
    bad_file.write_text("{not valid json", encoding="utf-8")

    exit_code = cli.main(["--cve", CVE_ID, "--input", str(bad_file)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() != ""