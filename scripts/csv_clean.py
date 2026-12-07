"""Clean a messy CSV file into a new file, leaving the original untouched.

Trims whitespace from every cell, drops rows and columns that are
entirely empty, drops exact duplicate rows, and normalizes headers
to snake_case. Prints a summary of what changed so every dropped
row and renamed header is explainable.

Exit codes: 0 = ok, 1 = usage error (missing file, not a CSV, empty
file), 2 = no usable columns left after cleaning.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import pathlib
import re
import sys

SNIFF_DELIMITERS = [",", ";", "\t", "|"]


def normalize_header(name: str) -> str:
    """Turn one header cell into snake_case."""
    cleaned = name.strip().lower()
    cleaned = re.sub(r"[\s\-]+", "_", cleaned)
    cleaned = re.sub(r"[^a-z0-9_]", "", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned:
        return "col"
    if cleaned[0].isdigit():
        return f"col_{cleaned}"
    return cleaned


def dedupe_headers(headers: list[str]) -> list[str]:
    """Append _2, _3 to repeated headers, keeping the first as-is."""
    seen: dict[str, int] = {}
    result = []
    for header in headers:
        count = seen.get(header, 0) + 1
        seen[header] = count
        result.append(header if count == 1 else f"{header}_{count}")
    return result


def sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters="".join(SNIFF_DELIMITERS)).delimiter
    except csv.Error:
        return ","


def clean_csv(input_path: pathlib.Path, out_path: pathlib.Path) -> dict:
    """Clean input_path into out_path; returns the summary dict."""
    try:
        text = input_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("not a UTF-8 text file; not a CSV") from None
    if "\x00" in text:
        raise ValueError("contains NUL bytes; not a CSV")
    if not text.strip():
        raise ValueError("empty file")

    rows = list(csv.reader(io.StringIO(text), delimiter=sniff_delimiter(text[:4096])))
    if not rows:
        raise ValueError("empty file")

    raw_header = [cell.strip() for cell in rows[0]]
    data = [[cell.strip() for cell in row] for row in rows[1:]]
    columns_in = len(raw_header)
    rows_in = len(data)

    # Drop rows that are entirely empty.
    kept_rows = [row for row in data if any(cell for cell in row)]
    empty_rows_dropped = len(data) - len(kept_rows)

    # Pad short rows, truncate long ones so every row matches the header.
    padded = [
        (row + [""] * columns_in)[:columns_in] for row in kept_rows
    ]

    # Drop columns that are entirely empty: blank header and no values.
    keep_columns = [
        index
        for index in range(columns_in)
        if raw_header[index] or any(row[index] for row in padded)
    ]
    empty_columns_dropped = columns_in - len(keep_columns)
    if not keep_columns:
        raise RuntimeError("no usable columns left after cleaning")

    old_headers = [raw_header[i] for i in keep_columns]
    new_headers = dedupe_headers([normalize_header(h) for h in old_headers])
    renamed = {
        old: new for old, new in zip(old_headers, new_headers) if old != new
    }

    # Drop exact duplicate rows, keeping the first.
    seen: set[tuple[str, ...]] = set()
    unique_rows: list[list[str]] = []
    duplicates_removed = 0
    for row in padded:
        key = tuple(row[i] for i in keep_columns)
        if key in seen:
            duplicates_removed += 1
            continue
        seen.add(key)
        unique_rows.append([row[i] for i in keep_columns])

    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(new_headers)
        writer.writerows(unique_rows)

    return {
        "input": str(input_path),
        "output": str(out_path),
        "rows_in": rows_in,
        "rows_out": len(unique_rows),
        "columns_in": columns_in,
        "columns_out": len(keep_columns),
        "duplicates_removed": duplicates_removed,
        "empty_rows_dropped": empty_rows_dropped,
        "empty_columns_dropped": empty_columns_dropped,
        "renamed_headers": renamed,
    }


def format_text(summary: dict) -> str:
    lines = [
        f"rows: {summary['rows_in']} -> {summary['rows_out']}",
        f"columns: {summary['columns_in']} -> {summary['columns_out']}",
        f"duplicates removed: {summary['duplicates_removed']}",
        f"empty rows dropped: {summary['empty_rows_dropped']}",
        f"empty columns dropped: {summary['empty_columns_dropped']}",
    ]
    for old, new in summary["renamed_headers"].items():
        lines.append(f"header: {old!r} -> {new!r}")
    lines.append(f"wrote: {summary['output']}")
    lines.append(f"original file left unchanged: {summary['input']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="csv-clean",
        description="Clean a messy CSV file into a new file.",
    )
    parser.add_argument("input", help="path to the CSV file to clean")
    parser.add_argument("--out", required=True, help="path to write the cleaned CSV to")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)

    input_path = pathlib.Path(args.input)
    if not input_path.is_file():
        print(f"csv-clean: not a file: {args.input}", file=sys.stderr)
        return 1
    try:
        summary = clean_csv(input_path, pathlib.Path(args.out))
    except ValueError as exc:
        print(f"csv-clean: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"csv-clean: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(summary, indent=2))
    else:
        print(format_text(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
