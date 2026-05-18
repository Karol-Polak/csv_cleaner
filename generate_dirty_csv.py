"""
generate_dirty_csv.py
Generates a realistic "dirty" CSV dataset for testing the CSV Data Cleaner.

Usage:
    python generate_dirty_csv.py                  # 300 rows → sample_data/dirty.csv
    python generate_dirty_csv.py --rows 1000 --out my_data.csv
"""

import argparse
import csv
import random
import os
from datetime import datetime, timedelta


#Fake data pools

FIRST_NAMES = ["Anna", "Marek", "Katarzyna", "Piotr", "Agnieszka", "Tomasz",
               "Magdalena", "Krzysztof", "Joanna", "Michał", "Barbara", "Łukasz"]

LAST_NAMES  = ["Kowalski", "Nowak", "Wiśniewski", "Wójcik", "Kowalczyk",
               "Kamiński", "Lewandowski", "Zielński", "Szymański", "Woźniak"]

CITIES      = ["Warszawa", "Kraków", "Wrocław", "Poznań", "Gdańsk", "Łódź", "Katowice"]

DEPARTMENTS = ["IT", "HR", "Finance", "Marketing", "Sales", "Operations"]

DATE_FORMATS = [
    "%Y-%m-%d",        # 2023-04-15  ← clean
    "%d/%m/%Y",        # 15/04/2023
    "%m-%d-%Y",        # 04-15-2023
    "%d.%m.%Y",        # 15.04.2023
    "%Y/%m/%d",        # 2023/04/15
]


def random_date(start_year=2020, end_year=2024) -> datetime:
    start = datetime(start_year, 1, 1)
    end   = datetime(end_year, 12, 31)
    return start + timedelta(days=random.randint(0, (end - start).days))


def dirty_name(name: str) -> str:
    """Introduce random casing issues."""
    choice = random.random()
    if choice < 0.15:
        return name.upper()
    if choice < 0.30:
        return name.lower()
    return name


def dirty_email(first: str, last: str) -> str | None:
    """Generate valid or broken email."""
    base = f"{first.lower()}.{last.lower()}@example.com"
    issue = random.random()
    if issue < 0.10:
        return None # missing
    if issue < 0.18:
        return base.replace("@", "") # missing @
    if issue < 0.24:
        return f"  {base}  " # leading/trailing spaces
    if issue < 0.28:
        return base.replace(".com", "") # truncated domain
    return base


def dirty_salary(base: int) -> str | None:
    issue = random.random()
    if issue < 0.08:
        return None
    if issue < 0.14:
        return f"{base:,}".replace(",", ".") # European thousand separator
    if issue < 0.18:
        return f"${base}" # currency symbol
    if issue < 0.22:
        return str(-abs(base)) # negative salary
    return str(base)


def dirty_date(dt: datetime) -> str | None:
    if random.random() < 0.07:
        return None
    fmt = random.choice(DATE_FORMATS)
    return dt.strftime(fmt)


def dirty_department(dept: str) -> str | None:
    issue = random.random()
    if issue < 0.07:
        return None
    if issue < 0.14:
        return dept.lower()
    if issue < 0.20:
        return dept + " " # trailing space
    if issue < 0.24:
        return "N/A" # placeholder
    return dept


def generate(rows: int, out_path: str) -> None:
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    seen_ids: set[int] = set()

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "first_name", "last_name", "email",
                         "department", "salary", "hire_date", "city", "age"])

        for i in range(1, rows + 1):
            first  = random.choice(FIRST_NAMES)
            last   = random.choice(LAST_NAMES)
            salary = random.randint(4000, 18000)
            dept   = random.choice(DEPARTMENTS)
            dt     = random_date()
            city   = random.choice(CITIES)
            age    = random.randint(22, 62)

            #Inject dirt
            row_id = i
            # ~5% duplicate IDs
            if random.random() < 0.05 and seen_ids:
                row_id = random.choice(list(seen_ids))

            seen_ids.add(row_id)

            # ~3% fully blank rows (we write an empty row)
            if random.random() < 0.03:
                writer.writerow([""] * 9)
                continue

            # ~4% age out of realistic range
            if random.random() < 0.04:
                age = random.choice([-5, 0, 150, 999])

            writer.writerow([
                row_id,
                dirty_name(first),
                dirty_name(last),
                dirty_email(first, last),
                dirty_department(dept),
                dirty_salary(salary),
                dirty_date(dt),
                city if random.random() > 0.05 else None,
                age if random.random() > 0.06 else None,
            ])

    print(f"✓ Generated {rows} rows → {out_path}")


#CLI
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate a dirty CSV dataset.")
    parser.add_argument("--rows", type=int, default=300, help="Number of rows (default: 300)")
    parser.add_argument("--out",  type=str, default="sample_data/dirty.csv")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    args = parser.parse_args()

    random.seed(args.seed)
    generate(args.rows, args.out)
