"""
main.py  –  CSV Data Cleaner CLI

Usage:
    python main.py sample_data/dirty.csv
    python main.py sample_data/dirty.csv --out sample_data/clean.csv
    python main.py sample_data/dirty.csv --rules rules.yaml --report report.txt --verbose
"""

import argparse
import json
import sys
from pathlib import Path

from cleaner import CSVCleaner


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Clean a messy CSV file using configurable rules.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py sample_data/dirty.csv
  python main.py sample_data/dirty.csv --out clean.csv --verbose
  python main.py sample_data/dirty.csv --report report.json --format json
        """,
    )
    parser.add_argument("input",          help="Path to the input CSV file")
    parser.add_argument("--out",    "-o", default=None, help="Output path for cleaned CSV (default: <input>_clean.csv)")
    parser.add_argument("--rules",  "-r", default="rules.yaml", help="Path to rules YAML (default: rules.yaml)")
    parser.add_argument("--report",       default=None, help="Save issue report to file (.txt or .json)")
    parser.add_argument("--format",       choices=["text", "json"], default="text", help="Report format (default: text)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Print all issues to stdout")
    return parser.parse_args()


def build_text_report(result) -> str:
    lines = [
        "CSV Data Cleaner – Report",
        "=" * 60,
        result.summary(),
        "",
    ]
    if result.issues:
        lines.append(f"Issues ({result.total_issues} total):")
        lines.append("─" * 60)
        for issue in result.issues:
            lines.append(str(issue))
    else:
        lines.append("No issues found – data is already clean!")
    return "\n".join(lines)


def build_json_report(result) -> str:
    data = {
        "summary": {
            "rows_in":        result.rows_in,
            "rows_out":       result.rows_out,
            "blank_rows":     result.blank_rows,
            "duplicate_ids":  result.duplicate_ids,
            "total_issues":   result.total_issues,
        },
        "issues": [
            {
                "row":        i.row,
                "column":     i.column,
                "issue_type": i.issue_type,
                "original":   str(i.original),
                "fixed":      str(i.fixed) if i.fixed is not None else None,
            }
            for i in result.issues
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def main() -> None:
    args = parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: file not found → {input_path}", file=sys.stderr)
        sys.exit(1)

    rules_path = Path(args.rules)
    if not rules_path.exists():
        print(f"Error: rules file not found → {rules_path}", file=sys.stderr)
        sys.exit(1)

    out_path = args.out or input_path.with_stem(input_path.stem + "_clean")

    print(f"\nScanning  : {input_path}")
    print(f"Rules     : {rules_path}")
    print(f"Output    : {out_path}\n")

    cleaner = CSVCleaner(rules_path)
    result  = cleaner.clean(input_path)

    #Print summary
    print(result.summary())

    if args.verbose and result.issues:
        print(f"\nAll issues:\n{'─' * 60}")
        for issue in result.issues:
            print(issue)

    #Save cleaned CSV
    cleaner.save(result, out_path)
    print(f"\nCleaned CSV saved → {out_path}")

    #Save report
    if args.report:
        report_str = (
            build_json_report(result) if args.format == "json"
            else build_text_report(result)
        )
        Path(args.report).write_text(report_str, encoding="utf-8")
        print(f"Report saved     → {args.report}")


if __name__ == "__main__":
    main()
