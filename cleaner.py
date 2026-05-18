"""
cleaner.py
Core data-cleaning engine. Reads rules.yaml, processes rows, and returns
a CleanResult with cleaned data + a detailed issue report.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml


#Issue types

ISSUE_MISSING      = "missing_value"
ISSUE_TYPE         = "type_error"
ISSUE_RANGE        = "out_of_range"
ISSUE_FORMAT       = "bad_format"
ISSUE_DUPLICATE    = "duplicate_id"
ISSUE_BLANK_ROW    = "blank_row"
ISSUE_EMAIL        = "invalid_email"
ISSUE_FIXED_CASE   = "fixed_case"
ISSUE_FIXED_DATE   = "normalised_date"
ISSUE_STRIPPED      = "stripped_whitespace"
ISSUE_NULL_ALIAS   = "null_alias"


@dataclass
class Issue:
    row: int
    column: str
    issue_type: str
    original: Any
    fixed: Any = None # None means value was dropped / left empty

    def __str__(self) -> str:
        fixed_str = f" → {self.fixed!r}" if self.fixed is not None else " → <dropped>"
        return f"Row {self.row:>4} | {self.column:<14} | {self.issue_type:<20} | {self.original!r}{fixed_str}"


@dataclass
class CleanResult:
    rows_in: int = 0
    rows_out: int = 0
    blank_rows: int = 0
    duplicate_ids: int = 0
    issues: list[Issue] = field(default_factory=list)
    cleaned_rows: list[dict] = field(default_factory=list)

    @property
    def total_issues(self) -> int:
        return len(self.issues)

    def summary(self) -> str:
        lines = [
            "─" * 60,
            f"  Rows read      : {self.rows_in}",
            f"  Rows output    : {self.rows_out}",
            f"  Blank rows     : {self.blank_rows}",
            f"  Duplicate IDs  : {self.duplicate_ids}",
            f"  Issues fixed   : {self.total_issues}",
            "─" * 60,
        ]
        return "\n".join(lines)


#Email validation

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(value: str) -> bool:
    return bool(_EMAIL_RE.match(value.strip()))


#Value-level cleaners

def clean_string(value: str, col_rules: dict, row: int, col: str,
                 issues: list[Issue]) -> str | None:
    v = value.strip()

    # Treat null aliases as missing
    null_aliases = [a.lower() for a in col_rules.get("null_values", [])]
    if v.lower() in null_aliases:
        issues.append(Issue(row, col, ISSUE_NULL_ALIAS, value, None))
        return None

    if col_rules.get("strip_whitespace") and v != value:
        issues.append(Issue(row, col, ISSUE_STRIPPED, value, v))

    fix_case = col_rules.get("fix_case", "none")
    original = v
    if fix_case == "title":
        v = v.title()
    elif fix_case == "upper":
        v = v.upper()
    elif fix_case == "lower":
        v = v.lower()

    if v != original:
        issues.append(Issue(row, col, ISSUE_FIXED_CASE, original, v))

    return v or None


def clean_email(value: str, col_rules: dict, row: int, col: str,
                issues: list[Issue]) -> str | None:
    v = value.strip()
    if v != value:
        issues.append(Issue(row, col, ISSUE_STRIPPED, value, v))

    if not is_valid_email(v):
        issues.append(Issue(row, col, ISSUE_EMAIL, value, None))
        return None
    return v


def clean_number(value: str, col_rules: dict, row: int, col: str,
                 issues: list[Issue], as_int: bool = False) -> int | float | None:
    strip_chars = col_rules.get("strip_chars", "")
    v = value.strip()
    for ch in strip_chars:
        v = v.replace(ch, "")
    v = v.strip()

    try:
        num = int(v) if as_int else float(v)
    except ValueError:
        issues.append(Issue(row, col, ISSUE_TYPE, value, None))
        return None

    # Range check
    min_val = col_rules.get("min_value")
    max_val = col_rules.get("max_value")
    if (min_val is not None and num < min_val) or (max_val is not None and num > max_val):
        issues.append(Issue(row, col, ISSUE_RANGE, value, None))
        return None

    return num


def clean_date(value: str, col_rules: dict, row: int, col: str,
               issues: list[Issue]) -> str | None:
    formats = col_rules.get("date_formats", ["%Y-%m-%d"])
    out_fmt = col_rules.get("output_format", "%Y-%m-%d")
    v = value.strip()

    for fmt in formats:
        try:
            dt = datetime.strptime(v, fmt)
            normalised = dt.strftime(out_fmt)
            if v != normalised:
                issues.append(Issue(row, col, ISSUE_FIXED_DATE, v, normalised))
            return normalised
        except ValueError:
            continue

    issues.append(Issue(row, col, ISSUE_FORMAT, value, None))
    return None


#Main cleaner class

class CSVCleaner:
    def __init__(self, rules_path: str | Path = "rules.yaml"):
        with open(rules_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        self.column_rules: dict[str, dict] = config.get("columns", {})

    def clean(self, input_path: str | Path) -> CleanResult:
        result = CleanResult()
        seen_ids: dict[Any, int] = {}   # id_value → first row number

        with open(input_path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        result.rows_in = len(rows)

        for raw_row_num, raw in enumerate(rows, start=2):  # start=2 → header is row 1
            #Blank row detection
            if all(v.strip() == "" for v in raw.values()):
                result.blank_rows += 1
                result.issues.append(Issue(raw_row_num, "*", ISSUE_BLANK_ROW, "<empty row>"))
                continue

            cleaned: dict[str, Any] = {}

            for col, col_rules in self.column_rules.items():
                raw_val = raw.get(col, "")
                is_empty = raw_val is None or str(raw_val).strip() == ""

                #Missing required
                if is_empty:
                    if col_rules.get("required"):
                        result.issues.append(Issue(raw_row_num, col, ISSUE_MISSING, raw_val, None))
                    cleaned[col] = None
                    continue

                val = str(raw_val)
                col_type = col_rules.get("type", "string")

                if col_type == "string":
                    cleaned[col] = clean_string(val, col_rules, raw_row_num, col, result.issues)
                elif col_type == "email":
                    cleaned[col] = clean_email(val, col_rules, raw_row_num, col, result.issues)
                elif col_type == "float":
                    cleaned[col] = clean_number(val, col_rules, raw_row_num, col, result.issues, as_int=False)
                elif col_type == "integer":
                    cleaned[col] = clean_number(val, col_rules, raw_row_num, col, result.issues, as_int=True)
                elif col_type == "date":
                    cleaned[col] = clean_date(val, col_rules, raw_row_num, col, result.issues)
                else:
                    cleaned[col] = val

            #Duplicate ID check
            id_col = next((c for c, r in self.column_rules.items() if r.get("unique")), None)
            if id_col and cleaned.get(id_col) is not None:
                id_val = cleaned[id_col]
                if id_val in seen_ids:
                    result.duplicate_ids += 1
                    result.issues.append(
                        Issue(raw_row_num, id_col, ISSUE_DUPLICATE,
                              id_val, f"first seen at row {seen_ids[id_val]}")
                    )
                else:
                    seen_ids[id_val] = raw_row_num

            result.cleaned_rows.append(cleaned)
            result.rows_out += 1

        return result

    def save(self, result: CleanResult, output_path: str | Path) -> None:
        if not result.cleaned_rows:
            return
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=result.cleaned_rows[0].keys())
            writer.writeheader()
            writer.writerows(result.cleaned_rows)
