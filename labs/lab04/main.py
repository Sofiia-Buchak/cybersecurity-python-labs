"""Command-line interface for the NVD CVE analyzer."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"^CVE-[0-9]{4}-[0-9]{4,}$")


def load_response(path: str | Path) -> Any:
    """Read and parse a local UTF-8 JSON file with an NVD response."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _is_valid_variant(variant: Any) -> bool:
    """Check that variant number is an integer between 1 and 15 (not bool)."""
    return isinstance(variant, int) and not isinstance(variant, bool) and 1 <= variant <= 15


def _build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Analyze an NVD CVE record using the variant CVSS v3.1 rule."
    )
    parser.add_argument(
        "--cve",
        required=True,
        help="CVE identifier in the format CVE-YYYY-NNNN.",
    )
    parser.add_argument(
        "--input",
        dest="input_path",
        default=None,
        help="Optional path to a local UTF-8 JSON file with an NVD response.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI utility and return an exit status code."""
    if not _is_valid_variant(VARIANT_NUMBER):
        print("Error: VARIANT_NUMBER must be an integer from 1 to 15.", file=sys.stderr)
        return 2

    parser = _build_parser()
    args = parser.parse_args(argv)

    cve_id: str = args.cve
    if not CVE_PATTERN.fullmatch(cve_id):
        print("Error: invalid --cve format. Expected CVE-YYYY-NNNN.", file=sys.stderr)
        return 2

    try:
        if args.input_path is not None:
            payload = load_response(args.input_path)
        else:
            payload = api_client.fetch_response(cve_id)
    except FileNotFoundError:
        print("Error: input file not found.", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError):
        print("Error: could not read the input file.", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, requests.exceptions.JSONDecodeError):
        print("Error: response is not valid JSON.", file=sys.stderr)
        return 1
    except requests.Timeout:
        print("Error: NVD API request timed out.", file=sys.stderr)
        return 1
    except requests.ConnectionError:
        print("Error: failed to connect to the NVD API.", file=sys.stderr)
        return 1
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        print(f"Error: NVD API returned HTTP status {status}.", file=sys.stderr)
        return 1
    except requests.RequestException:
        print("Error: network request to the NVD API failed.", file=sys.stderr)
        return 1

    try:
        record = analysis.extract_record(payload, cve_id)
        report = analysis.build_report(record, cve_id, VARIANT_NUMBER)
    except ValueError as exc:
        print(f"Error: invalid response data ({exc}).", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())