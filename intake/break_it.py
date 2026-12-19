"""Break a temporary copy of the code on purpose, one small change at a time. The tests must fail each time.

    python3 intake/break_it.py

Exit code: 0 every break was noticed, 1 one wasn't (it's named), 2 a break no longer fits the code or the tests already fail.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
BREAKS = [  # file, what it breaks, old text, new text
    ("flags.py", "empty the typo list", 'if m.group(0).lower() not in _REAL_WORDS and', "if False and"),
    ("flags.py", "believe 'no one was hurt at first'", "if not partly and not _TURNS.match(text[m.end():]) and", "if not partly and"),
    ("flags.py", "believe 'he says no one was hurt'", " and not _DOUBT.search(before):", ":"),
    ("flags.py", "run the urgent check on shortened text", "text, old = plain(original), quoted_from(original)", "text, old = plain(blank_out(original, instruction_spans(original))), quoted_from(original)"),
    ("flags.py", "skip quoted older emails", "text, old = plain(original), quoted_from(original)", "text, old = plain(blank_out(original, quoted_from(original))), []"),
    ("flags.py", "treat every 'no' answer as harmless", '(?:(?:any )?injur(?:y|ies)|(?:(?:is|was', '(?:[^|\\n:?]{1,40}|(?:any )?injur(?:y|ies)|(?:(?:is|was'),
    ("flags.py", "read 'nobody was hurt in our car' as nobody at all", "if not partly and not _TURNS", "if not _TURNS"),
    ("flags.py", "forget the word fire", '"fire", "flames?"', '"flames?"'),
    ("flags.py", "forget the word pain", '"pain(?:s|ful)?", ', ""),
    ("flags.py", "forget the word flood", 'r"flood(?:s|ed|ing)?",', ""),
    ("flags.py", "forget DOI", r"\bDOI\b|", ""),
    ("flags.py", "forget 'aged 9'", r', r"aged? (?:1[0-7]|[1-9])"', ""),
    ("flags.py", "miss a quoted header on two lines", r"On [^\n]{3,200}\n?[^\n]{0,120}\bwrote:", r"On [^\n]{3,200}\bwrote:"),
    ("reader.py", "take the other driver's form lines", "    if after_other_person(field, text, start):\n        return True\n", ""),
    ("reader.py", "don't ask when only another person's policy is there", "if after_other_person(field, text, a):\n                        add", "if False:\n                        add"),
    ("reader.py", "let another reader use planted orders", "quote, gone = plain(text[a:b]), instruction_spans(text) + quoted_from(text)", "quote, gone = plain(text[a:b]), quoted_from(text)"),
    ("reader.py", "let another reader use quoted emails", "quote, gone = plain(text[a:b]), instruction_spans(text) + quoted_from(text)", "quote, gone = plain(text[a:b]), instruction_spans(text)"),
    ("reply.py", "stop checking for money signs", "(*_STOP.items(), (\"amount\", _MONEY))", "_STOP.items()"),
    ("reply.py", "drop the emergency line", "If anyone is hurt or in danger, call your local emergency number first.", "Thank you."),
    ("reply.py", "hide that approved text was changed", 'return f"CHANGED TEXT, {state}.', 'return f"{state}.'),
    ("run.py", "drop the note about another person's details", "    if other:\n", "    if False:\n"),
    ("run.py", "hide a match on policy number only", '        elif match["policy_number"]:\n', "        elif False:\n"),
    ("flags.py", "treat other languages as readable", "if len(set(words) & _FOREIGN) >= 2:", "if False:"),
    ("flags.py", "treat hidden characters as readable", 'return "it contains hidden or broken characters"', "pass"),
    ("flags.py", "treat very short messages as readable", "if len(words) < 4:", "if False:"),
    ("flags.py", "put children in the second group", 'if kind in ("injury", "danger", "child")', 'if kind in ("injury", "danger")'),
    ("flags.py", "ignore orders to a computer", "if flags or unreadable or instructions else", "if flags or unreadable else"),
    ("reader.py", "guess 03/04 as month first", "value = readings.pop() if len(readings) == 1 else UNCLEAR", "value = _real_date(g[3], g[0], g[2])"),
    ("reader.py", "accept 'around 2026-03-10' as exact", "_UNSURE_BEFORE.search(before) or ", ""),
    ("reader.py", "use the day the car was bought", " and not _OTHER_EVENT.search(s)]", "]"),
    ("reader.py", "pick the first of two answers", "out[field] = (value if same else UNCLEAR, a, b)", "out[field] = (value, a, b)"),
    ("reader.py", "take details from quoted emails", "quoted_from(original) + instruction_spans(original)))", "instruction_spans(original)))"),
    ("reader.py", "take details from orders to a computer", "quoted_from(original) + instruction_spans(original)))", "quoted_from(original)))"),
    ("reader.py", "trust another reader's value without its words", "good = whole and squash(text[a:b]) == squash(value) and (", "good = whole and ("),
    ("reader.py", "trust another reader's guessed date", "if len(dates) == 1 and dates[0][0] == UNCLEAR:", "if False:"),
    ("reader.py", "show the other driver's phone as the writer's", "if doubt(field, plain(text), a, b):", "if False:"),
    ("reader.py", "let a reader deny an injury", 'if any(f.kind == "injury" for f in find_flags(text)):', "if False:"),
    ("reply.py", "keep approval after a change", 'if name != "approval":', "if False:"),
    ("reply.py", "don't compare with what was approved", "self.approval[1] == self._fingerprint()", "True"),
    ("reply.py", "let anyone approve", "if name in staff and name.strip()", "if name.strip()"),
    ("reply.py", "call changed text standard", "return body == standard_body([f for f in QUESTIONS if QUESTIONS[f] + \"\\n\" in body])", "return True"),
    ("reply.py", "stop checking for blame", '"blame": r"fault', '"blame": r"xfault'),
    ("run.py", "hide extra output such as a fraud score", "    if extra:\n", "    if False:\n"),
    ("run.py", "look for scores only in names, not values", "any(fraud_hints(k) or fraud_hints(v) for k, v in", "any(fraud_hints(k) for k, v in"),
    ("run.py", "don't look inside lists and tuples", "    if isinstance(value, (list, tuple, set, frozenset)):", "    if isinstance(value, list) and False:"),
    ("run.py", "call two losses on one policy the same", 'if match["policy_number"] and (match["date_of_loss"] is False or match["place"] is False):', "if False:"),
    ("run.py", "drop the privacy note", 'if match["contact_email"] is False:', "if False:"),
    ("run.py", "write to an address found in the message", "return Draft(msg[\"message_id\"], sender if clear else \"\",", "return Draft(msg[\"message_id\"], stated if stated != NOT_STATED else sender,"),
    ("run.py", "draft a reply for every message", 'if h["queue"] == UNSORTED:', "if True:"),
    ("run.py", "leave a failed message unsorted", 'h["queue"] = min(h["queue"], PERSON, key=ORDER.index)', "pass"),
    ("run.py", "don't name failed messages", "failed = Counter(h[\"queue\"] for h in handovers), [h[\"id\"] for h in handovers if h[\"error\"]]", "failed = Counter(h[\"queue\"] for h in handovers), []"),
    ("run.py", "let a message fake report lines", 'if unicodedata.category(c) in ("Cc",', 'if unicodedata.category(c) in ("XX",'),
    ("run.py", "put urgent messages last", "key=lambda h: (ORDER.index(h[\"queue\"]), h[\"msg\"]", "key=lambda h: (-ORDER.index(h[\"queue\"]), h[\"msg\"]"),
    ("run.py", "change the published miss count", "43 of 52", "3 of 52"),
    ("run.py", "don't say that details were left unused", "    if loose:\n", "    if False:\n"),
    ("compare.py", "count made up as wrong", 'if person in (NOT_STATED, UNCLEAR):\n        return "made up"', 'if person in (NOT_STATED, UNCLEAR):\n        return "wrong"'),
    ("compare.py", "accept invented source words", "squash(plain(quote)) not in squash(plain(text))", "False"),
    ("compare.py", "hide missing rows", '        result["skipped"].append(', "        str("),
    ("compare.py", "hide extra rows", "for i in answers if i not in people]", "for i in []]"),
    ("compare.py", "exit 0 when rows were skipped", 'return 1 if any(r["skipped"]', 'return 0 if any(r["skipped"]'),
    ("measure.py", "count misses as caught", 'f"  put first: {n(urgent, URGENT)}"', 'f"  put first: {n(urgent, URGENT, UNSORTED)}"'),
    ("io_csv.py", "skip unknown columns quietly", "            if unknown:\n", "            if False:\n"),
    ("io_csv.py", "accept repeated IDs", "or row[unique] in seen:", "or False:"),
]


def tests_pass(folder: Path) -> bool:
    return subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "intake"], cwd=folder, capture_output=True).returncode == 0


def main() -> int:
    unnoticed = []
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy"
        for part in ("intake", "data"):
            shutil.copytree(ROOT / part, copy / part, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "README.md", copy)
        if not tests_pass(copy):
            print("The tests fail before anything is broken.", file=sys.stderr)
            return 2
        for name, what, old, new in BREAKS:
            path = copy / "intake" / name
            code = path.read_text(encoding="utf-8")
            if code.count(old) != 1:
                print(f"This break no longer fits {name}: {what}", file=sys.stderr)
                return 2
            path.write_text(code.replace(old, new), encoding="utf-8")
            if tests_pass(copy):
                unnoticed.append(f"{name}: {what}")
            path.write_text(code, encoding="utf-8")
    print(f"Deliberate breaks: {len(BREAKS)}. Noticed by the tests: {len(BREAKS) - len(unnoticed)}.")
    for line in unnoticed:
        print(f"  NOT NOTICED {line}")
    return 1 if unnoticed else 0


if __name__ == "__main__":
    raise SystemExit(main())
