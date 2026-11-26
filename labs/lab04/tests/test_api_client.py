"""Unit tests for the NVD API HTTP client."""

from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client

CVE_ID = "CVE-2099-10001"


def test_build_headers_without_api_key() -> None:
    """Without NVD_API_KEY, headers must not contain apiKey."""
    headers = api_client.build_headers()

    assert "apiKey" not in headers
    assert headers.get("Accept") == "application/json"


def test_build_headers_with_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """With NVD_API_KEY set, headers must include apiKey."""
    monkeypatch.setenv("NVD_API_KEY", "dummy-test-key")

    headers = api_client.build_headers()

    assert headers.get("apiKey") == "dummy-test-key"


def test_fetch_response_sends_expected_params_and_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fetch_response must pass cveId, timeout, and headers without apiKey."""
    expected_payload = {"vulnerabilities": []}
    mock_response = Mock(status_code=200)
    mock_response.json.return_value = expected_payload
    mock_get = Mock(return_value=mock_response)

    monkeypatch.setattr(api_client.requests, "get", mock_get)

    result = api_client.fetch_response(CVE_ID)

    assert result == expected_payload
    mock_get.assert_called_once()
    _, kwargs = mock_get.call_args
    assert kwargs["params"] == {"cveId": CVE_ID}
    assert kwargs["timeout"] == api_client.REQUEST_TIMEOUT
    assert "apiKey" not in kwargs["headers"]
    mock_response.raise_for_status.assert_called_once()


def test_fetch_response_passes_api_key_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fetch_response must forward NVD_API_KEY in request headers when set."""
    monkeypatch.setenv("NVD_API_KEY", "dummy-test-key")
    mock_response = Mock(status_code=200)
    mock_response.json.return_value = {"vulnerabilities": []}
    mock_get = Mock(return_value=mock_response)

    monkeypatch.setattr(api_client.requests, "get", mock_get)

    api_client.fetch_response(CVE_ID)

    _, kwargs = mock_get.call_args
    assert kwargs["headers"].get("apiKey") == "dummy-test-key"


def test_fetch_response_raises_on_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTTP error from raise_for_status must propagate to the caller."""
    mock_response = Mock(status_code=404)
    mock_response.raise_for_status.side_effect = requests.HTTPError("404 Not Found")
    mock_get = Mock(return_value=mock_response)

    monkeypatch.setattr(api_client.requests, "get", mock_get)

    with pytest.raises(requests.HTTPError):
        api_client.fetch_response(CVE_ID)


def test_fetch_response_raises_on_invalid_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invalid JSON body must raise JSONDecodeError."""
    mock_response = Mock(status_code=200)
    mock_response.json.side_effect = requests.exceptions.JSONDecodeError("bad json", "", 0)
    mock_get = Mock(return_value=mock_response)

    monkeypatch.setattr(api_client.requests, "get", mock_get)

    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response(CVE_ID)