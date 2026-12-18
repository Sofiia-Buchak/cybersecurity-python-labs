from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from labs.lab05.analysis import analyze_dataset
from labs.lab05.parsing import RAW_COLUMNS, parse_page
from shared.student import VARIANT_NUMBER

EXPECTED_VARIANT = 3
THRESHOLD = 500
INPUT_FILENAMES = ("page_1.html", "page_2.html")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Парсинг HTML-сторінок і статистичний аналіз (ЛР №5)."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        required=True,
        help="Каталог із файлами page_1.html та page_2.html.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Новий або порожній каталог для збереження результатів.",
    )
    return parser


def _validate_variant(variant: int) -> None:
    if variant != EXPECTED_VARIANT:
        raise ValueError(
            f"Очікується варіант {EXPECTED_VARIANT}, "
            f"але в shared/student.py задано VARIANT_NUMBER={variant}."
        )


def _validate_output_dir(output_dir: Path) -> None:
    if not output_dir.exists():
        return
    if not output_dir.is_dir():
        raise ValueError(f"Шлях результатів '{output_dir}' існує і не є каталогом.")
    if any(output_dir.iterdir()):
        raise ValueError(
            f"Каталог результатів '{output_dir}' не порожній. "
            "Оберіть новий або порожній каталог, щоб не перезаписати файли."
        )


def _load_raw_dataframe(input_dir: Path) -> pd.DataFrame:
    if not input_dir.exists() or not input_dir.is_dir():
        raise FileNotFoundError(
            f"Каталог вхідних даних '{input_dir}' не знайдено або це не каталог."
        )

    all_records: list[dict[str, Any]] = []
    for filename in INPUT_FILENAMES:
        file_path = input_dir / filename
        if not file_path.is_file():
            raise FileNotFoundError(
                f"Відсутній обов'язковий вхідний файл '{file_path}'."
            )
        try:
            html_text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                f"Некоректне кодування UTF-8 у файлі '{file_path}': {exc.reason}."
            ) from exc
        except OSError as exc:
            raise OSError(f"Не вдалося прочитати файл '{file_path}': {exc}.") from exc

        all_records.extend(parse_page(html_text, filename))

    return pd.DataFrame(all_records, columns=RAW_COLUMNS)


def _write_outputs(
    output_dir: Path,
    clean_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    group_summary_df: pd.DataFrame,
    summary_payload: dict[str, Any],
) -> None:
    summary_json_text = json.dumps(
        summary_payload,
        indent=2,
        ensure_ascii=False,
        allow_nan=False,
    )

    current_path = output_dir
    try:
        output_dir.mkdir(parents=True, exist_ok=True)

        current_path = output_dir / "clean.csv"
        clean_df.to_csv(
            current_path,
            index=False,
            encoding="utf-8",
            date_format="%Y-%m-%d",
        )

        current_path = output_dir / "rejected.csv"
        rejected_df.to_csv(current_path, index=False, encoding="utf-8")

        current_path = output_dir / "group_summary.csv"
        group_summary_df.to_csv(current_path, index=False, encoding="utf-8")

        current_path = output_dir / "summary.json"
        current_path.write_text(summary_json_text + "\n", encoding="utf-8")
    except OSError as exc:
        raise OSError(
            f"Помилка запису '{current_path}': {exc}. Результат у каталозі неповний."
        ) from exc


def run_pipeline(
    input_dir: Path,
    output_dir: Path,
    variant: int = VARIANT_NUMBER,
    threshold: float = THRESHOLD,
) -> None:
    _validate_variant(variant)
    _validate_output_dir(output_dir)
    raw_df = _load_raw_dataframe(input_dir)
    clean_df, rejected_df, group_summary_df, summary_payload = analyze_dataset(
        raw_df=raw_df,
        variant=variant,
        threshold=threshold,
    )
    _write_outputs(
        output_dir=output_dir,
        clean_df=clean_df,
        rejected_df=rejected_df,
        group_summary_df=group_summary_df,
        summary_payload=summary_payload,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        run_pipeline(args.input_dir, args.output_dir)
    except (FileNotFoundError, ValueError, OSError, RuntimeError) as exc:
        print(f"Помилка: {exc}", file=sys.stderr)
        return 1

    print(f"Успішно збережено 4 вихідні файли у '{args.output_dir}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
