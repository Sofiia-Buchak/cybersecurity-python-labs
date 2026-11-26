# ruff: noqa: TRY004
"""Validation and CVSS v3.1 analysis for NVD CVE responses."""

import math
from typing import Any

VARIANT_RULES: dict[int, dict[str, Any]] = {
    3: {
        "threshold": 7.0,
        "field": "privilegesRequired",
        "expected": "NONE",
    },
}

ALLOWED_FIELD_VALUES: dict[str, set[str]] = {
    "privilegesRequired": {"NONE", "LOW", "HIGH"},
}

def _validate_optional_nonempty_str(container: dict[str, Any], key: str) -> str | None:
    """Return a non-empty string if key is present, None if absent, or raise ValueError."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Field '{key}' must be a non-empty string.")
    return value


def _extract_english_description(cve: dict[str, Any]) -> str | None:
    """Validate optional descriptions list and return the first non-empty English value."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise ValueError("Field 'descriptions' must be a list.")

    english_desc: str | None = None
    for item in descriptions:
        if not isinstance(item, dict):
            raise ValueError("Each item in 'descriptions' must be an object.")
        lang = item.get("lang")
        value = item.get("value")
        if not isinstance(lang, str) or not isinstance(value, str):
            raise ValueError("Description 'lang' and 'value' must be strings.")
        if english_desc is None and lang == "en" and value.strip():
            english_desc = value
    return english_desc


def _select_v31_metric(cve: dict[str, Any]) -> dict[str, Any] | None:
    """Validate metrics.cvssMetricV31 and pick the first Primary entry, or the first entry."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise ValueError("Field 'metrics' must be an object.")

    if "cvssMetricV31" not in metrics:
        return None
    v31_list = metrics["cvssMetricV31"]
    if not isinstance(v31_list, list):
        raise ValueError("Field 'cvssMetricV31' must be a list.")
    if not v31_list:
        return None

    for item in v31_list:
        if not isinstance(item, dict):
            raise ValueError("Each item in 'cvssMetricV31' must be an object.")

    for item in v31_list:
        if item.get("type") == "Primary":
            return item
    return v31_list[0]


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Validate an NVD API payload and extract an internal CVE record."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")

    vulnerabilities = payload.get("vulnerabilities")
    if not isinstance(vulnerabilities, list) or len(vulnerabilities) > 1:
        raise ValueError("Field 'vulnerabilities' must be a list of 0 or 1 item.")
    if not vulnerabilities:
        return None

    entry = vulnerabilities[0]
    if not isinstance(entry, dict) or not isinstance(entry.get("cve"), dict):
        raise ValueError("Vulnerability entry must contain a 'cve' object.")
    cve = entry["cve"]

    if cve.get("id") != cve_id:
        raise ValueError("CVE ID in response does not match the requested ID.")

    vuln_status = _validate_optional_nonempty_str(cve, "vulnStatus")
    description = _extract_english_description(cve)

    record: dict[str, Any] = {
        "description": description,
        "vuln_status": vuln_status,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "cvss_data": None,
    }

    if vuln_status is None or vuln_status == "Rejected":
        return record

    selected = _select_v31_metric(cve)
    if selected is None:
        return record

    cvss_data = selected.get("cvssData")
    if not isinstance(cvss_data, dict):
        raise ValueError("Selected CVSS v3.1 metric must contain a 'cvssData' object.")

    base_score = cvss_data.get("baseScore")
    if (
        isinstance(base_score, bool)
        or not isinstance(base_score, (int, float))
        or not math.isfinite(base_score)
        or not (0.0 <= base_score <= 10.0)
    ):
        raise ValueError("Field 'baseScore' must be a finite number between 0 and 10.")

    version = _validate_optional_nonempty_str(cvss_data, "version")
    if version is not None and version != "3.1":
        raise ValueError("CVSS version must be '3.1'.")

    vector = _validate_optional_nonempty_str(cvss_data, "vectorString")
    source = _validate_optional_nonempty_str(selected, "source")

    record["cvss_version"] = version
    record["score"] = float(base_score)
    record["score_source"] = source
    record["vector"] = vector
    record["cvss_data"] = dict(cvss_data)
    return record

def build_report(
    record: dict[str, Any] | None,
    cve_id: str,
    variant: int,
) -> dict[str, Any]:
    """Apply the variant CVSS v3.1 rule to an extracted record and build the report dict."""
    if isinstance(variant, bool) or not isinstance(variant, int) or variant not in VARIANT_RULES:
        raise ValueError(f"Unsupported variant number: {variant}.")

    rule = dict(VARIANT_RULES[variant])
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": rule,
        "observed": None,
        "decision": "not_found",
    }

    if record is None:
        return report

    vuln_status = record.get("vuln_status")
    report["description"] = record.get("description")
    report["vuln_status"] = vuln_status

    if vuln_status == "Rejected":
        report["decision"] = "rejected"
        return report

    if vuln_status is None:
        report["decision"] = "insufficient_data"
        return report

    score = record.get("score")
    cvss_data = record.get("cvss_data")
    if score is None or cvss_data is None:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = record.get("cvss_version")
    report["score"] = score
    report["score_source"] = record.get("score_source")
    report["vector"] = record.get("vector")

    field_name: str = rule["field"]
    if field_name not in cvss_data:
        report["decision"] = "insufficient_data"
        return report

    observed = cvss_data[field_name]
    allowed_values = ALLOWED_FIELD_VALUES[field_name]
    if not isinstance(observed, str) or observed not in allowed_values:
        raise ValueError(f"Invalid value for '{field_name}': {observed!r}.")

    report["observed"] = observed
    if score >= rule["threshold"] and observed == rule["expected"]:
        report["decision"] = "review"
    else:
        report["decision"] = "other"

    return report