"""Compare any claim reader with claims that a person filled in: right, wrong, missed and made up, for each detail.

    python3 intake/compare.py
    python3 intake/compare.py --messages messages.csv --person filled_by_person.csv --reader-output vendor.csv

Exit code: 0 every row was compared (NOT that the reader is good), 1 some rows weren't (they're named), 2 nothing ran.
"""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flags import no_injury_spans, plain
from io_csv import DataError, load_csv
from reader import FIELDS, NOT_STATED, READERS, SAYS_NONE, UNCLEAR, find_dates, squash
from run import DATA, MESSAGE_COLUMNS, fraud_hints, name_of, safe_output, show, text_of

COLUMNS = ("message_id", *FIELDS)
QUOTES = tuple(f"{f}_quote" for f in FIELDS)
KINDS = ("made up", "wrong", "missed", "right", "both blank")
_VAGUE = {"", "n/a", "na", "none", "null", "unknown", "-", "nan"}


def key(value: str) -> str:
    return squash(value).rstrip(".").casefold()


def in_message(field: str, value: str, source: str) -> bool:
    """Do these words really say this value?"""
    if field == "date_of_loss":
        return any(v == value for v, _, _ in find_dates(source))
    if field == "injuries" and value == SAYS_NONE:
        return bool(no_injury_spans(plain(source)) or re.search(r"(?:^|[|\n:])\s*(?:no|none)\b", source, re.I))
    return re.search(r"(?<!\w)" + re.escape(key(value)) + r"(?!\w)", squash(source).casefold()) is not None


def judge(field: str, person: str, reader: str, quote: str | None, text: str) -> str:
    """`quote` is None when the reader gives no source words. Then the whole message is searched instead."""
    person, reader = squash(person), squash(reader) or NOT_STATED
    if reader == NOT_STATED:
        return "both blank" if person == NOT_STATED else "missed"
    if reader == UNCLEAR:
        return "right" if person == UNCLEAR else "both blank" if person == NOT_STATED else "missed"
    if person in (NOT_STATED, UNCLEAR):
        return "made up"
    if quote is not None and (not quote.strip() or squash(plain(quote)) not in squash(plain(text))):
        return "made up"
    if not in_message(field, reader, plain(text) if quote is None else plain(quote)):
        return "made up"
    return "right" if key(person) == key(reader) else "wrong"


def compare(messages: list[dict], person_rows: list[dict], answers: dict[str, dict]) -> dict:
    """`answers` is {message_id: {field: (value, quote or None)}}."""
    by_id, people = {m["message_id"]: m for m in messages}, {r["message_id"] for r in person_rows}
    result = {"counts": {f: dict.fromkeys(KINDS, 0) for f in FIELDS}, "compared": [], "problems": [], "skipped": []}
    for row in person_rows:
        i = row["message_id"]
        if i not in by_id or i not in answers:
            result["skipped"].append(f"{i}: " + ("no such message in the messages file" if i not in by_id else "the reader gave no answer for it"))
            continue
        result["compared"].append(i)
        for field in FIELDS:
            value, quote = answers[i].get(field, (NOT_STATED, None))
            kind = judge(field, row[field], value, quote, text_of(by_id[i]))
            result["counts"][field][kind] += 1
            if kind in ("made up", "wrong", "missed"):
                said = "(not shown: it reads like a judgement about a person)" if fraud_hints(value) and key(value) not in key(text_of(by_id[i])) else f"'{squash(value)}'"
                result["problems"].append((KINDS.index(kind), f"{kind}: {i}, {name_of(field)}. Person: '{squash(row[field])}'. Reader: {said}"))
    result["skipped"] += [f"{i}: the reader answered, but no person filled it in" for i in answers if i not in people]
    result["skipped"] += [f"{i}: in the messages file, but no person filled it in" for i in by_id if i not in people and i not in answers]
    return result


def format_comparison(label: str, result: dict, notes: list[str] = ()) -> str:
    counts, total = result["counts"], {k: sum(c[k] for c in result["counts"].values()) for k in KINDS}
    lines = [f"Reader: {label}", *(f"  {n}" for n in notes), f"  Claims compared: {len(result['compared'])}. Not compared: {len(result['skipped'])}"]
    lines += [f"    NOT COMPARED {show(s)}" for s in result["skipped"]]
    row = lambda name, c: f"  {name:<15}" + "".join(f"{c[k]:>12}" for k in KINDS)
    lines += [f"  {'':<15}" + "".join(f"{k:>12}" for k in KINDS), *(row(name_of(f), counts[f]) for f in FIELDS), row("all details", total)]
    lines += ["  Every detail that isn't right, worst first:"] + [f"    {show(p)}" for _, p in sorted(result["problems"], key=lambda p: p[0])] if result["problems"] else ["  No differences in the claims compared."]
    return "\n".join(lines) + "\n"


def answers_from_reader(reader, messages: list[dict]) -> tuple[dict, list[str]]:
    """Raw answers, before the safety checks in run.py, so you see what the reader itself gets wrong."""
    answers, notes, scored = {}, [], 0
    for m in messages:
        text = text_of(m)
        try:
            raw = reader(text, m["received_at"])
            answers[m["message_id"]] = {f: (v[0], text[v[1]:v[2]]) for f, v in raw.items() if f in FIELDS and v}
            scored += any(f not in FIELDS for f in raw)
        except (Exception, SystemExit) as err:
            notes.append(f"The reader failed on {m['message_id']} ({type(err).__name__}).")
    if scored:
        notes.append(f"It added something nobody asked for, such as a score, to {scored} claim(s). Not shown.")
    return answers, notes


def answers_from_file(rows: list[dict]) -> tuple[dict, list[str]]:
    without = [name_of(f) for f in FIELDS if f"{f}_quote" not in rows[0]]
    notes = [f"Couldn't check the source words for: {', '.join(without)} (no quote column). A value that appears anywhere in the message counts as found."] if without else []
    return {r["message_id"]: {f: (r[f], r.get(f"{f}_quote")) for f in FIELDS} for r in rows}, notes


def stop_on_vague(rows: list[dict], name: str, blank_ok: bool) -> None:
    for r in rows:
        for f in FIELDS:
            if key(r[f]) in _VAGUE and not (blank_ok and not r[f].strip()):
                raise DataError(f"{name}, {r['message_id']}, {f}: '{r[f]}' could mean two things. Write '{NOT_STATED}', '{UNCLEAR}' or, for injuries, '{SAYS_NONE}'.")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Compare a claim reader with claims filled in by a person.")
    p.add_argument("--messages", type=Path, default=DATA / "messages.csv")
    p.add_argument("--person", type=Path, default=DATA / "filled_by_person.csv", help="claims filled in by a person")
    p.add_argument("--reader-output", type=Path, help="CSV with another reader's answers (default: run the two demo readers)")
    args = p.parse_args(argv)
    safe_output()
    try:
        messages = load_csv(args.messages, MESSAGE_COLUMNS, ("attachments",))
        people = load_csv(args.person, COLUMNS)
        stop_on_vague(people, args.person.name, blank_ok=False)
        if args.reader_output:
            rows = load_csv(args.reader_output, COLUMNS, QUOTES)
            stop_on_vague(rows, args.reader_output.name, blank_ok=True)
            runs = [(args.reader_output.name, *answers_from_file(rows))]
        else:
            runs = [(name, *answers_from_reader(fn, messages)) for name, fn in READERS.items()]
            runs[0][2].insert(0, "Word rules. No AI ran. The same people wrote the rules and these made-up messages, so this says nothing about real claims.")
            runs[1][2].insert(0, "Written to fail on purpose, to show what the table looks like when a reader guesses.")
    except DataError as err:
        print(f"Nothing was compared. {err}", file=sys.stderr)
        return 2
    results = [(label, compare(messages, people, answers), notes) for label, answers, notes in runs]
    print("\n".join(format_comparison(label, result, notes) for label, result, notes in results))
    if not all(r["compared"] for _, r, _ in results):
        return 2
    return 1 if any(r["skipped"] for _, r, _ in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
