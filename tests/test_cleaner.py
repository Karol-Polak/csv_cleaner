import csv
import os
import tempfile
import textwrap
import pytest

from cleaner import (
    CSVCleaner, CleanResult,
    clean_string, clean_email, clean_number, clean_date,
    ISSUE_MISSING, ISSUE_TYPE, ISSUE_RANGE, ISSUE_FORMAT,
    ISSUE_DUPLICATE, ISSUE_BLANK_ROW, ISSUE_EMAIL,
    ISSUE_FIXED_CASE, ISSUE_FIXED_DATE,
)


#Helpers

def make_rules_file(content: str) -> str:
    """Write a temporary YAML rules file and return its path."""
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8")
    f.write(content)
    f.close()
    return f.name


def make_csv_file(rows: list[list]) -> str:
    """Write a temporary CSV and return its path."""
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False,
                                    newline="", encoding="utf-8")
    writer = csv.writer(f)
    for row in rows:
        writer.writerow(row)
    f.close()
    return f.name


MINIMAL_RULES = textwrap.dedent("""
    columns:
      id:
        type: integer
        required: true
        unique: true
      name:
        type: string
        required: true
        fix_case: title
      email:
        type: email
        required: false
      salary:
        type: float
        required: false
        min_value: 1000
        max_value: 50000
        strip_chars: "$"
      hire_date:
        type: date
        required: false
        date_formats:
          - "%Y-%m-%d"
          - "%d/%m/%Y"
        output_format: "%Y-%m-%d"
      age:
        type: integer
        required: false
        min_value: 16
        max_value: 100
""")


@pytest.fixture
def rules_file():
    path = make_rules_file(MINIMAL_RULES)
    yield path
    os.unlink(path)


#Unit: value-level cleaners

def test_clean_string_title_case():
    issues = []
    result = clean_string("ANNA", {"fix_case": "title"}, 1, "name", issues)
    assert result == "Anna"
    assert any(i.issue_type == ISSUE_FIXED_CASE for i in issues)


def test_clean_string_null_alias():
    issues = []
    result = clean_string("N/A", {"null_values": ["N/A", "none"]}, 1, "dept", issues)
    assert result is None
    assert issues[0].issue_type == "null_alias"


def test_clean_email_valid():
    issues = []
    result = clean_email("user@example.com", {}, 1, "email", issues)
    assert result == "user@example.com"
    assert issues == []


def test_clean_email_missing_at():
    issues = []
    result = clean_email("userexample.com", {}, 1, "email", issues)
    assert result is None
    assert issues[0].issue_type == ISSUE_EMAIL


def test_clean_email_strips_whitespace():
    issues = []
    result = clean_email("  user@example.com  ", {}, 1, "email", issues)
    assert result == "user@example.com"


def test_clean_number_strips_currency():
    issues = []
    result = clean_number("$5000", {"strip_chars": "$", "min_value": 1000, "max_value": 50000}, 1, "salary", issues)
    assert result == 5000.0


def test_clean_number_below_min():
    issues = []
    result = clean_number("500", {"min_value": 1000, "max_value": 50000}, 1, "salary", issues)
    assert result is None
    assert issues[0].issue_type == ISSUE_RANGE


def test_clean_number_invalid_type():
    issues = []
    result = clean_number("abc", {}, 1, "salary", issues)
    assert result is None
    assert issues[0].issue_type == ISSUE_TYPE


def test_clean_date_normalises_format():
    issues = []
    result = clean_date("15/04/2023", {
        "date_formats": ["%Y-%m-%d", "%d/%m/%Y"],
        "output_format": "%Y-%m-%d"
    }, 1, "hire_date", issues)
    assert result == "2023-04-15"
    assert issues[0].issue_type == ISSUE_FIXED_DATE


def test_clean_date_unparseable():
    issues = []
    result = clean_date("not-a-date", {"date_formats": ["%Y-%m-%d"]}, 1, "hire_date", issues)
    assert result is None
    assert issues[0].issue_type == ISSUE_FORMAT


#Integration: CSVCleaner

def test_clean_detects_blank_rows(rules_file):
    csv_path = make_csv_file([
        ["id", "name", "email", "salary", "hire_date", "age"],
        ["1", "Anna Kowalska", "anna@example.com", "5000", "2022-01-01", "30"],
        ["", "", "", "", "", ""],   # blank row
        ["2", "Marek Nowak", "marek@example.com", "7000", "2021-06-15", "45"],
    ])
    cleaner = CSVCleaner(rules_file)
    result = cleaner.clean(csv_path)
    os.unlink(csv_path)

    assert result.blank_rows == 1
    assert result.rows_out == 2


def test_clean_detects_duplicate_ids(rules_file):
    csv_path = make_csv_file([
        ["id", "name", "email", "salary", "hire_date", "age"],
        ["1", "Anna", "a@x.com", "5000", "2022-01-01", "30"],
        ["1", "Marek", "m@x.com", "6000", "2021-01-01", "40"],   # duplicate id
    ])
    cleaner = CSVCleaner(rules_file)
    result = cleaner.clean(csv_path)
    os.unlink(csv_path)

    assert result.duplicate_ids == 1
    assert any(i.issue_type == ISSUE_DUPLICATE for i in result.issues)


def test_clean_missing_required_field(rules_file):
    csv_path = make_csv_file([
        ["id", "name", "email", "salary", "hire_date", "age"],
        ["", "Anna", "a@x.com", "5000", "2022-01-01", "30"],   # missing required id
    ])
    cleaner = CSVCleaner(rules_file)
    result = cleaner.clean(csv_path)
    os.unlink(csv_path)

    assert any(i.issue_type == ISSUE_MISSING for i in result.issues)


def test_clean_happy_path(rules_file):
    csv_path = make_csv_file([
        ["id", "name", "email", "salary", "hire_date", "age"],
        ["1", "anna kowalska", "anna@example.com", "5000", "2022-01-01", "30"],
    ])
    cleaner = CSVCleaner(rules_file)
    result = cleaner.clean(csv_path)
    os.unlink(csv_path)

    assert result.rows_out == 1
    assert result.cleaned_rows[0]["name"] == "Anna Kowalska"


def test_save_writes_csv(rules_file, tmp_path):
    csv_path = make_csv_file([
        ["id", "name", "email", "salary", "hire_date", "age"],
        ["1", "Anna", "anna@example.com", "5000", "2022-01-01", "30"],
    ])
    out_path = tmp_path / "clean.csv"

    cleaner = CSVCleaner(rules_file)
    result = cleaner.clean(csv_path)
    cleaner.save(result, out_path)
    os.unlink(csv_path)

    assert out_path.exists()
    with open(out_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["id"] == "1"
