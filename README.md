# 🧹 CSV Data Cleaner

A configurable command-line tool that detects and fixes common data quality issues in CSV files - no pandas required.

Feed it a messy CSV and a YAML rules file → get a clean CSV and a detailed issue report.

---

## What it fixes

| Problem | Example | Action |
|---|---|---|
| Wrong casing | `ANNA kowalska` | → `Anna Kowalska` |
| Inconsistent date formats | `15/04/2023`, `04-15-2023` | → `2023-04-15` |
| Invalid emails | `useremail.com`, `  user@x.com  ` | dropped / stripped |
| Salary with currency symbol | `$5 000` | → `5000.0` |
| Values out of range | age `999`, salary `-100` | dropped |
| Null aliases | `N/A`, `none`, `-` | → empty |
| Blank rows | empty line in the middle | skipped + reported |
| Duplicate IDs | same `id` in two rows | flagged |
| Missing required fields | empty `id` or `name` | reported |

---

## Quickstart

```bash
git clone https://github.com/Karol-Polak/csv-cleaner.git
cd csv-cleaner
pip install -r requirements.txt

# Clean the included sample file
python main.py sample_data/dirty.csv

# With verbose output and JSON report
python main.py sample_data/dirty.csv --verbose --report report.json --format json
```

### Generate your own dirty dataset

```bash
python generate_dirty_csv.py --rows 1000 --out my_data.csv
```

---

## Usage

```
python main.py <input.csv> [options]

Options:
  --out,    -o   Output CSV path  (default: <input>_clean.csv)
  --rules,  -r   YAML rules file  (default: rules.yaml)
  --report       Save issue report to file
  --format       Report format: text or json  (default: text)
  --verbose, -v  Print all issues to stdout
```

### Example output

```
Scanning  : sample_data/dirty.csv
Rules     : rules.yaml
Output    : sample_data/dirty_clean.csv

────────────────────────────────────────────────────────────
  Rows read      : 300
  Rows output    : 284
  Blank rows     : 9
  Duplicate IDs  : 4
  Issues fixed   : 187
────────────────────────────────────────────────────────────

Cleaned CSV saved → sample_data/dirty_clean.csv
```

---

## Configuration (rules.yaml)

Each column is described independently. Supported types: `string`, `integer`, `float`, `email`, `date`.

```yaml
columns:
  hire_date:
    type: date
    date_formats:
      - "%Y-%m-%d"
      - "%d/%m/%Y"
      - "%d.%m.%Y"
    output_format: "%Y-%m-%d"

  salary:
    type: float
    min_value: 1000
    max_value: 100000
    strip_chars: "$,."

  department:
    type: string
    fix_case: title
    null_values: ["N/A", "none", "-"]
```

Full reference in [`rules.yaml`](rules.yaml).

---

## Running tests

```bash
pytest tests/ -v
```

15 tests, no external dependencies required.

---

## Project structure

```
csv-cleaner/
├── main.py                  # CLI entrypoint
├── cleaner.py               # Core cleaning engine
├── generate_dirty_csv.py    # Sample data generator
├── rules.yaml               # Cleaning rules (edit to fit your data)
├── sample_data/
│   └── dirty.csv            # Ready-to-use test dataset (300 rows)
├── tests/
│   └── test_cleaner.py      # 15 unit + integration tests
└── requirements.txt
```


