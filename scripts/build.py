#!/usr/bin/env python3
"""Bundle the per-file curriculum data into dist/.

  curriculum.json      everything except the outlines
  outlines.json        what each course teaches and how (not in Git)
  courses/<CODE>.json  one course with its outline (not in Git)

Usage:  python scripts/build.py

Consumers (UIs, scripts) can load a bundle instead of walking the
data/ tree. The per-file layout under data/ remains the source of truth.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DIST = ROOT / "dist"


def load(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def write(path: Path, data: dict) -> None:
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=False)
        fh.write("\n")


def main() -> None:
    bundle = {
        "people": load(DATA / "people.json"),
        "program": load(DATA / "program.json"),
        "specializations": [load(p) for p in sorted((DATA / "specializations").glob("*.json"))],
        "courses": [load(p) for p in sorted((DATA / "courses").glob("*.json"))],
    }
    ids = {row["code"]: row for row in load(DATA / "course_ids.json")}
    for i, course in enumerate(bundle["courses"]):
        row = {key: value for key, value in ids[course["code"]].items() if key != "code"}
        bundle["courses"][i] = {"id": row.pop("id"), **course, **row}
    DIST.mkdir(exist_ok=True)
    out = DIST / "curriculum.json"
    write(out, bundle)

    outlines = {o["code"]: o for o in map(load, sorted((DATA / "outlines").glob("*.json")))}
    write(DIST / "outlines.json", {
        "academic_year": bundle["program"]["academic_year"],
        "outlines": list(outlines.values()),
    })
    (DIST / "courses").mkdir(exist_ok=True)
    for course in bundle["courses"]:
        write(DIST / "courses" / f"{course['code']}.json", course | {"outline": outlines.get(course["code"])})
    print(
        f"Wrote {out.relative_to(ROOT)}: "
        f"{len(bundle['courses'])} courses, {len(outlines)} outlines, {len(bundle['specializations'])} specializations."
    )


if __name__ == "__main__":
    main()
