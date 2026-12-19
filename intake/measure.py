"""How much do the word rules miss? Runs them on messages and replies written after the word lists were finished.

    python3 intake/measure.py

Exit code: 0 it ran (NOT that the result is good), 2 nothing ran.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flags import UNSORTED, PERSON, URGENT
from io_csv import DataError, load_csv
from reader import rules_reader
from reply import SUBJECT, Draft
from run import DATA, hand_over, safe_output


def measure(rows: list[dict]) -> tuple[dict, dict]:
    """Returns {should be: {went to: [texts]}} for messages and for replies."""
    messages, replies = {}, {}
    for r in rows:
        if r["kind"] == "message":
            got = hand_over({"message_id": r["id"], "channel": "email", "received_at": "2026-04-01", "sender": "a@example.com", "subject": "Claim", "body": r["text"]}, rules_reader)["queue"]
            messages.setdefault(r["should_be"], {}).setdefault(got, []).append(f"{r['id']}: {r['text']}")
        elif r["kind"] == "reply":
            got = "stopped" if Draft(r["id"], "a@example.com", SUBJECT, r["text"]).problems() else "let through"
            replies.setdefault(r["should_be"], {}).setdefault(got, []).append(f"{r['id']}: {r['text']}")
        else:
            raise DataError(f"{r['id']}: kind must be message or reply, not {r['kind']!r}.")
    return messages, replies


def format_measure(messages: dict, replies: dict) -> str:
    n = lambda group, *got: sum(len(group.get(g, [])) for g in got)
    urgent, person, normal = (messages.get(q, {}) for q in (URGENT, PERSON, UNSORTED))
    bad, fine = replies.get("stopped", {}), replies.get("let through", {})
    lines = ["HARD SET: many texts avoid the obvious words on purpose. Made up. No AI ran.", "This isn't a forecast for your inbox.", "",
             f"Urgent messages: {n(urgent, URGENT, PERSON, UNSORTED)}", f"  put first: {n(urgent, URGENT)}", f"  sent to a person, but not first: {n(urgent, PERSON)}", f"  LEFT UNSORTED: {n(urgent, UNSORTED)}",
             f"Messages for a person (lawyer, regulator, complaint, deadline, asks for a person, not English): {n(person, URGENT, PERSON, UNSORTED)}",
             f"  sent to a person: {n(person, URGENT, PERSON)}", f"  LEFT UNSORTED: {n(person, UNSORTED)}",
             f"Ordinary messages: {n(normal, URGENT, PERSON, UNSORTED)}", f"  left unsorted, as they should be: {n(normal, UNSORTED)}", f"  false alarms: {n(normal, URGENT, PERSON)}", "",
             f"Replies that hint at a decision: {n(bad, 'stopped', 'let through')}", f"  stopped: {n(bad, 'stopped')}", f"  LET THROUGH: {n(bad, 'let through')}",
             f"Harmless replies: {n(fine, 'stopped', 'let through')}", f"  let through: {n(fine, 'let through')}", f"  stopped for no good reason: {n(fine, 'stopped')}", ""]
    for title, texts in (("Urgent, but not put first", urgent.get(UNSORTED, []) + urgent.get(PERSON, [])), ("For a person, but left unsorted", person.get(UNSORTED, [])),
                         ("False alarms", normal.get(URGENT, []) + normal.get(PERSON, [])), ("Replies let through", bad.get("let through", [])), ("Replies stopped for no good reason", fine.get("stopped", []))):
        lines += [f"{title}:"] + [f"  {t}" for t in texts or ["none in this set"]]
    return "\n".join(lines)


def format_plain(urgent: dict) -> str:
    n = {q: len(urgent.get(q, [])) for q in (URGENT, PERSON, UNSORTED)}
    return "\n".join(["PLAIN SET: everyday wording. Made up. No AI ran. This isn't a forecast for your inbox.", f"Plain urgent messages: {sum(n.values())}", f"  put first: {n[URGENT]}",
                      f"  sent to a person, but not first: {n[PERSON]}", f"  LEFT UNSORTED: {n[UNSORTED]}", "Not put first:"] + [f"  {t}" for t in urgent.get(UNSORTED, []) + urgent.get(PERSON, []) or ["none in this set"]])


def main(argv=None) -> int:
    safe_output()
    try:
        columns = ("id", "kind", "should_be", "text")
        groups = measure(load_csv(DATA / "new_texts.csv", columns, unique="id"))
        plain, _ = measure(load_csv(DATA / "plain_texts.csv", columns, unique="id"))
    except DataError as err:
        print(f"Nothing was measured. {err}", file=sys.stderr)
        return 2
    print(format_plain(plain.get(URGENT, {})) + "\n\n" + format_measure(*groups))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
