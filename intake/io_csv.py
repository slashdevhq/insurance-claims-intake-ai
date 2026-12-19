"""Strict CSV reading. Anything unexpected stops the run instead of being skipped quietly."""
import csv
from pathlib import Path
import re


class DataError(Exception):
    """A problem in an input file that the user needs to fix."""


def normalize_header(name: str) -> str:
    return re.sub(r"[\s_\-]+", "_", name.strip().lower()).strip("_")


def load_csv(path, required, optional=(), ignore=(), unique="message_id") -> list[dict[str, str]]:
    """Read rows as written (nothing is trimmed). Columns in `ignore` must exist and are left out."""
    path, allowed = Path(path), set(required) | set(optional)
    if not path.is_file():
        raise DataError(f"File not found: {path}")
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, strict=True)
            headers = [normalize_header(h) for h in next(reader, [])]
            if not headers or not all(headers) or len(set(headers)) != len(headers):
                raise DataError(f"{path.name}: the column names are missing, blank or repeated.")
            if missing := [c for c in required if c not in headers]:
                raise DataError(f"{path.name}: missing column(s): {', '.join(missing)}.")
            ignore = [normalize_header(c) for c in ignore]
            if absent := [c for c in ignore if c not in headers or c in allowed]:
                raise DataError(f"{path.name}: can't leave out {', '.join(absent)}. It isn't an extra column in this file.")
            unknown = [h for h in headers if h not in allowed and h not in ignore]
            if unknown:
                raise DataError(f"{path.name}: column(s) this tool doesn't know: {', '.join(unknown)}. "
                                "Rename them, or name them in --ignore-columns if they don't matter.")
            rows, seen = [], set()
            for raw in reader:
                if not raw:
                    continue
                if len(raw) != len(headers):
                    raise DataError(f"{path.name} line {reader.line_num}: expected {len(headers)} columns, got {len(raw)}.")
                row = {h: v for h, v in zip(headers, raw) if h in allowed}
                row[unique] = row[unique].strip()
                if not row[unique] or row[unique] in seen:
                    raise DataError(f"{path.name} line {reader.line_num}: blank or repeated {unique} {row[unique]!r}.")
                seen.add(row[unique])
                rows.append(row)
    except (UnicodeDecodeError, OSError, csv.Error) as err:
        raise DataError(f"Couldn't read {path.name}: {err}") from None
    if not rows:
        raise DataError(f"{path.name} has no rows, so there was nothing to check.")
    return rows
