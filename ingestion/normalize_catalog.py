"""convert ingest.py's data.json into catalog.jsonl for the search index."""

import argparse
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
COURSE_FILE = "RocketBot_UToledo_EECS_Courses.csv"
DEGREE_FILE = "RocketBot_UToledo_CSE_Data.xlsx"
PLAN_FILE = "RocketBot_CSE_Plan_of_Study.xlsx"
FIELD = re.compile(r"^(Unnamed: \d+|[^:\n]+): (.*)$", re.MULTILINE) # match each column name and value, including unnamed columns


def sheet_fields(rows, source, sheet): # turn the exporter's text back into columns for one sheet
    parsed_rows = []
    for row in rows:
        if row["source"] == source and row["sheet"] == sheet:
            parsed_rows.append(dict(FIELD.findall(row["content"])))
    return parsed_rows


def first_column(fields): # the first column is the only one with a name in the workbook export
    for column, value in fields.items():
        if not column.startswith("Unnamed: "):
            return value
    return "" # blank first columns are skipped when reading degree rows and terms


def workbook_metadata(rows, source, sheet): # read labels and values from the two-column source sheet
    metadata = {}
    for fields in sheet_fields(rows, source, sheet):
        label = first_column(fields)
        metadata[label] = fields["Unnamed: 1"]
    return metadata


def record(category, key, title, year, url, content): # give each record the fields the indexer expects
    return {
        "id": f"{year}:{category.replace('_', '-')}:{key}",
        "category": category,
        "title": title,
        "catalog_year": year,
        "url": url,
        "content": content,
    }


def course_records(rows):
    courses = []
    for row in rows:
        if row["source"] != COURSE_FILE or row["sheet"]: # use the csv for the course records
            continue
        header, _, content = row["content"].partition("\ncontent: ") # keep the complete catalog text
        fields = dict(FIELD.findall(header))
        code = fields["course_code"]
        item = record(
            "course", code.lower().replace(" ", "-"), f"{code} - {fields['title']}",
            fields["catalog_year"], fields["source_url"], content,
        )
        item["course_code"] = code
        courses.append(item)
    return courses


def degree_records(rows):
    metadata = workbook_metadata(rows, DEGREE_FILE, "CSE Program")
    program = metadata["Program"]
    year = metadata["Catalog year"]
    url = metadata["Source"]
    overview = record(
        "degree_requirements", "bs-cse:overview", f"{program} - Degree Requirements", year, url,
        f"{program} lists {metadata['Total hours']} total credit hours.",
    )

    requirements = [overview] # the overview holds the total credits for the degree
    sections = {} # group course rows before making a record for each section
    for fields in sheet_fields(rows, DEGREE_FILE, "CSE Degree Requirements"):
        if not first_column(fields).isdigit():
            continue # skip table headings, totals, and notes
        code = fields.get("Unnamed: 1", "")
        name = fields["Unnamed: 2"]
        hours = fields["Unnamed: 3"]
        section = "Electives and Core"
        if code:
            section = code.split()[0] # group coded courses by their subject
        if code == "EECS 3940":
            section = "Co-op"
        text = f"{code} {name}".strip()
        if name != "Technical Elective":
            text += f" ({hours} credit{'s' if hours != '1' else ''})" # leave out disputed elective credit figures
        if "Unnamed: 4" in fields:
            text += f" or {fields['Unnamed: 4']} {fields.get('Unnamed: 5', '')}".rstrip()
        if section not in sections:
            sections[section] = []
        sections[section].append(text)

    for section, entries in sections.items():
        key = section.lower().replace(" ", "-")
        if section == "Co-op": # count the repeated co-op entries as separate requirements
            entries = [f"The degree lists {len(entries)} separate co-op entries: {entries[0]} each."]
        item = record(
            "degree_requirements", f"bs-cse:{key}", f"{program} - {section} Degree Requirements", year, url,
            "\n".join(entries),
        )
        requirements.append(item)
    return requirements


def plan_records(rows):
    metadata = workbook_metadata(rows, PLAN_FILE, "Source")
    terms = []
    for fields in sheet_fields(rows, PLAN_FILE, "Term Summary"):
        term = first_column(fields)
        if term.isdigit():
            title = f"{metadata['Program']} - Sample Plan, Term {term}"
            content = fields["Unnamed: 3"].replace("; ", "\n") # use course lists without disputed term totals
            item = record("plan_of_study", f"bs-cse:term-{term}", title, metadata["Catalog year"], metadata["Source"], content)
            terms.append(item)
    return terms


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DATA_DIR / "data.json")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "catalog.jsonl")
    args = parser.parse_args()

    rows = []
    with args.input.open(encoding="utf-8") as file:
        for line in file: # the exporter writes one object per line
            if line.strip():
                rows.append(json.loads(line))

    records = course_records(rows)
    records.extend(degree_records(rows))
    records.extend(plan_records(rows))
    ids = set()
    for item in records: # check the export before writing it to disk
        if not all(item.values()) or item["id"] in ids:
            raise ValueError(f"Missing field or duplicate catalog ID: {item['id']}")
        ids.add(item["id"])

    with args.output.open("w", encoding="utf-8") as file:
        for item in records: # save one complete record per line for the indexer
            file.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} records to {args.output}")


if __name__ == "__main__":
    main()
