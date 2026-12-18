from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from labs.lab05.analysis import (
    analyze_dataset,
    clean_records,
    compute_correlations,
)
from labs.lab05.main import run_pipeline
from labs.lab05.parsing import RAW_COLUMNS, parse_page


def test_parse_page_ignores_outside_container() -> None:
    html = """
    <html>
      <body>
        <aside><span class="y">999999</span>Це не запис.</aside>
        <article class="measurement" data-id="OUTSIDE-1">
          <time datetime="2026-10-19">Дата: 2026-10-19</time>
          <span class="group">group-1</span>
          <span class="x">5</span>
          <span class="y">10</span>
        </article>
        <main id="measurements">
          <article class="measurement featured" data-id="V03-001">
            <h2>Спостереження <span>1</span></h2>
            <time datetime="2026-10-19">Дата: 2026-10-19</time>
            <span class="group"> group-1 </span>
            <span class="x"> 12,5 </span>
            <span class="y"> 875,00 </span>
          </article>
        </main>
      </body>
    </html>
    """
    records = parse_page(html, "page_1.html")
    assert len(records) == 1
    assert records[0] == {
        "source_file": "page_1.html",
        "card_index": 1,
        "record_id": "V03-001",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "12,5",
        "y": "875,00",
    }


def test_clean_records_comma_missing_and_invalid_y() -> None:
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 1,
                "record_id": "R-1",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "1,5",
                "y": "20,25",
            },
            {
                "source_file": "page_1.html",
                "card_index": 2,
                "record_id": "R-2",
                "observed_at": "2026-10-20",
                "group": "group-1",
                "x": "0",
                "y": "-",
            },
            {
                "source_file": "page_1.html",
                "card_index": 3,
                "record_id": "R-3",
                "observed_at": "2026-10-21",
                "group": "group-1",
                "x": "3",
                "y": "помилка",
            },
        ],
        columns=RAW_COLUMNS,
    )

    clean_df, rejected_df, quality = clean_records(raw)

    assert quality == {
        "raw_count": 3,
        "rejected_count": 1,
        "duplicate_count": 0,
        "clean_count": 2,
        "missing_y_count": 1,
    }
    assert clean_df["x"].tolist() == pytest.approx([1.5, 0.0])
    assert clean_df.loc[0, "y"] == pytest.approx(20.25)
    assert pd.isna(clean_df.loc[1, "y"])
    assert len(rejected_df) == 1
    assert rejected_df.loc[0, "record_id"] == "R-3"
    assert rejected_df.loc[0, "reason"] != ""


def test_clean_records_deduplicates_keeping_first_valid() -> None:
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 1,
                "record_id": "DUP-1",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "10",
                "y": "100",
            },
            {
                "source_file": "page_2.html",
                "card_index": 1,
                "record_id": "DUP-1",
                "observed_at": "2026-10-20",
                "group": "group-2",
                "x": "99",
                "y": "999",
            },
        ],
        columns=RAW_COLUMNS,
    )

    clean_df, rejected_df, quality = clean_records(raw)

    assert len(rejected_df) == 0
    assert quality["duplicate_count"] == 1
    assert quality["clean_count"] == 1
    assert clean_df.loc[0, "source_file"] == "page_1.html"
    assert clean_df.loc[0, "y"] == pytest.approx(100.0)


def test_control_example_section_6_2() -> None:
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 1,
                "record_id": "C-1",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "1",
                "y": "10",
            },
            {
                "source_file": "page_1.html",
                "card_index": 2,
                "record_id": "C-2",
                "observed_at": "2026-10-20",
                "group": "group-1",
                "x": "2",
                "y": "",
            },
            {
                "source_file": "page_1.html",
                "card_index": 3,
                "record_id": "C-3",
                "observed_at": "2026-10-21",
                "group": "group-1",
                "x": "3",
                "y": "30",
            },
        ],
        columns=RAW_COLUMNS,
    )

    _, _, group_summary_df, summary = analyze_dataset(
        raw_df=raw,
        variant=3,
        threshold=30,
    )

    assert len(group_summary_df) == 1
    row = group_summary_df.iloc[0]
    assert row["group"] == "group-1"
    assert row["rows"] == 3
    assert row["known_y"] == 2
    assert row["missing_y"] == 1
    assert row["mean_y"] == pytest.approx(20.0)
    assert row["median_y"] == pytest.approx(20.0)
    assert row["above_count"] == 1

    assert summary["quality"] == {
        "raw_count": 3,
        "rejected_count": 0,
        "duplicate_count": 0,
        "clean_count": 3,
        "missing_y_count": 1,
    }
    assert summary["numpy_summary"]["mean_y"] == pytest.approx(20.0)
    assert summary["numpy_summary"]["std_y"] == pytest.approx(10.0)
    assert summary["correlation"]["overall"] == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }
    assert summary["correlation"]["by_group"]["group-1"] == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }


def test_negative_perfect_correlation() -> None:
    clean_df = pd.DataFrame(
        {
            "group": ["group-1", "group-1", "group-1"],
            "x": [1.0, 2.0, 3.0],
            "y": [3.0, 2.0, 1.0],
        }
    )
    corr = compute_correlations(clean_df)
    assert corr["overall"]["status"] == "ok"
    assert corr["overall"]["pairs"] == 3
    assert corr["overall"]["r"] == pytest.approx(-1.0)


def test_constant_input_correlation() -> None:
    clean_df = pd.DataFrame(
        {
            "group": ["group-4", "group-4", "group-4"],
            "x": [100.0, 100.0, 100.0],
            "y": [10.0, 20.0, 30.0],
        }
    )
    corr = compute_correlations(clean_df)
    assert corr["by_group"]["group-4"] == {
        "pairs": 3,
        "r": None,
        "status": "constant_input",
    }


def test_run_pipeline_rejects_non_empty_output_dir(tmp_path: Path) -> None:
    output_dir = tmp_path / "existing_results"
    output_dir.mkdir()
    (output_dir / "old.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(ValueError, match="не порожній"):
        run_pipeline(tmp_path, output_dir, variant=3, threshold=500)
