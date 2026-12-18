from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

from labs.lab05.parsing import RAW_COLUMNS

VALID_GROUPS = frozenset({"group-1", "group-2", "group-3", "group-4"})
MISSING_Y_TOKENS = frozenset({"", "-", "—", "–"})
GROUP_SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]


def _normalize_text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def clean_records(
    raw_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    df = raw_df.copy()

    record_id = _normalize_text(df["record_id"])
    observed_at_str = _normalize_text(df["observed_at"])
    group = _normalize_text(df["group"])
    x_str = _normalize_text(df["x"])
    y_str = _normalize_text(df["y"])

    date_format_ok = observed_at_str.str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    parsed_dates = pd.to_datetime(observed_at_str, format="%Y-%m-%d", errors="coerce")
    date_ok = date_format_ok & parsed_dates.notna()

    x_num = pd.to_numeric(
        x_str.str.replace(",", ".", regex=False), errors="coerce"
    ).astype(float)
    x_ok = x_num.notna() & np.isfinite(x_num) & (x_num >= 0)

    y_allowed_missing = y_str.isin(MISSING_Y_TOKENS)
    y_num = pd.to_numeric(
        y_str.str.replace(",", ".", regex=False), errors="coerce"
    ).astype(float)
    y_valid_num = y_num.notna() & np.isfinite(y_num) & (y_num >= 0)
    y_ok = y_allowed_missing | y_valid_num
    y_clean = y_num.where(~y_allowed_missing, np.nan)

    reason = pd.Series("", index=df.index, dtype="object")
    reason = reason.mask((reason == "") & (record_id == ""), "missing record_id")
    reason = reason.mask((reason == "") & (~date_ok), "invalid observed_at")
    reason = reason.mask((reason == "") & (~group.isin(VALID_GROUPS)), "invalid group")
    reason = reason.mask((reason == "") & (~x_ok), "invalid x")
    reason = reason.mask((reason == "") & (~y_ok), "invalid y")

    invalid_mask = reason != ""
    rejected_df = df.loc[invalid_mask, RAW_COLUMNS].copy()
    rejected_df["reason"] = reason.loc[invalid_mask]
    rejected_df = rejected_df.reset_index(drop=True)

    valid_mask = ~invalid_mask
    valid_df = pd.DataFrame(
        {
            "source_file": _normalize_text(df.loc[valid_mask, "source_file"]),
            "card_index": df.loc[valid_mask, "card_index"],
            "record_id": record_id.loc[valid_mask],
            "observed_at": parsed_dates.loc[valid_mask],
            "group": group.loc[valid_mask],
            "x": x_num.loc[valid_mask].astype(float),
            "y": y_clean.loc[valid_mask].astype(float),
        }
    )

    clean_df = valid_df.drop_duplicates(subset=["record_id"], keep="first").reset_index(
        drop=True
    )

    raw_count = len(df)
    rejected_count = len(rejected_df)
    duplicate_count = int(len(valid_df) - len(clean_df))
    clean_count = len(clean_df)
    missing_y_count = int(clean_df["y"].isna().sum())

    if raw_count != rejected_count + duplicate_count + clean_count:
        raise RuntimeError(
            "Порушено рівність контролю якості: "
            f"{raw_count} != {rejected_count} + {duplicate_count} + {clean_count}."
        )

    quality = {
        "raw_count": raw_count,
        "rejected_count": rejected_count,
        "duplicate_count": duplicate_count,
        "clean_count": clean_count,
        "missing_y_count": missing_y_count,
    }
    return clean_df, rejected_df, quality


def build_group_summary(clean_df: pd.DataFrame, threshold: float) -> pd.DataFrame:
    grouped = clean_df.groupby("group", sort=True)
    summary = grouped.agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
        above_count=("y", lambda s: int((s.dropna() >= threshold).sum())),
    ).reset_index()
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    return summary[GROUP_SUMMARY_COLUMNS]


def compute_numpy_summary(clean_df: pd.DataFrame) -> dict[str, float | None]:
    known_y = clean_df["y"].dropna().to_numpy(dtype=float)
    if known_y.size == 0:
        return {"mean_y": None, "std_y": None}

    if not np.all(np.isfinite(known_y)):
        raise ValueError("Відомі значення y містять NaN або нескінченність.")

    mean_val = float(np.mean(known_y))
    std_val = float(np.std(known_y, ddof=0))

    if not (math.isfinite(mean_val) and math.isfinite(std_val)):
        raise ValueError("Помилка обчислення NumPy: отримано NaN або inf.")

    return {"mean_y": mean_val, "std_y": std_val}


def _compute_single_correlation(df: pd.DataFrame) -> dict[str, Any]:
    mask = df["x"].notna() & df["y"].notna()
    paired = df.loc[mask]
    pairs = len(paired)

    if pairs < 3:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}

    x_arr = paired["x"].to_numpy(dtype=float)
    y_arr = paired["y"].to_numpy(dtype=float)

    if x_arr.min() == x_arr.max() or y_arr.min() == y_arr.max():
        return {"pairs": pairs, "r": None, "status": "constant_input"}

    result = pearsonr(x_arr, y_arr)
    r_value = float(result.statistic)
    if not math.isfinite(r_value):
        raise ValueError("Помилка обчислення кореляції: r є NaN або inf.")

    return {"pairs": pairs, "r": r_value, "status": "ok"}


def compute_correlations(clean_df: pd.DataFrame) -> dict[str, Any]:
    overall = _compute_single_correlation(clean_df)
    by_group: dict[str, dict[str, Any]] = {}

    for group_name, group_df in clean_df.groupby("group", sort=True):
        by_group[str(group_name)] = _compute_single_correlation(group_df)

    return {"overall": overall, "by_group": by_group}


def analyze_dataset(
    raw_df: pd.DataFrame,
    variant: int,
    threshold: float,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    clean_df, rejected_df, quality = clean_records(raw_df)
    if quality["clean_count"] == 0:
        raise ValueError("Після очищення немає жодного придатного рядка.")

    group_summary_df = build_group_summary(clean_df, float(threshold))
    numpy_summary = compute_numpy_summary(clean_df)
    correlation = compute_correlations(clean_df)

    summary_payload: dict[str, Any] = {
        "variant": int(variant),
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numpy_summary,
        "correlation": correlation,
    }
    return clean_df, rejected_df, group_summary_df, summary_payload
