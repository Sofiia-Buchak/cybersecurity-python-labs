"""Unit tests for NVD payload validation and Variant 3 analysis."""

import copy
from typing import Any

import pytest

from labs.lab04 import analysis

CVE_ID = "CVE-2099-10001"
VARIANT = 3


@pytest.fixture
def sample_payload() -> dict[str, Any]:
    """Return a fresh synthetic NVD payload for each test."""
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
                        {"lang": "en", "value": "Synthetic vulnerability for testing."}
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


@pytest.mark.parametrize(
    ("score", "expected_decision"),
    [
        (6.9, "other"),
        (7.0, "review"),
        (7.1, "review"),
    ],
)
def test_threshold_boundaries_with_matching_privileges(
    sample_payload: dict[str, Any],
    score: float,
    expected_decision: str,
) -> None:
    """Check scores below, equal to, and above 7.0 when privilegesRequired is NONE."""
    payload = copy.deepcopy(sample_payload)
    payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"][
        "baseScore"
    ] = score

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == expected_decision
    assert report["score"] == score
    assert report["observed"] == "NONE"


@pytest.mark.parametrize("privileges", ["LOW", "HIGH"])
def test_high_score_with_non_matching_privileges_is_other(
    sample_payload: dict[str, Any],
    privileges: str,
) -> None:
    """High score with LOW or HIGH privilegesRequired should return 'other'."""
    payload = copy.deepcopy(sample_payload)
    payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"][
        "privilegesRequired"
    ] = privileges

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "other"
    assert report["observed"] == privileges


def test_not_found_when_vulnerabilities_empty() -> None:
    """Empty vulnerabilities list should produce 'not_found' with null data fields."""
    payload = {"vulnerabilities": []}

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert record is None
    assert report["decision"] == "not_found"
    assert report["score"] is None
    assert report["observed"] is None
    assert report["vuln_status"] is None
    assert report["rule"] == {
        "threshold": 7.0,
        "field": "privilegesRequired",
        "expected": "NONE",
    }


def test_rejected_status_ignores_high_score(sample_payload: dict[str, Any]) -> None:
    """Rejected CVE must return 'rejected' without analyzing CVSS scores."""
    payload = copy.deepcopy(sample_payload)
    payload["vulnerabilities"][0]["cve"]["vulnStatus"] = "Rejected"

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_cvss_metric_gives_insufficient_data(sample_payload: dict[str, Any]) -> None:
    """Missing cvssMetricV31 for an Analyzed CVE should return 'insufficient_data'."""
    payload = copy.deepcopy(sample_payload)
    del payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"]

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "insufficient_data"
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_variant_field_gives_insufficient_data(sample_payload: dict[str, Any]) -> None:
    """Missing privilegesRequired field should return 'insufficient_data'."""
    payload = copy.deepcopy(sample_payload)
    del payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"][
        "privilegesRequired"
    ]

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8
    assert report["observed"] is None


@pytest.mark.parametrize("bad_value", [None, 123, "ADMIN", ""])
def test_invalid_privileges_value_raises_value_error(
    sample_payload: dict[str, Any],
    bad_value: Any,
) -> None:
    """Present but invalid privilegesRequired value must raise ValueError."""
    payload = copy.deepcopy(sample_payload)
    payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"][
        "privilegesRequired"
    ] = bad_value

    record = analysis.extract_record(payload, CVE_ID)
    with pytest.raises(ValueError):
        analysis.build_report(record, CVE_ID, VARIANT)


@pytest.mark.parametrize("bad_score", [True, "9.8", -0.1, 10.1, float("nan")])
def test_invalid_base_score_raises_value_error(
    sample_payload: dict[str, Any],
    bad_score: Any,
) -> None:
    """Non-numeric, boolean, NaN, or out-of-range baseScore must raise ValueError."""
    payload = copy.deepcopy(sample_payload)
    payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"][
        "baseScore"
    ] = bad_score

    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE_ID)


def test_primary_metric_has_priority_over_preceding_secondary(
    sample_payload: dict[str, Any],
) -> None:
    """First Primary metric must be chosen even if a Secondary metric comes first."""
    payload = copy.deepcopy(sample_payload)
    secondary = {
        "source": "secondary@example.invalid",
        "type": "Secondary",
        "cvssData": {
            "version": "3.1",
            "vectorString": "CVSS:3.1/AV:L/AC:H/PR:H/UI:R/S:U/C:L/I:N/A:N",
            "privilegesRequired": "HIGH",
            "baseScore": 4.0,
        },
    }
    primary = payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]
    payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [secondary, primary]

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["score"] == 9.8
    assert report["score_source"] == "nvd@nist.gov"
    assert report["observed"] == "NONE"
    assert report["decision"] == "review"


def test_first_metric_selected_when_no_primary(sample_payload: dict[str, Any]) -> None:
    """When no Primary metric exists, the first metric in the list must be selected."""
    payload = copy.deepcopy(sample_payload)
    first_secondary = {
        "source": "first@example.invalid",
        "type": "Secondary",
        "cvssData": {
            "version": "3.1",
            "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N",
            "privilegesRequired": "NONE",
            "baseScore": 7.5,
        },
    }
    second_secondary = {
        "source": "second@example.invalid",
        "type": "Secondary",
        "cvssData": {
            "version": "3.1",
            "vectorString": "CVSS:3.1/AV:L/AC:H/PR:H/UI:R/S:U/C:L/I:N/A:N",
            "privilegesRequired": "HIGH",
            "baseScore": 3.0,
        },
    }
    payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        first_secondary,
        second_secondary,
    ]

    record = analysis.extract_record(payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["score"] == 7.5
    assert report["score_source"] == "first@example.invalid"
    assert report["decision"] == "review"