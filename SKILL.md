---
name: csv-clean
description: "Clean a messy CSV file before analysis: trim whitespace, drop empty rows and columns, dedupe rows, normalize headers to snake_case, and report what changed. Works in Claude Code, Codex, and Gemini CLI as a skill, and in ChatGPT or Gemini chat as a pasted playbook. Use when a spreadsheet export is full of blank rows, headers with spaces, or duplicate rows."
---

# CSV clean

A spreadsheet export is rarely ready to analyze. It has blank rows,
a trailing empty column, headers like "First Name" and "E-Mail
Address", and the same row twice. This skill cleans it into a new
file and tells you exactly what changed -- so every dropped row and
renamed header is explainable, and the original is never touched.

## When to use it

- A spreadsheet export is full of blank rows or columns.
- Headers have spaces, capitals, or hyphens and break your code.
- The same row appears twice and would double-count.
- Before analysis, loading into a database, or handing a file to
  someone else.

## How it works

### 1. Inspect the first rows and count

```bash
head -5 messy.csv
wc -l messy.csv
```

Know what you are starting from: how many rows, what the headers
look like, which delimiter it uses. The cleaner sniffs the
delimiter (comma, semicolon, tab, pipe) and handles a UTF-8 BOM,
but a quick look catches the cases it cannot -- a file that is not
a CSV at all.

### 2. Clean to a new file

```bash
python scripts/csv_clean.py messy.csv --out clean.csv
```

The cleaner does five things, in order:

1. **Trims whitespace** from every cell.
2. **Drops empty rows** -- rows where every cell is blank.
3. **Drops empty columns** -- columns with a blank header and no
   values at all.
4. **Dedupes rows** -- exact duplicates after trimming, keeping the
   first.
5. **Normalizes headers to snake_case** -- lowercase, spaces and
   hyphens become underscores, other characters are stripped,
   a leading digit gets a `col_` prefix, and duplicate headers get
   `_2`, `_3` suffixes.

The output is always a new file. The input is never modified in
place, and the summary says so.

### 3. Check the summary counts

The cleaner prints a summary like this:

```
rows: 12 -> 8
columns: 5 -> 4
duplicates removed: 2
empty rows dropped: 2
empty columns dropped: 1
header: 'First Name' -> 'first_name'
wrote: clean.csv
original file left unchanged: messy.csv
```

`--format json` prints the same counts as JSON, with a
`renamed_headers` map of every header that changed. Read the counts
before you use the file:

- `rows_in - rows_out` must equal duplicates removed plus empty
  rows dropped. If it does not, something else happened -- stop
  and look.
- Every renamed header is listed. If a header you need is missing
  from the list, it was not renamed -- it was dropped as an empty
  column, and you should check why.

Exit codes: `0` ok, `1` usage error (missing file, not a CSV, empty
file), `2` no usable columns left after cleaning.

### 4. Verify the cleaned file

```bash
head -5 clean.csv
wc -l clean.csv
```

Open the cleaned file and check the row count makes sense against
the summary. A file that lost half its rows to "duplicates" is
probably a file whose rows were never meant to be unique -- check
before you trust it.

## Rules

- Never overwrite the original. Clean to a new file, always.
- A dropped row must be explainable from the summary: empty or
  duplicate, with the count to match.
- Header changes are listed in the summary. Never rename a header
  silently.
- If a column is all empty it is dropped, not kept. An empty column
  is not data.
- Do not "fix" values. Trimming whitespace is cleaning; changing
  a value is editing, and this skill does not do it.
- A file with no usable columns left is an error (exit 2), not an
  empty output file. Say so and stop.

## Scripts

- `scripts/csv_clean.py` -- stdlib-only cleaner (`csv` module
  only), `--out`, `--format json`, exit `0`/`1`/`2`.

Runs on Python 3.9+ with no dependencies. Tests live in `tests/`
and use pytest.

## Using this skill outside Claude Code

The skill is plain Markdown plus one standalone script, so it works
anywhere:

- **Claude Code:** copy this directory to `~/.claude/skills/csv-clean/`
- **Codex:** copy it to `~/.codex/skills/csv-clean/`
- **Gemini CLI:** copy it to `~/.gemini/skills/csv-clean/`
- **ChatGPT / Gemini chat:** paste this file into a Custom GPT's or a
  Gem's instructions (or attach it and say "follow this skill"), then
  run the script in a terminal.
