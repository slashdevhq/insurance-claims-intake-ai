"""Turn claim messages into one clear handover each, for a person. Reads your files, changes nothing, sends nothing.

    python3 intake/run.py
    python3 intake/run.py --messages messages.csv --existing open_claims.csv

Exit code: 0 the reader handled every message, 1 it failed on at least one (named in the report), 2 nothing ran.
Messages the urgent check can't be trusted on are named in the report too, but don't change the code.
"""
import argparse
from collections import Counter
from datetime import date
from pathlib import Path
import re
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flags import MAX_CHARS, UNSORTED, PERSON, QUEUE, URGENT, find_flags, instruction_spans, no_injury_spans, plain, queue_for, quoted_from, why_unreadable
from io_csv import DataError, load_csv
from reader import _EMAIL, _PHONE, _PROSE, FIELDS, NOT_STATED, READERS, SAYS_NONE, UNCLEAR, _labelled, after_other_person, candidates, check_detail, find_dates, squash, usable
from reply import SUBJECT, Draft, standard_body

DATA = Path(__file__).resolve().parent.parent / "data"
MESSAGE_COLUMNS = ("message_id", "channel", "received_at", "sender", "subject", "body")
EXISTING_COLUMNS = ("claim_id", "policy_number", "date_of_loss", "place", "contact_email")
ASK = ("policy_number", "date_of_loss", "place", "what_happened", "injuries")
ORDER = [URGENT, PERSON, UNSORTED]
UNSORTED_NOTE = "no urgent words recognized. The rules miss many, so a person still reads every message"
MEASURED = "In our own test with new made-up messages, 43 of 52 in a deliberately hard set and 7 of 30 in a plain set needed a person sooner but ended up here (intake/measure.py)"
_FRAUD = re.compile(r"fraud|suspici|suspect|scam|staged|fake|dishonest|credib|trust|risk|red.?flag|\bsiu\b|score|rating", re.I)
_FOR_OTHERS = re.compile(r"\b(?:my client|our client|on behalf of|our customer|your insured|your policyholder|attorney for|dispatch|our (?:crew|technicians?|team|shop))\b", re.I)


def name_of(field: str) -> str:
    return field.replace("_", " ")


def text_of(msg: dict) -> str:
    """The text every position refers to: the subject, a line break, then the body."""
    return f"{msg['subject']}\n{msg['body']}"


def fraud_hints(value) -> bool:
    """Looks inside dictionaries, lists, tuples and sets, at names and at values."""
    if isinstance(value, dict):
        return any(fraud_hints(k) or fraud_hints(v) for k, v in value.items())
    if isinstance(value, (list, tuple, set, frozenset)):
        return any(fraud_hints(v) for v in value)
    return isinstance(value, str) and bool(_FRAUD.search(value))


def check_reader_output(raw, text: str) -> tuple[dict, list[str]]:
    """Keep only details the message supports. What was refused is named but never repeated."""
    if not isinstance(raw, dict):
        raise ValueError("the reader didn't return a dictionary of details")
    details, notes = {}, []
    for field in FIELDS:
        value, a, b, problem = check_detail(field, raw.get(field), text)
        details[field] = (value, a, b)
        if problem:
            notes.append(f"{name_of(field)}: {problem}. Now '{value}'")
    extra = {k: v for k, v in raw.items() if k not in FIELDS}
    if extra:
        kind = "at least one looks like a judgement about the person" if fraud_hints(extra) else "no such details are allowed"
        notes.append(f"the reader added {len(extra)} thing(s) it wasn't asked for, not shown ({kind})")
    return details, notes


def things_to_check(msg: dict, text: str, details: dict, flags: list) -> list[str]:
    notes, seen = [], candidates(text)
    for field in ("policy_number", "date_of_loss", "place", "writer_name", "writer_email", "writer_phone"):
        values = {}
        for value, a, b in seen[field]:
            values.setdefault((value if value != UNCLEAR else squash(text[a:b])).casefold(), squash(text[a:b]))
        if len(values) > 1:
            notes.append(f"{len(values)} different answers for {name_of(field)}: {', '.join(values.values())}" + (". This may be more than one loss" if field != "writer_name" else ""))
    exact = ("policy_number", "date_of_loss", "writer_name", "writer_email", "writer_phone")  # a date inside "what happened" still counts as unused
    used = [(a, b) for f in exact for v, a, b in [*seen[f], details[f]] if v != NOT_STATED]
    free = lambda a, b: not any(a < y and b > x for x, y in used)
    loose = [text[a:b] for _, a, b in find_dates(text) if free(a, b)]
    loose += [m.group(0) for rx in (_PHONE, _EMAIL) for m in re.finditer(rx, text) if free(*m.span()) and sum(c.isdigit() or c == "@" for c in m.group(0)) and not find_dates(m.group(0))]
    loose += [m.group(1) for m in re.finditer(_PROSE["policy_number"], text) if free(*m.span(1))]
    if loose:
        notes.append("also in the message, not used because it isn't clear what or whose it is: " + ", ".join(dict.fromkeys(loose)))
    other = [squash(text[a:b]) for f in ("writer_name", "writer_phone", "writer_email", "policy_number", "place") for a, b in _labelled(f, usable(text)) if after_other_person(f, usable(text), a)]
    if other:
        notes.append("comes after a line about another person, so it may not be the writer's: " + ", ".join(dict.fromkeys(other)))
    if any(f.kind == "injury" and not f.quoted for f in flags) and no_injury_spans(plain(text)):
        notes.append("the message says nobody was hurt and also mentions an injury")
    if re.search(r"\b(?:another|second|separate|two|both) (?:\w+ )?(?:claims?|loss(?:es)?|accidents?|incidents?)\b", text, re.I):
        notes.append("the message may describe more than one loss")
    received = re.match(r"\d{4}-\d\d-\d\d", msg["received_at"].strip())
    day = details["date_of_loss"][0]
    try:
        if day not in (NOT_STATED, UNCLEAR) and date.fromisoformat(day) > date.fromisoformat(received.group(0)):
            notes.append(f"the date of loss ({day}) is after the day the message arrived ({received.group(0)})")
    except (AttributeError, ValueError):
        notes.append("couldn't check whether the date of loss is in the future: the received date isn't readable")
    attached = msg.get("attachments", "").strip()
    if details["photos"][0] != NOT_STATED and attached == "0" and re.search(r"attach|sent|enclos|includ", details["photos"][0], re.I):
        notes.append("the writer mentions sending photos, but there are no attachments")
    elif details["photos"][0] != NOT_STATED and not attached.isdigit():
        notes.append("couldn't check the photos: the number of attachments isn't given")
    if any(f.kind == "lawyer" for f in flags) or _FOR_OTHERS.search(text):
        notes.append("the writer may not be the customer")
    if quoted_from(text):
        notes.append("it includes an older email. Details weren't taken from that part")
    return notes


def _same(field: str, a: str, b: str) -> bool | None:
    """True or False when both are known, None when one isn't."""
    if not a.strip() or not b.strip() or {a, b} & {NOT_STATED, UNCLEAR}:
        return None
    key = (lambda v: re.sub(r"[\s-]", "", v).casefold()) if field == "policy_number" else (lambda v: re.sub(r"[\W_]+", " ", v).strip().casefold())
    return key(a) == key(b)


def related(mine: dict, others: list[dict]) -> list[str]:
    """Suggest records about the same loss, with the reasons for and against. Never joins anything."""
    out = []
    for o in others:
        match = {f: _same(f, mine[f], o[f]) for f in ("policy_number", "date_of_loss", "place", "contact_email")}
        same, different = [name_of(f) for f, v in match.items() if v], [name_of(f) for f, v in match.items() if v is False]
        unknown = [name_of(f) for f, v in match.items() if v is None]
        why = "Same " + ", ".join(same) + (f". Different {', '.join(different)}" if different else "") + (f". Can't compare {', '.join(unknown)}" if unknown else "")
        if match["policy_number"] and (match["date_of_loss"] is False or match["place"] is False):
            out.append(f"{o['id']} may be a SEPARATE loss on the same policy. {why}")
        elif match["date_of_loss"] is not False and match["place"] is not False and len(same) >= 2:
            out.append(f"{o['id']} may be about the same loss. A person decides. {why}")
        elif match["policy_number"]:
            out.append(f"{o['id']} has the same policy number, but there isn't enough to compare. A person decides. {why}")
        else:
            continue
        if match["contact_email"] is False:
            out[-1] += ". Different people wrote: don't pass one person's details to the other"
    return out


def make_draft(msg: dict, details: dict) -> Draft:
    """A fixed receipt that repeats nothing from the message. It goes to the sender, or a person picks."""
    sender, stated = msg["sender"].strip(), details["writer_email"][0]
    clear = re.fullmatch(_EMAIL, sender) and stated in (NOT_STATED, sender)
    ask = [f for f in ASK if details[f][0] in (NOT_STATED, UNCLEAR)]
    return Draft(msg["message_id"], sender if clear else "", SUBJECT, standard_body(ask))


def hand_over(msg: dict, reader) -> dict:
    """The urgent check comes first and doesn't depend on the reader, so a broken reader can't hide anything."""
    text = text_of(msg)
    flags, unreadable, orders = find_flags(text), why_unreadable(msg["subject"], msg["body"]), bool(instruction_spans(text))
    h = {"id": msg["message_id"], "msg": msg, "flags": flags, "unreadable": unreadable, "orders": orders, "error": "", "refused": [], "check": [],
         "queue": queue_for(flags, unreadable, orders), "draft": None, "details": {f: (NOT_STATED, 0, 0) for f in FIELDS}}
    if len(text) > MAX_CHARS:
        return h
    try:
        h["details"], h["refused"] = check_reader_output(reader(text, msg["received_at"]), text)
        h["check"] = things_to_check(msg, text, h["details"], flags)
    except (Exception, SystemExit) as err:
        h["error"] = type(err).__name__
        h["queue"] = min(h["queue"], PERSON, key=ORDER.index)
    if h["queue"] == UNSORTED:
        h["draft"] = make_draft(msg, h["details"])
    return h


def process(messages: list[dict], existing: list[dict], reader) -> list[dict]:
    """One handover for every message, urgent ones first, then in the order they arrived."""
    handovers = [hand_over(m, reader) for m in messages]
    keys = [{"id": h["id"], "contact_email": h["msg"]["sender"], **{f: h["details"][f][0] for f in ("policy_number", "date_of_loss", "place")}} for h in handovers]
    old = [{"id": c["claim_id"], **{k: c[k] for k in EXISTING_COLUMNS[1:]}} for c in existing]
    for h, mine in zip(handovers, keys):
        h["related"] = related(mine, old + [k for k in keys if k is not mine])
    return sorted(handovers, key=lambda h: (ORDER.index(h["queue"]), h["msg"]["received_at"], h["id"]))


def show(text: str) -> str:
    """Make hidden characters visible, so a message can't disguise itself in the report."""
    return "".join(f"\\u{ord(c):04x}" if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Co", "Cs") and c != "\t" else c for c in text)


def where(text: str, pos: int) -> str:
    line = text.count("\n", 0, pos)
    col = pos - (text.rfind("\n", 0, pos) + 1) + 1
    return f"subject, character {col}" if line == 0 else f"line {line}, character {col}"


def format_handover(number: int, h: dict) -> list[str]:
    msg, text = h["msg"], text_of(h["msg"])
    lines = [f"[{number}] {h['queue']}  {show(h['id'])}  ({show(msg['channel'])}, {show(msg['received_at'])})"]
    reasons = [f'{f.kind}{" (in an older quoted email)" if f.quoted else ""}: "{show(squash(f.quote))[:200]}"' for f in sorted(h["flags"], key=lambda f: ORDER.index(QUEUE[f.kind]))]
    reasons += [f"couldn't check for urgent words properly: {h['unreadable']}"] if h["unreadable"] else []
    reasons += ["contains text that looks like orders to a computer. Read all of it"] if h["orders"] else []
    reasons += [f"the reader failed ({h['error']}), so no details were taken"] if h["error"] else []
    lines += [f"  Why: {r}" for r in reasons or [UNSORTED_NOTE]]
    lines += [f"  Related: {show(r)}" for r in h["related"]] + [f"  Check: {show(c)}" for c in h["check"]] + [f"  Refused: {r}" for r in h["refused"]]
    lines.append("  Details, each with the exact words:")
    for field, (value, a, b) in h["details"].items():
        source = f'  <- "{show(squash(text[a:b]))}"' if value != squash(text[a:b]) else ""
        lines.append(f"    {name_of(field)}: {show(value)}" + (f"{source}  [{where(text, a)}]" if b else ""))
    lines += ["  Original message, complete:", f"    From: {show(msg['sender'])}", f"    Subject: {show(msg['subject'])}", f"    Attachments: {show(msg.get('attachments', '') or 'not given')}"]
    lines += [f"    | {show(line)}" for line in msg["body"].split("\n")]
    if d := h["draft"]:
        lines += [f"  Reply draft: {d.status()}", f"    To: {show(d.to) or '(a person chooses)'}"] + [f"    > {show(line)}" for line in d.body.split("\n") if line]
    else:
        lines.append("  Reply draft: none. A person answers this one.")
    return lines + [""]


def format_report(handovers: list[dict], reader_name: str, notes: list[str] = ()) -> str:
    count, failed = Counter(h["queue"] for h in handovers), [h["id"] for h in handovers if h["error"]]
    unsure = [h["id"] for h in handovers if h["unreadable"]]
    lines = [f"Reader: {reader_name}. These are word rules. No AI ran.", *notes,
             f"Messages: {len(handovers)}. {count[URGENT]} URGENT (injury, danger or child), {count[PERSON]} PERSON (straight to a person), {count[UNSORTED]} UNSORTED",
             f"UNSORTED means: {UNSORTED_NOTE}. {MEASURED}.",
             f"Reader failed on: {', '.join(map(show, failed)) or 'none'}", f"Urgent check can't be trusted on: {', '.join(map(show, unsure)) or 'none named, but see what UNSORTED means'}", ""]
    for number, h in enumerate(handovers, 1):
        lines += format_handover(number, h)
    return "\n".join(lines)


def safe_output() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Prepare claim messages for a person. Nothing is decided or sent.")
    p.add_argument("--messages", type=Path, help="CSV of messages (default: the made-up demo)")
    p.add_argument("--existing", type=Path, help="CSV of open claims, for duplicate suggestions")
    p.add_argument("--reader", choices=tuple(READERS), default="rules")
    p.add_argument("--ignore-columns", default="", help="comma-separated columns in --messages that may be left out")
    args = p.parse_args(argv)
    safe_output()
    ignore = [c.strip() for c in args.ignore_columns.split(",") if c.strip()]
    existing_path = args.existing or (None if args.messages else DATA / "existing_claims.csv")
    try:
        messages = load_csv(args.messages or DATA / "messages.csv", MESSAGE_COLUMNS, ("attachments",), ignore)
        existing = load_csv(existing_path, EXISTING_COLUMNS, unique="claim_id") if existing_path else []
    except DataError as err:
        print(f"Nothing was checked. {err}", file=sys.stderr)
        return 2
    notes = [] if args.messages else ["Demo: every person, policy and claim here is made up."]
    notes += [] if existing_path else ["Open claims: couldn't compare, because no --existing file was given. Only messages in this file were compared."]
    notes += [f"Columns left out because you said so: {', '.join(ignore)}"] if ignore else []
    handovers = process(messages, existing, READERS[args.reader])
    print(format_report(handovers, args.reader, notes))
    return 1 if any(h["error"] for h in handovers) else 0


if __name__ == "__main__":
    raise SystemExit(main())
