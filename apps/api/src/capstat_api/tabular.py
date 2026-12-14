"""Turning an uploaded table into numeric columns.

Extracted from the ingest router (T-0077) so that the CLI can parse a file the
same way the HTTP endpoint does. There is one implementation of "what does this
file contain", and two callers -- which is the only arrangement in which a
`capstat capability data.csv` and a POST to `/ingest` cannot disagree about a
decimal comma.

Nothing here imports FastAPI. What the HTTP layer adds is the upload, the size
guard and the response model; what the CLI adds is a terminal.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from typing import Any

import pandas as pd
from capstat_core import Caveat


class UnsupportedFile(ValueError):
    """The extension is not one capstat parses.

    A subclass of ValueError so a caller that does not care about the
    distinction -- the CLI's catch-all, say -- still handles it as bad input.
    """


_CANDIDATE_DELIMITERS = ",;\t|"
_DELIMITER_NAMES = {",": "a comma", ";": "a semicolon", "\t": "a tab", "|": "a pipe"}

# What may separate thousands in a decimal-comma number: a dot, a space, a
# no-break space, and the narrow no-break space French exports write (T-0122).
# One character class for the match and for the repair, so they cannot drift.
_THOUSANDS_SEPARATORS = "[. \u00a0\u202f]"

# 9,71 and 1.234,56 -- a decimal comma, with optional thousands separators, a
# sign and an exponent. Anchored, so "a,b" and "1,2,3" do not match and are
# left as the text they are.
_DECIMAL_COMMA = re.compile(
    rf"^[+-]?\d+(?:{_THOUSANDS_SEPARATORS}\d{{3}})*,\d+(?:[eE][+-]?\d+)?$",
)

# What a German spreadsheet puts where a reading is missing. pandas already
# treats "n/a", "NA" and "null" as missing; these are the ones it does not.
_PLACEHOLDERS = frozenset({"n.a.", "n.a", "k.a.", "-", "--"})

# "1,234" is 1.234 in a German file and 1234 in an English one.
_THOUSANDS_LOOKALIKE = re.compile(r"^[+-]?\d{1,3},\d{3}$")

# Far beyond any SPC study and below what a spreadsheet allows (16,384 columns,
# a million rows). A stray cell at the end of the sheet makes pandas pad every
# row to the declared width: 33 KB of workbook needed a gigabyte (API-4).
MAX_COLUMNS = 1_000
MAX_CELLS = 5_000_000

# Names listed in a warning before it says "and N more".
_NAMES_SHOWN = 20

# utf-8-sig first: Excel writes a byte-order mark, and reading it as plain
# utf-8 leaves it glued to the first column name. cp1252 is the Western-European
# fallback the same Excel produces when it does not write UTF-8 at all.
_ENCODINGS = ("utf-8-sig", "cp1252")


def decode(raw: bytes) -> tuple[str, str]:
    """The upload's text, and the name of the encoding that read it."""
    for encoding in _ENCODINGS:
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not read the file as text (tried utf-8 and cp1252).")


@dataclass(frozen=True)
class CsvLayout:
    """How the lines of a CSV split into fields (T-0095).

    ``fields`` is the number of logical columns. ``trailing`` means every data
    row carries one extra, empty field -- a delimiter at the end of the line
    that the header does not have, which the exporters of instruments and ERP
    systems write. ``single_column`` means the header names one column while the
    data rows hold commas: a one-column file from a German Excel, where no
    separator exists and every comma is a decimal mark.
    """

    delimiter: str
    fields: int
    trailing: bool = False
    single_column: bool = False


def _profile(lines: list[str], candidate: str) -> tuple[int, bool] | None:
    """(logical field count, trailing delimiter?) if ``candidate`` fits, else None."""
    rows = list(csv.reader(lines, delimiter=candidate))
    header = len(rows[0])
    widths = {len(row) for row in rows}
    if len(widths) == 1:
        return header, False
    # One field more than the header is a trailing delimiter -- or a stray extra
    # field, which `_check_rows` refuses by line once the layout is chosen. Any
    # other width is a ragged file. Rows with and without it may be mixed.
    if widths <= {header, header + 1}:
        return header, True
    return None


def detect_layout(text: str) -> CsvLayout:
    """The separator that splits these lines consistently into several fields.

    Deliberately not ``csv.Sniffer``: it guesses from character frequency and is
    unreliable on exactly the short, sparse files an SPC study produces. This
    asks the only question that matters -- does every line split into the same
    number of fields, and is that number more than one -- and answers it with
    the csv module's own quote-aware reader, so a quoted "9,71" does not read as
    two fields. Ties keep the comma, which is what pandas would have used.

    Two shapes are consistent in a looser sense and are recognised on purpose
    rather than left to pandas, which reads both *silently wrong*: data rows
    that all end in a delimiter the header lacks (pandas promotes the first
    field to the row index and shifts every label one column left), and a
    one-column file whose rows are German decimals (the comma is taken as the
    separator and the integer part becomes the index: "9,79" reads as 79).
    """
    lines = [line for line in text.splitlines()[:20] if line.strip()]
    if not lines:
        return CsvLayout(",", 1)
    best = CsvLayout(",", 1)
    for candidate in _CANDIDATE_DELIMITERS:
        profile = _profile(lines, candidate)
        if profile is None:
            continue  # ragged under this separator, so it is not the separator
        fields, trailing = profile
        # A tie keeps the comma -- except when a decimal comma is what makes the
        # comma fit: "9,71;1" splits into two fields on either character.
        decimal_tie = (
            fields == best.fields
            and best.delimiter == ","
            and fields > 1
            and all(re.search(r"\d,\d", line) for line in lines)
        )
        if fields > best.fields or decimal_tie:
            best = CsvLayout(candidate, fields, trailing)
    header, body = lines[0], lines[1:]
    if not any(candidate in header for candidate in _CANDIDATE_DELIMITERS) and any(
        "," in line for line in body
    ):
        if _NO_SEPARATOR in text:
            raise ValueError("Could not read the file: it contains control characters.")
        return CsvLayout(_NO_SEPARATOR, 1, single_column=True)
    return best


_NO_SEPARATOR = "\x1f"  # the ASCII unit separator: in no text file anyone exports


_NUMBER = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


def _is_number(field: str) -> bool:
    field = field.strip()
    return _NUMBER.match(field) is not None or _DECIMAL_COMMA.match(field) is not None


def _check_rows(text: str, layout: CsvLayout) -> list[str]:
    """The header fields; refuses a data row wider than the header.

    pandas shifts every label when the *first* data row is wider than the header
    and loses data when a later one is, so a wider row is not parsed but named.
    The one allowed excess is the empty field of a trailing delimiter.
    """
    reader = csv.reader(io.StringIO(text), delimiter=layout.delimiter)
    header: list[str] | None = None
    for row in reader:
        if not row:
            continue
        if header is None:
            header = row
            continue
        extra = len(row) - len(header)
        if extra > 0 and not (layout.trailing and extra == 1 and row[-1].strip() == ""):
            raise ValueError(
                f"Line {reader.line_num} has {len(row)} fields but the header has "
                f"{len(header)}. capstat will not guess which column the extra "
                "field belongs to; fix the row or add the missing column name."
            )
    return header or []


def repair_decimal_commas(frame: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Re-read, in place, any column whose values are all European decimals.

    Returns the repaired column names, and which of those also read as US
    thousands ("1,234" is 1234 there).

    Only a column that is *entirely* decimal commas is touched. A column holding
    "1,2" alongside "abc" is genuinely text and is left alone -- repairing a
    column that merely looks numeric is how a label becomes a measurement. Known
    placeholders ("n.a.", "-") do not count against a column: one of them used
    to turn a whole German column into "non-numeric", while an empty cell was
    merely dropped (API-16). They become missing cells, counted like any other.
    """
    repaired: list[str] = []
    ambiguous: list[str] = []
    for name in frame.columns:
        series = frame[name]
        if pd.api.types.is_numeric_dtype(series):
            continue
        text = series.dropna().astype(str).str.strip()
        text = text[~text.str.lower().isin(_PLACEHOLDERS)]
        if text.empty:
            continue
        looks_european = text.map(lambda v: _DECIMAL_COMMA.match(str(v)) is not None)
        if not bool(looks_european.all()):
            continue
        frame[name] = pd.to_numeric(
            series.astype(str)
            .str.strip()
            .str.replace(_THOUSANDS_SEPARATORS, "", regex=True)
            .str.replace(",", ".", regex=False),
            errors="coerce",
        )
        repaired.append(str(name))
        if bool(
            text.map(lambda v: _THOUSANDS_LOOKALIKE.match(str(v)) is not None).any()
        ):
            ambiguous.append(str(name))
    return repaired, ambiguous


def _decimal_comma_note(repaired: list[str], ambiguous: list[str]) -> Caveat:
    message = (
        f"Read a decimal comma as the decimal mark in column(s): {', '.join(repaired)}."
    )
    if ambiguous:
        message += (
            f" Column(s) {', '.join(ambiguous)} hold values like 1,234: read as "
            "1.234, but if the comma is a thousands separator they are 1000 "
            "times too small -- check before using them."
        )
    return Caveat("ingest.decimal-comma-detected", message)


def _name_by_position(frame: pd.DataFrame) -> None:
    frame.columns = pd.Index([f"column {i + 1}" for i in range(frame.shape[1])])


def _headerless_note() -> Caveat:
    return Caveat(
        "ingest.header-missing",
        "The first row holds only numbers, so it was read as data, not as column "
        "names; the columns are called 'column 1', 'column 2', ... If that row "
        "was a header, give the columns text names.",
    )


def _read_csv(raw: bytes) -> tuple[pd.DataFrame, list[Caveat]]:
    notes: list[Caveat] = []
    text, encoding = decode(raw)
    if encoding != _ENCODINGS[0]:
        notes.append(
            Caveat(
                "ingest.encoding-detected",
                f"Read as {encoding}; the file is not valid UTF-8.",
            )
        )
    layout = detect_layout(text)
    header = _check_rows(text, layout)
    if len(header) > MAX_COLUMNS:
        raise ValueError(
            f"The file has {len(header)} columns, more than the {MAX_COLUMNS} "
            "capstat reads. Delete the unused columns and upload again."
        )
    if layout.single_column:
        notes.append(
            Caveat(
                "ingest.single-column-detected",
                "The file has one column, so commas were read as decimal marks, "
                "not as column separators.",
            )
        )
    elif layout.delimiter != ",":
        name = _DELIMITER_NAMES[layout.delimiter]
        notes.append(
            Caveat(
                "ingest.separator-detected",
                f"Detected {name} as the column separator.",
            )
        )

    headerless = bool(header) and all(
        _is_number(field) for field in header if field.strip()
    )
    if headerless:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if layout.delimiter == "," and all(
            _DECIMAL_COMMA.match(line) for line in lines
        ):
            raise ValueError(
                "The first row holds only numbers and every row has the form "
                "'9,71': that is either one column of decimals written with a "
                "comma or two columns of integers, and capstat cannot tell "
                "which. Add a header row (for example 'value') and upload again."
            )
        notes.append(_headerless_note())

    frame = pd.read_csv(
        io.StringIO(text),
        sep=layout.delimiter,
        header=None if headerless else "infer",
        index_col=False if layout.trailing else None,
    )
    if headerless:
        _name_by_position(frame)
    repaired, ambiguous = repair_decimal_commas(frame)
    if repaired:
        notes.append(_decimal_comma_note(repaired, ambiguous))
    return frame, notes


def _occupied_extent(sheet: Any) -> tuple[int, int]:
    """Rows and columns up to the last cell that holds a value, streamed.

    This is the extent pandas pads its frame to: it drops trailing empty cells
    and rows, and nothing else. The sheet is read one row at a time with its
    declared dimension switched off, as pandas reads it, so a far-right cell
    costs one wide row here, never a wide frame.
    """
    sheet.reset_dimensions()
    rows = cols = 0
    for number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
        width = len(row)
        while width and row[width - 1] in (None, ""):
            width -= 1
        if width:
            rows, cols = number, max(cols, width)
    return rows, cols


def _check_sheet_extent(book: pd.ExcelFile) -> None:
    """Refuse a first sheet whose extent is beyond what capstat reads.

    Both measurements go through the workbook pandas already opened in
    openpyxl's streaming mode, i.e. before anything is materialised: that is
    the point. The sheet's own <dimension> element refuses an oversized sheet
    without reading it. Whoever wrote the file wrote that element, though, and a
    16 KB workbook declaring A1:A1501 with a cell in column XFD became a
    1500 x 16384 frame (787 MB). So the occupied extent is measured by streaming
    the sheet once as well, and either one over the budget refuses the sheet.
    """
    name = str(book.sheet_names[0])
    sheet = book.book[name]
    if sheet.max_row is not None and sheet.max_column is not None:
        _refuse_beyond_budget(name, sheet.max_row, sheet.max_column)
    _refuse_beyond_budget(name, *_occupied_extent(sheet))


def _refuse_beyond_budget(name: str, rows: int, cols: int) -> None:
    if cols > MAX_COLUMNS or rows * cols > MAX_CELLS:
        raise ValueError(
            f"The sheet {name!r} spans {cols} columns and {rows} rows, more than "
            f"capstat reads ({MAX_COLUMNS} columns, {MAX_CELLS} cells). A stray "
            "cell far to the right or far below the data widens the sheet: "
            "delete the unused columns and rows, save, and upload again."
        )


def read_frame(filename: str, raw: bytes) -> tuple[pd.DataFrame, list[Caveat]]:
    """The parsed table, plus what had to be detected to parse it."""
    name = filename.lower()

    if name.endswith(".csv"):
        return _read_csv(raw)

    if name.endswith((".xlsx", ".xlsm")):
        notes: list[Caveat] = []
        book = pd.ExcelFile(io.BytesIO(raw), engine="openpyxl")
        sheets = [str(sheet) for sheet in book.sheet_names]
        if len(sheets) > 1:
            notes.append(
                Caveat(
                    "ingest.sheet-selected",
                    f"The workbook holds {len(sheets)} sheets; only the first "
                    f"({sheets[0]!r}) was read.",
                )
            )
        _check_sheet_extent(book)
        frame = book.parse(sheets[0])
        # A number where a column name belongs means the sheet has no header row
        # and pandas has just spent its first measurement on the labels.
        if len(frame.columns) and all(
            isinstance(label, (int, float)) and not isinstance(label, bool)
            for label in frame.columns
        ):
            frame = book.parse(sheets[0], header=None)
            _name_by_position(frame)
            notes.append(_headerless_note())
        repaired, ambiguous = repair_decimal_commas(frame)
        if repaired:
            notes.append(_decimal_comma_note(repaired, ambiguous))
        return frame, notes

    raise UnsupportedFile(f"Unsupported file type: {filename!r}. Use .csv or .xlsx.")


@dataclass(frozen=True)
class Column:
    """One numeric column, with the position of every value it kept.

    ``rows[i]`` is the 0-based data row ``values[i]`` came from. Dropping the
    empty cells compacts ``values``, and a consumer that cuts subgroups from
    consecutive values then moves every boundary after a gap; the positions let
    it cut by row instead (T-0102 / CHART-2).
    """

    name: str
    values: list[float]
    rows: list[int]
    dropped_missing: int
    dropped_rows: list[int]


@dataclass(frozen=True)
class Extraction:
    """What a parsed table holds: numeric columns, ignored names, caveats."""

    n_rows: int
    columns: list[Column]
    ignored: list[str]
    warnings: list[Caveat]


_ROWS_SHOWN = 10


def _names_text(names: list[str]) -> str:
    """Column names for a message, cut short: 16,382 phantom names are 251 KB."""
    shown = ", ".join(names[:_NAMES_SHOWN])
    more = len(names) - _NAMES_SHOWN
    return f"{shown} and {more} more" if more > 0 else shown


def _is_date_or_flag(series: pd.Series) -> bool:
    """A datetime, timedelta or boolean column -- also a bool one with blanks."""
    if (
        pd.api.types.is_bool_dtype(series)
        or pd.api.types.is_datetime64_any_dtype(series)
        or pd.api.types.is_timedelta64_dtype(series)
    ):
        return True
    present = series.dropna()
    return bool(
        series.dtype == object
        and not present.empty
        and present.map(lambda v: isinstance(v, bool)).all()
    )


def _rows_text(rows: list[int]) -> str:
    """1-based data rows, the way a person counts them, capped for the eye."""
    shown = ", ".join(str(r + 1) for r in rows[:_ROWS_SHOWN])
    more = len(rows) - _ROWS_SHOWN
    return f"{shown} and {more} more" if more > 0 else shown


def extract_columns(frame: pd.DataFrame, notes: list[Caveat]) -> Extraction:
    """The numeric columns of ``frame``, and what was left out and why.

    One implementation for the HTTP endpoint and the CLI -- the two used to keep
    their own copy of "which columns and values", and the copies disagreed about
    what to report (API-9).

    What the caller is told, not just given:
    * non-numeric columns are ignored and named (so a mistyped column is visible);
    * missing cells are dropped per column, counted, and located by row (JSON
      cannot carry ``NaN``, and a silent drop would misstate the sample size);
    * what was *detected* while reading the file comes first, because it
      explains the column list below it.
    """
    columns: list[Column] = []
    ignored: list[str] = []
    not_measurements: list[str] = []
    warnings: list[Caveat] = list(notes)

    for name in frame.columns:
        series = frame[name]
        # A date is not a measurement however it converts: to_numeric turns it
        # into epoch ticks (the unit depends on the pandas version), and True/
        # False into 0/1 (API-7). Named separately from text so the reason is
        # the right one.
        if _is_date_or_flag(series):
            ignored.append(str(name))
            not_measurements.append(str(name))
            continue
        # A True among text would otherwise convert to 1 and pass as a reading.
        if series.dtype == object:
            series = series.map(lambda v: None if isinstance(v, bool) else v)
        numeric = pd.to_numeric(series, errors="coerce")
        # Neither is infinity: JSON writes it as null, inside a list[float]
        # (API-5). It is a cell that holds no measurement, like a blank.
        numeric = numeric.where(numeric.abs() != float("inf"))
        # A genuinely non-numeric column coerces entirely to NaN; ignore it.
        if numeric.notna().sum() == 0:
            ignored.append(str(name))
            continue
        keep = numeric.notna().to_numpy()
        positions = [int(i) for i in keep.nonzero()[0]]
        dropped_rows = [int(i) for i in (~keep).nonzero()[0]]
        columns.append(
            Column(
                name=str(name),
                values=[float(v) for v in numeric.to_numpy()[keep]],
                rows=positions,
                dropped_missing=len(dropped_rows),
                dropped_rows=dropped_rows,
            )
        )

    text_columns = [c for c in ignored if c not in not_measurements]
    if text_columns:
        warnings.append(
            Caveat(
                "ingest.non-numeric-columns-ignored",
                f"Ignored non-numeric column(s): {_names_text(text_columns)}.",
            )
        )
    if not_measurements:
        warnings.append(
            Caveat(
                "ingest.date-or-flag-columns-ignored",
                f"Ignored date, time or True/False column(s): "
                f"{_names_text(not_measurements)}. They are not measurements; "
                "to analyse one, convert it to numbers first.",
            )
        )
    for col in columns:
        if col.dropped_missing:
            warnings.append(
                Caveat(
                    "ingest.cells-dropped",
                    f"Column {col.name!r}: dropped {col.dropped_missing} "
                    f"missing, non-numeric or non-finite cell(s) at data row(s) "
                    f"{_rows_text(col.dropped_rows)}.",
                )
            )
    if not columns:
        warnings.append(
            Caveat("ingest.no-numeric-columns", "No numeric columns found.")
        )

    return Extraction(len(frame), columns, ignored, warnings)
