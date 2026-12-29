#!/usr/bin/env python3
"""Validate the curriculum data against the JSON schemas and check cross-file integrity.

Usage:  python scripts/validate.py

Exit code is non-zero only on ERRORS (schema violations, duplicate codes,
referential-integrity breaks within the dataset, prerequisites that don't exist
or aren't in an earlier semester).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema"
DATA = ROOT / "data"


def load(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def validate_against(validator: Draft202012Validator, obj: dict, label: str, errors: list[str]) -> None:
    for err in sorted(validator.iter_errors(obj), key=lambda e: e.path):
        loc = "/".join(str(p) for p in err.path) or "(root)"
        errors.append(f"{label}: {loc}: {err.message}")


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    course_validator = Draft202012Validator(load(SCHEMA / "course.schema.json"))
    program_validator = Draft202012Validator(load(SCHEMA / "program.schema.json"))
    spec_validator = Draft202012Validator(load(SCHEMA / "specialization.schema.json"))

    # --- program ---
    validate_against(program_validator, load(DATA / "program.json"), "program.json", errors)

    # --- specializations ---
    spec_ids: set[str] = set()
    for path in sorted((DATA / "specializations").glob("*.json")):
        spec = load(path)
        validate_against(spec_validator, spec, path.name, errors)
        if spec.get("id") in spec_ids:
            errors.append(f"{path.name}: duplicate specialization id {spec.get('id')}")
        spec_ids.add(spec.get("id"))

    # --- courses ---
    courses: dict[str, dict] = {}
    code_to_file: dict[str, str] = {}
    for path in sorted((DATA / "courses").glob("*.json")):
        course = load(path)
        validate_against(course_validator, course, path.name, errors)
        code = course.get("code")
        if code in code_to_file:
            errors.append(f"{path.name}: duplicate course code {code} (also in {code_to_file[code]})")
        else:
            code_to_file[code] = path.name
            courses[code] = course

    # --- referential integrity ---
    for code, course in courses.items():
        prereqs = [prereq["code"] for prereq in course.get("prerequisites", [])]
        for other in sorted({p for p in prereqs if prereqs.count(p) > 1}):
            errors.append(f"{code}: prerequisite {other} is listed twice")
        for other in prereqs:
            if other not in courses:
                errors.append(f"{code}: prerequisite {other} not found in dataset")
            elif min(courses[other].get("semester") or [0]) >= min(course.get("semester") or [99]):
                errors.append(f"{code}: prerequisite {other} is not in an earlier semester")
        for sid in course.get("specialization_roles", {}):
            if sid not in spec_ids:
                errors.append(f"{code}: references unknown specialization {sid}")
        if course["category"] in ("direction_elective", "project") and not course.get("direction"):
            errors.append(f"{code}: category '{course['category']}' requires a direction")
        core = (
            "compulsory", "standalone_lab", "direction_elective",
            "project", "general_education", "optional",
        )
        if course["category"] in core:
            if not course.get("semester"):
                errors.append(f"{code}: category '{course['category']}' requires a semester")
            if "hours" not in course:
                errors.append(f"{code}: category '{course['category']}' requires hours")

    # --- outlines: one per course at most, and only for our own courses ---
    outline_validator = Draft202012Validator(load(SCHEMA / "outline.schema.json"))
    outlined: set[str] = set()
    for path in sorted((DATA / "outlines").glob("*.json")):
        outline = load(path)
        validate_against(outline_validator, outline, f"outlines/{path.name}", errors)
        code = outline.get("code")
        if code_to_file.get(code) != path.name:
            errors.append(f"outlines/{path.name}: no course file of the same name has the code {code}")
        outlined.add(code)
        percents = [row.get("percent") for row in outline.get("assessment", [])]
        if percents and None not in percents and abs(sum(percents) - 100) > 1 \
                and not any(n.startswith("assessment") for n in outline.get("notes", [])):
            errors.append(f"outlines/{path.name}: assessment adds up to {sum(percents):g}%; fix it or explain it in notes")

    # --- permanent IDs: one per course, never shared ---
    ids = load(DATA / "course_ids.json")
    validate_against(Draft202012Validator(load(SCHEMA / "course_ids.schema.json")), ids, "course_ids.json", errors)
    for key in ("id", "code"):
        values = [row.get(key) for row in ids if row.get(key)]
        for value in sorted({v for v in values if values.count(v) > 1}):
            errors.append(f"course_ids.json: {value} is there twice")
    known = {row.get("code") for row in ids} - {None}
    for code in sorted(set(code_to_file) - known):
        errors.append(f"course_ids.json: {code} has no ID; add it with the next free number, or update its row if only the code changed")
    for code in sorted(known - set(code_to_file)):
        errors.append(f"course_ids.json: {code} has no course file; if the course was dropped, set its code to null and keep the row")

    # --- my-uni codes: unique for our own courses; other departments control theirs ---
    placeholders = {"ΕΠ22", "ΘΠ16", "ΥΣ16"}  # families of special topics, not courses
    seen: dict[str, str] = {}
    for row in ids:
        code = row.get("code")
        if code not in courses or courses[code]["category"] == "free" or code in placeholders:
            continue
        official = row.get("my_uni", {}).get("code")
        if official and official in seen:
            errors.append(f"course_ids.json: {code} and {seen[official]} have the same my-uni code {official}")
        elif official:
            seen[official] = code
        elif courses[code].get("offered_this_year", True):
            warnings.append(f"{code}: offered this year, but has no my-uni code yet")

    # --- people: every instructor of our own courses must resolve to one person ---
    people_validator = Draft202012Validator(load(SCHEMA / "people.schema.json"))
    people = load(DATA / "people.json")
    validate_against(people_validator, people, "people.json", errors)
    ids = [p["id"] for p in people]
    errors.extend(f"people.json: duplicate id {i}" for i in sorted({i for i in ids if ids.count(i) > 1}))
    named: dict[str, str] = {}
    for person in people:
        for name in person.get("named_as", []):
            if name in named:
                errors.append(f"people.json: '{name}' belongs to both {named[name]} and {person['id']}")
            named[name] = person["id"]
    for code, course in courses.items():
        if course["category"] == "free":
            continue  # taught by other departments
        for name in course.get("instructors", []):
            if name not in named and name != "Εντεταλμένος Διδάσκων":
                errors.append(f"{code}: instructor '{name}' is not in people.json")

    # --- report ---
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(
        f"\nChecked {len(courses)} courses, {len(outlined)} outlines, {len(spec_ids)} specializations: "
        f"{len(errors)} error(s), {len(warnings)} warning(s)."
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
