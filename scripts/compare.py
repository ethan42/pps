#!/usr/bin/env python3
"""List every place where our course sources disagree, one entry per course.

Usage:  python scripts/compare.py

Reads data/courses (the study guide), sources/<year>/assignments.json (the division
spreadsheets) and sources/<year>/website.json (an export of di.uoa.gr), and writes
sources/<year>/deviations.json. It decides nothing.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources" / "2026-27"
PLACEHOLDER = "Εντεταλμένος Διδάσκων"
LOOKALIKES = str.maketrans("ABEHIKMNOPTXYZµ", "ΑΒΕΗΙΚΜΝΟΡΤΧΥΖμ")
CATEGORY = {
    "Υποχρεωτικό (ΥΜ)": "compulsory",
    "Κατ’ Επιλογή Υποχρεωτικό (ΕΥΜ)": "direction_elective",
    "Προαιρετικό (ΠΜ)": "optional",
    "Project": "project",
    "Αυτοτελές Προαιρετικό Εργαστήριο (ΕΡ)": "standalone_lab",
    "Γενικής Παιδείας (ΓΠ)": "general_education",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


FAMILIES = ("ΕΠ22", "ΘΠ16", "ΥΣ16")


def fold(text):
    text = text.replace("&", " και ")
    text = unicodedata.normalize("NFD", text.translate(LOOKALIKES).upper())
    return re.sub(r"[^0-9A-ZΑ-Ω]", "", "".join(c for c in text if unicodedata.category(c) != "Mn").translate(LOOKALIKES))


def number(text):
    text = (text or "").strip()
    return int(text) if text.isdigit() else (0 if not text else text)


def hours(theory, tutorial, lab):
    return f"{theory}-{tutorial}-{lab}"


def main():
    people = load(ROOT / "data" / "people.json")
    by_name = {n: p["id"] for p in people for n in p.get("named_as", [])}
    guide = {c["code"]: c for c in (load(p) for p in sorted((ROOT / "data" / "courses").glob("*.json")))
             if c["category"] not in ("free", "thesis", "internship")}
    sheets: dict[str, list] = {}
    unplaced = []
    for row in load(SRC / "assignments.json")["rows"]:
        (sheets.setdefault(row["code"], []) if row["code"] else unplaced).append(row)
    pages: dict[str, list] = {}
    for page in load(SRC / "website.json")["courses"]:
        pages.setdefault(page["code"], []).append(page)

    out = []
    for code in sorted(set(guide) | set(sheets) | set(pages)):
        g, rows, sites = guide.get(code), sheets.get(code, []), pages.get(code, [])
        live = [p for p in sites if p["el"]["status"]]
        # Two pages can share a code: compare the one whose title matches the guide.
        site = next((p for p in live if g and fold(p["el"]["title"]) == fold(g["title"]["el"])), live[-1] if live else None)
        w = site["el"] if site else None
        found = []
        # The guide gives special topics no hours or ECTS of their own.
        special = bool(g) and g.get("notes", "").startswith("Special-topics")

        def add(field, note=None, **values):
            found.append({"field": field, **({"note": note} if note else {}), "values": values})

        # Who teaches
        s_ids = sorted({by_name[n] for r in rows for n in r["instructors"]})
        g_names = (g or {}).get("instructors", [])
        g_ids = sorted({by_name[n] for n in g_names if n != PLACEHOLDER})
        shown = sorted(set(w["linked_from_profiles"]) | set((site["en"] or {}).get("linked_from_profiles", []))) if site else []
        status = "assigned" if s_ids else (rows[0]["status"] if rows else "no_row")
        if s_ids and g_ids and s_ids != g_ids or (s_ids and not g_ids) or (g_ids and not s_ids):
            add("instructors", assignments=s_ids or status, guide=g_ids or (g_names or "not_in_schedule"))
        want = s_ids or ([] if status == "not_offered" else g_ids)
        if site and shown != want:
            add("website_instructors", website=shown, assignments_or_guide=want)

        # Offered or not
        if g and code not in FAMILIES:
            scheduled = bool(g_names)
            if "Marked (ΔΠ)" in g.get("notes", ""):
                add("offered", "The guide's tables and its schedule disagree.", guide_tables="not_offered", guide_schedule="offered", assignments=status)
            elif status == "not_offered" and scheduled or s_ids and not scheduled:
                add("offered", guide_schedule="offered" if scheduled else "missing", assignments="offered" if s_ids else status)

        # Codes and pages
        wrong = sorted({r["code_as_written"] or "no code" for r in rows if fold(r["code_as_written"] or "") != fold(code)})
        if wrong:
            add("code", "The spreadsheet uses another code for this title.", assignments=wrong, guide=code)
        if len(live) > 1:
            add("pages", "More than one published page has this code.", website=[f"{p['el']['title']} ({p['el']['path']})" for p in live])
        if g and not site and g.get("offered_this_year", True) and code not in FAMILIES:
            add("pages", "No page on the website.", guide=g["title"]["el"])
        if site and not g:
            add("pages", "On the website, not in the guide.", website=w["title"])
        if site and not site["en"]:
            add("english", "No English version of the page.", website="missing")
        elif site and site["en"]["linked_from_profiles"] != w["linked_from_profiles"]:
            add("language", "Greek and English profiles list different staff.", website_el=w["linked_from_profiles"], website_en=site["en"]["linked_from_profiles"])

        # Curriculum facts
        if g and site:
            if fold(w["title"]) != fold(g["title"]["el"]):
                add("title", guide=g["title"]["el"], website=w["title"])
            if not special and float(w["ects"] or 0) != float(g["ects"]):
                add("ects", guide=g["ects"], website=w["ects"])
            sem = sorted(int(re.match(r"\d", s).group()) for s in w["semester"])
            if sem != g["semester"]:
                add("semester", guide=g["semester"], website=sem)
            cat = [CATEGORY.get(t, t) for t in w["type"]]
            if cat != [g["category"]]:
                add("category", guide=g["category"], website=cat)
            direction = sorted({fold(d)[:2] == "CS" and "CS" or "CET" for d in w["direction"]})
            if g.get("direction") and direction != [g["direction"]]:
                add("direction", guide=g["direction"], website=direction)
            spec = {f"S{i}": ("basic" if fold(w[f"e{i}"][0])[0] == "Β" else "mandatory") for i in range(1, 7) if w[f"e{i}"]}
            if spec != g.get("specialization_roles", {}):
                add("specialisations", guide=g.get("specialization_roles", {}), website=spec)
            for kind, key in (("required", "prereq"), ("recommended", "recommended")):
                a = sorted(p["code"] for p in g.get("prerequisites", []) if p["type"] == kind)
                if a != sorted(map(str, w[key])):
                    add(f"prerequisites_{kind}", guide=a, website=sorted(map(str, w[key])))
        if g and code not in FAMILIES:
            gh = None if special else hours(*g["hours"].values())
            wh = hours(*(number(w[k]) for k in ("hours", "tutorial", "lab"))) if site else None
            sh = sorted({hours(*r["hours"].values()) for r in rows})
            if len({v for v in (gh, wh, *sh) if v}) > 1:
                add("hours", "Theory-tutorial-lab.", guide=gh, website=wh, assignments=sh)
            ss = sorted({r["semester"] for r in rows if r["semester"]})
            if ss and not set(ss) <= set(g["semester"]):
                add("semester_assignments", guide=g["semester"], assignments=ss)
        if found:
            out.append({"code": code, "title": (g["title"]["el"] if g else w["title"] if w else rows[0]["title"] if rows else sites[0]["el"]["title"]),
                        "page": "https://di.uoa.gr" + w["path"] if w else None, "deviations": found})
    result = {"courses_compared": len(set(guide) | set(sheets) | set(pages)), "courses": out,
              "spreadsheet_rows_without_a_course": [{k: r[k] for k in ("division", "row", "title", "status")} for r in unplaced]}
    (SRC / "deviations.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for c in out:
        for d in c["deviations"]:
            counts[d["field"]] = counts.get(d["field"], 0) + 1
    print(f"{len(out)} of {result['courses_compared']} courses differ somewhere")
    for field, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {n:3d}  {field}")


if __name__ == "__main__":
    main()
