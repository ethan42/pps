# DIT@EKPA Undergraduate Curriculum

Structured, schema-validated representation of the undergraduate curriculum of the
Department of Informatics and Telecommunications, National and Kapodistrian
University of Athens (EKPA). The source is the official study guide
(`ODIGOS_SPOYDWN_DIT_EKPA_2026-27.pdf`); this repo turns it into machine-readable
data so it can be consumed by tools, drive UIs, and be reviewed change-by-change
through Git.

## Layout

```
schema/                     JSON Schema (Draft 2020-12), one per entity type
  course.schema.json
  program.schema.json
  specialization.schema.json
  people.schema.json
  course_ids.schema.json
  outline.schema.json
data/                       Source of truth — hand-editable JSON
  program.json              Academic year, institution, directions, graduation rules
  specializations/S1..S6.json
  courses/<CODE>.json       One file per course → clean, line-level diffs
  outlines/<CODE>.json      What each course teaches and how (the ΕΘΑΕΕ form)
  course_ids.json           A permanent ID per course, with its older and my-uni codes
  people.json               Teaching staff, each linked to a di.uoa.gr profile
sources/2026-27/            What each source says today, unedited
  assignments.json          Division spreadsheets: who teaches what (no workloads)
  website.json              Export of the course pages on di.uoa.gr
  deviations.json           Generated: where the sources disagree
  decisions.json            How each disagreement was settled
scripts/
  validate.py               Schema validation + cross-file referential integrity
  build.py                  Bundle data/ → dist/curriculum.json
  compare.py                Guide vs spreadsheets vs website → deviations.json
  outline_gaps.py           What is missing from the outlines
  apply_decisions.py        Apply decisions.json; run it after every extract.py
dist/
  curriculum.json           Generated single-file bundle for consumers
  outlines.json  courses/   Generated on deploy, not in Git
site/                       Static dashboard (Curriculum Atlas) — reads the bundle
  index.html  styles.css  app.js
.github/workflows/
  validate.yml              CI: validate on every push / PR
  deploy-site.yml           Build + deploy the dashboard to GitHub Pages
```

## Website (Curriculum Atlas)

`site/` is a dependency-free static dashboard that visualises the whole
curriculum from `dist/curriculum.json`: headline figures (courses, ECTS on offer,
offered-this-year, prerequisite links, instructors), charts (category mix, course
load per semester, specialization depth, teaching-hours mix), an interactive
**prerequisite-flow graph** (courses laid out by semester; solid links = required,
dashed = recommended; hover to trace a chain), and a searchable/filterable course
explorer with a detail drawer. Bilingual (EL/EN) toggle.

**Deploy:** the `deploy-site.yml` workflow validates the data, rebuilds the bundle,
and publishes to GitHub Pages on every push to `main`. One-time setup: repo
**Settings → Pages → Build and deployment → Source: GitHub Actions**.

**Preview locally:** serve the repo root and open the site —

```bash
python -m http.server 8000      # then visit http://localhost:8000/site/
```

(The page loads `./curriculum.json` when deployed, falling back to
`../dist/curriculum.json` for local preview, so no copy step is needed.)

## Usage

```bash
# one-time
python -m venv venv && ./venv/bin/pip install jsonschema

./venv/bin/python scripts/validate.py   # check schemas + integrity (exits non-zero on errors)
./venv/bin/python scripts/build.py       # regenerate dist/curriculum.json
```

## Data model

- **program** — academic year, institution, department, degree title, the two
  **directions** (`CS`, `CET`), and graduation rules.
- **specializations** — `S1`–`S6`, each belonging to one direction
  (S1–S3 → CS, S4–S6 → CET).
- **course** — `code`, bilingual `title`, `category`, weekly `hours`
  (theory/tutorial/lab), `ects`, `semester`, `direction`, `prerequisites`
  (required vs recommended), `specialization_roles` (mandatory `Υ` / basic `Β`
  per specialization), `offered_this_year`, `instructors`.

Files refer to courses by `code`, which can change from year to year. `validate.py` enforces uniqueness and referential integrity beyond what JSON
Schema alone can express.

## Permanent course IDs

Codes change, and an old one may go to another course: `ΥΣ16β` was Knowledge
Technologies until 2025-26 and is Reliable Software Systems now. To keep records across
years, use the `id` (`DIT-0001`), which never changes and is never reused.
`data/course_ids.json` holds them, and the published files carry `id` and
`previous_codes`.

- **New code for a course:** rename its files, change `code` in its row, and add
  the old code to `previous_codes` with its last year.
- **New course:** add a row with the next free number.
- **Dropped course:** set its `code` to `null`. Never delete a row.

### my-uni codes

`my_uni` in the same file links each course to my-uni.uoa.gr:

- `code` (Κωδικός) is the official code of our own courses. When it changes in
  my-uni, update it here.
- `class_code` (Τάξεις) and `internal_code` (Εσωτ. Κωδ.) are there only where they
  differ from `code`.
- Other departments control the codes of their courses, so those are a best effort
  and may be shared or out of date.
- `ΕΠ22`, `ΘΠ16` and `ΥΣ16` stand for groups of special topics, so they have none.

## Course outlines

`data/outlines/` holds what each course teaches and how, in Greek and English:
content, learning outcomes, skills, teaching, workload, assessment, books and
journals. It follows the official ΕΘΑΕΕ form (Περίγραμμα Μαθήματος), and
`schema/outline.schema.json` names the form field behind each value. A course's
own file has the rest of the form (code, title, semester, hours, ECTS,
prerequisites), so the two together can produce it.

The outlines were read from the PDFs on di.uoa.gr in December 2026:

- Text is as its authors wrote it. Facts such as percentages and hours come from
  the Greek PDF; where the English one disagrees, see `differences`.
- Where there is no English PDF, or it lacks a section, the English is a
  translation: no `source.en`, or a note like `en: skills translated`.
- `notes` lists what is missing from a form or doesn't add up.
  `python scripts/outline_gaps.py` collects these for all courses.

To correct an outline, edit its file. A string is a paragraph and a list of
strings is a bulleted list. Delete the note once it is settled.

## Use the data

Rebuilt on every push to `main`:

| Address | Contents |
|---|---|
| [`curriculum.json`](https://ethan42.github.io/pps/curriculum.json) | Programme, courses, specializations, people |
| [`outlines.json`](https://ethan42.github.io/pps/outlines.json) | All outlines |
| `courses/<CODE>.json`, such as [`courses/Κ17.json`](https://ethan42.github.io/pps/courses/%CE%9A17.json) | One course with its outline (`null` if it has none) |

Codes use Greek letters: `Κ17`, not `K17`.

## Extraction

All courses were extracted from the PDF with `scripts/extract.py` (uses
`pdfplumber` for positional table parsing). Re-run it any time the guide changes:

```bash
./venv/bin/pip install pdfplumber          # one-time, in addition to jsonschema
./venv/bin/python scripts/extract.py --dry-run   # parse & print a summary, write nothing
./venv/bin/python scripts/extract.py             # (re)write data/courses/*.json
```

It parses the course tables (pp. 82–90), the per-semester instructor schedule
(winter pp. 94–96, spring pp. 98–100), and the free-elective lists (pp. 97 & 101),
and adds thesis/internship from the prose. Specialization S1–S6 markers are read
by x-position; codes are canonicalised to Greek; `(ΔΠ)` titles are flagged
`offered_this_year: false`. Prerequisite **type** is read from character font/colour
— bold-black → `required` (focused cycle), italic-blue → `recommended` (basic cycle),
per the guide's own legend (p. 83).

## Status

All **148 courses** are extracted and validated (0 errors): 18 compulsory,
3 standalone labs, 11 direction electives, 4 projects, 3 general-education,
70 optional (8 are special topics), 35 free electives, 2 thesis, 2 internship.

Prerequisite type is auto-detected from the PDF's bold-black / italic-blue
formatting (47 required, 34 recommended).

### Known caveats (worth a visual pass against the PDF)

- **Instructors** come from the guide's 2026-27 schedule: all 97 courses in it.
  Where the division spreadsheets disagree, see `sources/2026-27/deviations.json`.
- **Special topics** (`ΕΠ22β`, `ΥΣ16α`…) have no hours of their own in the guide, and
  their ECTS are printed as "4/6"; the files carry the family's hours and 4 ECTS.
- **Codes for thesis/internship** (`ΠΕ1`, `ΠΕ2`, `ΠΑ1`, `ΠΑ2`) are assigned by
  this dataset — the guide describes them in prose without codes.
- Full per-course descriptions are **not** in this PDF; see
  [Course outlines](#course-outlines).
