#!/usr/bin/env python3
"""Apply sources/<year>/decisions.json to the course files.

Run it after extract.py, which rewrites the course files from the guide alone:

    python scripts/extract.py --pdf GUIDE.pdf && python scripts/apply_decisions.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources" / "2026-27"
PEOPLE = ROOT / "data" / "people.json"
CONFLICT = "Marked (ΔΠ), not offered"
UNSCHEDULED = "In the guide's tables without (ΔΠ)"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def short_name(person):
    """The guide's style, "Α. Δελής"; made from the profile name if the guide never names them."""
    for name in person.get("named_as", []):
        if re.match(r"^[Α-Ω][α-ω]?\. [Α-Ω][α-ωά-ώΐΰ]+$", name):
            return name
    surname, *first = person["name"]["el"].split()
    if first and not first[0].endswith("."):
        name = f"{first[0][0]}. {surname}"
    else:
        name = f"{first[0]} {surname}" if first else surname
    if name not in person["named_as"]:
        person["named_as"].append(name)
    return name


def main():
    decisions = load(SRC / "decisions.json")
    people = load(PEOPLE)
    by_name = {n: p for p in people for n in p.get("named_as", [])}
    assigned: dict[str, list] = {}
    for row in load(SRC / "assignments.json")["rows"]:
        for name in row["instructors"]:
            staff = assigned.setdefault(row["code"], [])
            if by_name[name] not in staff:
                staff.append(by_name[name])

    for path in sorted((ROOT / "data" / "courses").glob("*.json")):
        course = load(path)
        before = json.dumps(course, ensure_ascii=False)
        code = course["code"]
        staff = assigned.get(code)
        if staff and {p["id"] for p in staff} != {by_name[n]["id"] for n in course.get("instructors", []) if n in by_name}:
            course["instructors"] = [short_name(p) for p in staff]
        choice = decisions["courses"].get(code, {})
        if "title" in choice:
            course["title"]["el"] = choice["title"]
        if "semester" in choice:
            course["semester"] = choice["semester"]
        if choice.get("offered_this_year") is False:
            course["offered_this_year"] = False
            course.pop("instructors", None)
        if ("offered_this_year" in choice and course.get("notes", "").startswith(CONFLICT)
                or staff and course.get("notes", "").startswith(UNSCHEDULED)):
            course.pop("notes")
        if json.dumps(course, ensure_ascii=False) != before:
            save(path, course)
            print(code, "|", ", ".join(course.get("instructors", [])) or "nobody", "| semester", course["semester"])
    save(PEOPLE, people)


if __name__ == "__main__":
    main()
