# agent-skill-csv-clean

A portable agent skill for cleaning a messy CSV file before
analysis. It trims whitespace, drops empty rows and columns, dedupes
rows, normalizes headers to snake_case, and reports what changed --
so every dropped row and renamed header is explainable. It works in
Claude Code, Codex, and Gemini CLI as a skill, and in ChatGPT or
Gemini chat as a pasted playbook.

The original file is never modified. The cleaned file is always a
new file.

## Install

```bash
git clone https://github.com/Gamttae/agent-skill-csv-clean.git
```

Then copy the directory into your agent's skills folder (same `SKILL.md`
format works in all of them):

| Tool | Skills folder |
| --- | --- |
| Claude Code | `~/.claude/skills/csv-clean` |
| Codex | `~/.codex/skills/csv-clean` |
| Gemini CLI | `~/.gemini/skills/csv-clean` |
| ChatGPT / Gemini chat | paste `SKILL.md` into a Custom GPT's or Gem's instructions, or attach it and say "follow this skill" |

`SKILL.md` at the repo root is the skill; `scripts/` holds its tool.

## Use the script directly

No Claude needed — the script is plain Python 3.9+, zero dependencies.

```bash
python scripts/csv_clean.py messy.csv --out clean.csv
python scripts/csv_clean.py messy.csv --out clean.csv --format json
```

Before:

```csv
First Name, Age,
 Ada , 36,
 Ada , 36,
,,
Bob, 40,
```

After (`clean.csv`):

```csv
first_name,age
Ada,36
Bob,40
```

And the summary:

```
rows: 4 -> 2
columns: 3 -> 2
duplicates removed: 1
empty rows dropped: 1
empty columns dropped: 1
header: 'First Name' -> 'first_name'
header: 'Age' -> 'age'
wrote: clean.csv
original file left unchanged: messy.csv
```

Exit codes: `0` ok, `1` usage error (missing file, not a CSV, empty
file), `2` no usable columns left after cleaning.

## Development

Tests need pytest (`pip install pytest`); `python -m unittest` finds
0 tests because the suite is plain test functions, not unittest.TestCase classes.

```bash
python -m pytest          # 20 tests
```

## License

MIT
