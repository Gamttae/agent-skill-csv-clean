"""Tests for csv-clean: header normalization, drops, dedupe, CLI."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from csv_clean import clean_csv, dedupe_headers, normalize_header  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def write_csv(tmp_path, name, content, encoding="utf-8"):
    path = tmp_path / name
    path.write_text(content, encoding=encoding)
    return path


def run_cli(tmp_path, content, name="in.csv", extra=None):
    src = write_csv(tmp_path, name, content)
    out = tmp_path / "out.csv"
    cmd = [sys.executable, str(SCRIPTS / "csv_clean.py"), str(src), "--out", str(out)]
    if extra:
        cmd += extra
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result, src, out


def read_out(out):
    return out.read_text(encoding="utf-8")


# --- header normalization ---


def test_header_spaces_become_snake_case(tmp_path):
    _, _, out = run_cli(tmp_path, "First Name,Last Name\nAda,Lovelace\n")
    assert read_out(out).splitlines()[0] == "first_name,last_name"


def test_header_hyphens_and_capitals(tmp_path):
    _, _, out = run_cli(tmp_path, "E-Mail Address,Phone-Number\nx@y.z,123\n")
    assert read_out(out).splitlines()[0] == "e_mail_address,phone_number"


def test_header_leading_digit_gets_col_prefix(tmp_path):
    _, _, out = run_cli(tmp_path, "2024 Sales,Name\n10,Ada\n")
    assert read_out(out).splitlines()[0] == "col_2024_sales,name"


def test_duplicate_headers_get_numbered_suffix(tmp_path):
    _, _, out = run_cli(tmp_path, "Name,Name,Name\nA,B,C\n")
    assert read_out(out).splitlines()[0] == "name,name_2,name_3"


def test_header_special_chars_stripped():
    assert normalize_header("Total ($)") == "total"
    assert normalize_header("Café Price!") == "caf_price"
    assert normalize_header("!!!") == "col"


def test_dedupe_headers_keeps_first_plain():
    assert dedupe_headers(["a", "a", "b", "a"]) == ["a", "a_2", "b", "a_3"]


# --- cell and row cleaning ---


def test_whitespace_trimmed_from_cells(tmp_path):
    _, _, out = run_cli(tmp_path, " Name , Age \n  Ada , 36 \n")
    assert read_out(out) == "name,age\nAda,36\n"


def test_empty_rows_dropped(tmp_path):
    _, _, out = run_cli(tmp_path, "name,age\nAda,36\n,,\n   ,  \nBob,40\n")
    assert read_out(out) == "name,age\nAda,36\nBob,40\n"


def test_empty_columns_dropped(tmp_path):
    _, _, out = run_cli(tmp_path, "name,,age\nAda,,36\nBob,,40\n")
    assert read_out(out) == "name,age\nAda,36\nBob,40\n"


def test_duplicate_rows_dropped_keeping_first(tmp_path):
    _, _, out = run_cli(tmp_path, "name,age\nAda,36\nBob,40\nAda,36\n")
    assert read_out(out) == "name,age\nAda,36\nBob,40\n"


def test_duplicate_after_trim_counts(tmp_path):
    _, _, out = run_cli(tmp_path, "name\nAda \n Ada\n")
    assert read_out(out) == "name\nAda\n"


# --- encodings and delimiters ---


def test_bom_handled(tmp_path):
    src = tmp_path / "in.csv"
    src.write_bytes("\ufeffName,Age\nAda,36\n".encode("utf-8"))
    out = tmp_path / "out.csv"
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "csv_clean.py"), str(src), "--out", str(out)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert read_out(out).splitlines()[0] == "name,age"


def test_semicolon_delimiter(tmp_path):
    _, _, out = run_cli(tmp_path, "First Name;Age\nAda;36\n")
    assert read_out(out) == "first_name,age\nAda,36\n"


# --- summaries and exit codes ---


def test_json_summary_counts(tmp_path):
    src = write_csv(
        tmp_path,
        "in.csv",
        "First Name,Age,\nAda,36,\nAda,36,\n,,\nBob,40,\n",
    )
    out = tmp_path / "out.csv"
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "csv_clean.py"), str(src), "--out", str(out), "--format", "json"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    summary = json.loads(result.stdout)
    assert summary["rows_in"] == 4
    assert summary["rows_out"] == 2
    assert summary["columns_in"] == 3
    assert summary["columns_out"] == 2
    assert summary["duplicates_removed"] == 1
    assert summary["empty_rows_dropped"] == 1
    assert summary["empty_columns_dropped"] == 1
    assert summary["renamed_headers"] == {"First Name": "first_name", "Age": "age"}


def test_text_summary_mentions_original_unchanged(tmp_path):
    result, src, _ = run_cli(tmp_path, "name\nAda\n")
    assert result.returncode == 0
    assert f"original file left unchanged: {src}" in result.stdout
    assert "rows: 1 -> 1" in result.stdout


def test_missing_file_exits_one(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "csv_clean.py"), str(tmp_path / "nope.csv"), "--out", str(tmp_path / "out.csv")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1


def test_empty_file_exits_one(tmp_path):
    src = write_csv(tmp_path, "in.csv", "   \n")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "csv_clean.py"), str(src), "--out", str(tmp_path / "out.csv")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1


def test_non_csv_exits_one(tmp_path):
    src = tmp_path / "in.csv"
    src.write_bytes(b"a,b\x00c\n1,2\n")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "csv_clean.py"), str(src), "--out", str(tmp_path / "out.csv")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1


def test_no_usable_columns_exits_two(tmp_path):
    src = write_csv(tmp_path, "in.csv", ",,\n,,\n")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "csv_clean.py"), str(src), "--out", str(tmp_path / "out.csv")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2


def test_input_file_unchanged(tmp_path):
    content = " First Name , Age \n Ada , 36 \n Ada , 36 \n"
    src = write_csv(tmp_path, "in.csv", content)
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    out = tmp_path / "out.csv"
    clean_csv(src, out)
    assert hashlib.sha256(src.read_bytes()).hexdigest() == before
    assert src.read_text() == content
