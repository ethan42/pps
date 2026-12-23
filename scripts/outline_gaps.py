#!/usr/bin/env python3
"""List what is missing from the course outlines, as Markdown.

Usage: python3 scripts/outline_gaps.py > gaps.md
"""

from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def main() -> None:
    courses = {}
    for path in sorted((DATA / "courses").glob("*.json")):
        course = json.loads(path.read_text(encoding="utf-8"))
        outline = DATA / "outlines" / path.name
        # Free courses belong to other departments.
        if course["category"] != "free":
            courses[course["code"]] = (course, json.loads(outline.read_text(encoding="utf-8")) if outline.exists() else None)

    def section(title: str, lines: list[str]) -> None:
        print(f"## {title} ({len(lines)})\n\n" + "\n".join(f"- {line}" for line in lines) + "\n")

    outlined = {code: outline for code, (_, outline) in courses.items() if outline}
    section("No outline", [f"{code} {course['title']['el']}" for code, (course, outline) in courses.items() if not outline])
    section("No English PDF", [code for code, o in outlined.items() if "en" not in o.get("source", {})])
    section("No assessment percentages", [code for code, o in outlined.items() if not o["assessment"]])
    section("Workload isn't 25 hours per ECTS", [
        f"{code}: {hours:g} hours, {courses[code][0]['ects']:g} ECTS"
        for code, o in outlined.items()
        if (hours := sum(row["hours"] for row in o["workload"])) != 25 * courses[code][0]["ects"]
    ])
    section("To check in the Greek form", [f"{code}: {note}" for code, o in outlined.items() for note in o.get("notes", []) if not note.startswith("en: ")])
    section("The English PDF says something else", [f"{code}: {line}" for code, o in outlined.items() for line in o.get("differences", [])])


if __name__ == "__main__":
    main()
