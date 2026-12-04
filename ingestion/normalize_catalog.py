"""Convert UToledo catalog data (legacy data.json and/or expanded CSVs) into catalog.jsonl for index_catalog.py."""

import argparse
import csv
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
LEGACY_COURSE_FILE = "RocketBot_UToledo_EECS_Courses.csv"
EXPANDED_COURSE_FILE = "RocketBot_UToledo_Courses_Expanded.csv"
EXPANDED_PROGRAM_FILE = "RocketBot_UToledo_Programs_Expanded.csv"
EXPANDED_PLAN_FILE = "RocketBot_UToledo_Plans_of_Study_Expanded.csv"
EXPANDED_POLICY_FILE = "RocketBot_UToledo_Policies_Core.csv"
DEGREE_FILE = "RocketBot_UToledo_CSE_Data.xlsx"
PLAN_FILE = "RocketBot_CSE_Plan_of_Study.xlsx"
FIELD = re.compile(r"^(Unnamed: \d+|[^:\n]+): (.*)$", re.MULTILINE)


def sheet_fields(rows, source, sheet):
    parsed_rows = []
    for row in rows:
        if row["source"] == source and row["sheet"] == sheet:
            parsed_rows.append(dict(FIELD.findall(row["content"])))
    return parsed_rows


def first_column(fields):
    for column, value in fields.items():
        if not column.startswith("Unnamed: "):
            return value
    return ""


def workbook_metadata(rows, source, sheet):
    metadata = {}
    for fields in sheet_fields(rows, source, sheet):
        label = first_column(fields)
        metadata[label] = fields["Unnamed: 1"]
    return metadata


def record(category, key, title, year, url, content):
    return {
        "id": f"{year}:{category.replace('_', '-')}:{key}",
        "category": category,
        "title": title,
        "catalog_year": year,
        "url": url,
        "content": content,
    }


def course_records_from_csv(csv_path):
    courses = []
    with csv_path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            code = row["course_code"].strip()
            title = row["title"].strip()
            year = row["catalog_year"].strip()
            url = row["source_url"].strip()
            content = row["content"].strip()
            item = record("course", code.lower().replace(" ", "-"), f"{code} - {title}", year, url, content)
            item["course_code"] = code
            courses.append(item)
    return courses


def course_records_from_data_json(rows):
    courses = []
    for row in rows:
        if row["source"] != LEGACY_COURSE_FILE or row["sheet"]:
            continue
        header, _, content = row["content"].partition("\ncontent: ")
        fields = dict(FIELD.findall(header))
        code = fields["course_code"]
        item = record(
            "course", code.lower().replace(" ", "-"), f"{code} - {fields['title']}",
            fields["catalog_year"], fields["source_url"], content,
        )
        item["course_code"] = code
        courses.append(item)
    return courses


def technical_elective_summary(content):
    credits = []
    total = 0
    for line in content.splitlines():
        if not line.startswith("Technical Elective (") or not line.endswith(")"):
            continue
        detail = line.split("(", 1)[1].rstrip(")")
        hours, _, unit = detail.partition(" ") # read the credits from the source row
        if hours.isdigit() and unit in ("cr", "credit", "credits"):
            credits.append(hours)
            total += int(hours)
    if not credits:
        return ""
    return f"Technical electives: {total} credits across {len(credits)} slots ({', '.join(credits)} credits respectively)."


def legacy_degree_records(rows):
    metadata = workbook_metadata(rows, DEGREE_FILE, "CSE Program")
    if not metadata:
        return []
    program = metadata["Program"]
    year = metadata["Catalog year"]
    url = metadata["Source"]
    overview = record(
        "degree_requirements", "bs-cse:overview", f"{program} - Degree Requirements", year, url,
        f"{program} lists {metadata['Total hours']} total credit hours.",
    )

    requirements = [overview]
    sections = {}
    for fields in sheet_fields(rows, DEGREE_FILE, "CSE Degree Requirements"):
        if not first_column(fields).isdigit():
            continue
        code = fields.get("Unnamed: 1", "")
        name = fields["Unnamed: 2"]
        hours = fields["Unnamed: 3"]
        section = "Electives and Core"
        if code:
            section = code.split()[0]
        if code == "EECS 3940":
            section = "Co-op"
        text = f"{code} {name}".strip()
        text += f" ({hours} credit{'s' if hours != '1' else ''})"
        if "Unnamed: 4" in fields:
            text += f" or {fields['Unnamed: 4']} {fields.get('Unnamed: 5', '')}".rstrip()
        sections.setdefault(section, []).append(text)

    for section, entries in sections.items():
        key = section.lower().replace(" ", "-")
        if section == "Co-op":
            entries = [f"The degree lists {len(entries)} separate co-op entries: {entries[0]} each."]
        content = "\n".join(entries)
        if section == "Electives and Core":
            summary = technical_elective_summary(content)
            if summary:
                content = f"{summary}\n{content}" # put the breakdown in the same chunk as the elective slots
        item = record(
            "degree_requirements", f"bs-cse:{key}", f"{program} - {section} Degree Requirements", year, url,
            content,
        )
        requirements.append(item)
    return requirements


def legacy_plan_records(rows):
    metadata = workbook_metadata(rows, PLAN_FILE, "Source")
    if not metadata:
        return []
    terms = []
    for fields in sheet_fields(rows, PLAN_FILE, "Term Summary"):
        term = first_column(fields)
        if term.isdigit():
            title = f"{metadata['Program']} - Sample Plan, Term {term}"
            content = fields["Unnamed: 3"].replace("; ", "\n")
            item = record("plan_of_study", f"bs-cse:term-{term}", title, metadata["Catalog year"], metadata["Source"], content)
            terms.append(item)
    return terms


def structured_csv_records(csv_path, existing_ids):
    items = []
    with csv_path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            item = record(
                row["category"].strip(),
                row["record_key"].strip(),
                row["title"].strip(),
                row["catalog_year"].strip(),
                row["source_url"].strip(),
                row["content"].strip(),
            )
            if item["id"] not in existing_ids:
                existing_ids.add(item["id"])
                items.append(item)

            if row["record_key"] != "bs-cse:req-1":
                continue
            summary = technical_elective_summary(item["content"])
            if summary:
                elective = record(
                    "degree_requirements", "bs-cse:electives-and-core",
                    f"{row['program_name']} - Electives and Core Degree Requirements",
                    item["catalog_year"], item["url"], summary,
                )
                if elective["id"] not in existing_ids:
                    existing_ids.add(elective["id"])
                    items.append(elective)
    return items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DATA_DIR / "data.json")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--output", type=Path, default=DATA_DIR / "catalog.jsonl")
    args = parser.parse_args()

    rows = []
    if args.input.exists():
        with args.input.open(encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    rows.append(json.loads(line))

    records = []
    seen_ids = set()

    # 1. Courses: prefer expanded CSV if present, else fall back to legacy data.json
    expanded_courses = args.data_dir / EXPANDED_COURSE_FILE
    if expanded_courses.exists():
        course_list = course_records_from_csv(expanded_courses)
    else:
        course_list = course_records_from_data_json(rows)
    for item in course_list:
        if item["id"] in seen_ids:
            raise ValueError(f"Duplicate course ID: {item['id']}")
        seen_ids.add(item["id"])
        records.append(item)

    # keep the legacy cse degree and plan sections when data.json is available
    for item in legacy_degree_records(rows) + legacy_plan_records(rows):
        if item["id"] not in seen_ids:
            seen_ids.add(item["id"])
            records.append(item)

    # load the expanded programs, plans, and policies
    for filename in (EXPANDED_PROGRAM_FILE, EXPANDED_PLAN_FILE, EXPANDED_POLICY_FILE):
        csv_path = args.data_dir / filename
        if csv_path.exists():
            records.extend(structured_csv_records(csv_path, seen_ids))

    # Final integrity validation
    ids = set()
    for item in records:
        if not all(isinstance(v, str) and v.strip() for v in item.values()) or item["id"] in ids:
            raise ValueError(f"Missing field or duplicate catalog ID: {item['id']}")
        if len(item["id"].encode("utf-8")) > 64:
            raise ValueError(f"Oversized catalog ID (>64 bytes): {item['id']}")
        ids.add(item["id"])

    with args.output.open("w", encoding="utf-8") as file:
        for item in records:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} records to {args.output}")


if __name__ == "__main__":
    main()
