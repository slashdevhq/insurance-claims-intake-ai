"""A stand-in claim reader made of plain word rules (no AI), and the checks every reader's answers must pass.

A reader takes (text, received_at) and returns {field: (value, start, end)}, where text[start:end] is the
exact source. Leave a field out, or return None, when the message doesn't state it.
"""
from datetime import date
from functools import lru_cache
import re

from flags import blank_out, find_flags, instruction_spans, no_injury_spans, plain, quoted_from, sentence_at

NOT_STATED, UNCLEAR, SAYS_NONE = "not stated", "unclear", "writer says none"
FIELDS = ("policy_number", "date_of_loss", "place", "what_happened", "writer_name", "writer_email", "writer_phone", "injuries", "photos")

_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_DATES = (
    ("ymd", re.compile(r"(?<![\d-])(\d{4})-(\d\d?)-(\d\d?)(?![\d-])")),
    ("mdy", re.compile(rf"\b{_MON} (\d\d?)(?:st|nd|rd|th)?(?:,? (\d{{4}}))?\b", re.I)),
    ("dmy", re.compile(rf"\b(\d\d?)(?:st|nd|rd|th)? (?:of )?{_MON}(?:,? (\d{{4}}))?\b", re.I)),
    ("numeric", re.compile(r"(?<![\d/.-])(\d\d?)([/.-])(\d\d?)\2(\d{4}|\d\d)(?![\d/-])")),
    ("vague", re.compile(rf"(?<![\d/.-])\d\d?/\d\d?(?![\d/])|\b{_MON} \d{{4}}\b|\b(?:today|tonight|yesterday|last (?:night|week|month|{_DAY})|this (?:morning|afternoon|evening|week)"
                         rf"|{_DAY}|the other day|(?:\w+ |a couple of )(?:days?|weeks?|months?) ago)\b", re.I)),
)
_LOSS = re.compile(r"\b(?:hit|struck|crash\w*|collid\w*|collision|burst|leak\w*|fell|crack\w*|scrap\w*|slipped|burn\w*|flood\w*|broken?|stolen?|damag\w*|happened|occurred|rear-ended|backed into|blew|tore|smashed|accident)\b", re.I)
_OTHER_EVENT = re.compile(r"\b(?:bought|purchased|renew\w*|inspect\w*|report\w*|appointment|install\w*|repair\w*|replaced|born|expir\w*|deadline|respon\w*|reply|received|called|quote|sale|sold)\b", re.I)
_SOMEONE_ELSE = re.compile(r"\b(?:other|their|his|her|old|previous|former|expired|neighbou?r'?s?|witness|tow|shop'?s?|garage|contractor'?s?|agent'?s?|adjuster'?s?|lawyer'?s?|attorney'?s?|landlord'?s?|tenant'?s?|driver'?s?|(?:that|who|which) hit|hit (?:me|us|my|our))\b", re.I)
_ABOUT_OTHER = re.compile(r"\b(?:(?:other|second|third|at-fault) (?:driver|party|vehicle|car|person|side|motorist|owner|insured)|witness(?:es)?|(?:he|she|they) (?:gave|sent|told) (?:me|us)|gave (?:me|us) (?:his|her|their)"
                          r"|(?:his|her|their) (?:details|info\w*|insurance|contact|number|phone|policy|name))\b", re.I)
_MY_DETAILS = re.compile(r"\b(?:my|our) (?:own )?(?:details|info\w*|contact|name|policy|phone|number|mobile|cell|e-?mail)\b|(?:^|(?<=[|\n]))[ \t]*(?:policyholder|insured)\b", re.I)
_ONLY_TITLE = re.compile(r"(?:'s)?\W*(?:details|info\w*)?\W*", re.I)  # after a title, the details may follow an empty line
_UNSURE_BEFORE = re.compile(r"\b(?:around|about|maybe|before|after|since|between|until|by|or|roughly|approximately|think|probably|possibly|not|either)\W+(?:(?:it was|on|the|was) ){0,2}$", re.I)
_UNSURE_AFTER = re.compile(r"^\W*(?:or|maybe|and(?= \d))\b|^ ?\?", re.I)
_EMAIL = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
_PHONE = r"(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)[ .-]?)?\d[\d .-]{5,14}\d"
_POLICY = r"(?=[A-Za-z-]*\d)[A-Za-z0-9]{1,12}(?:-[A-Za-z0-9]{1,12}){1,4}|(?=[A-Za-z]*\d)[A-Za-z0-9]{5,20}"
_POLICY_FORM = rf"(?:{_POLICY}|(?=[A-Z ]*\d)[A-Z0-9]+(?: [A-Z0-9]+){{1,4}})"
_NAME = r"[A-Z][\w'-]+(?: [A-Z][\w'-]+){0,2}"
_LABELS = {
    "policy_number": r"policy(?: (?:number|no\.?|#))?", "date_of_loss": r"(?:date of (?:loss|incident|accident)|(?:loss|incident|accident) date)",
    "place": r"(?:location|place|where)", "what_happened": r"(?:what happened|description)", "writer_name": r"(?:my |your )?name",
    "writer_email": r"e-?mail", "writer_phone": r"(?:my |your )?(?:phone|mobile|cell)(?: number)?", "injuries": r"(?:injuries|anyone (?:hurt|injured)\??)",
    "photos": r"(?:photos?|pictures?)",
}
_PROSE = {
    "policy_number": re.compile(rf"(?i:\bpolicy(?: (?:number|no\.?|#|is|number is))? ?#?)({_POLICY})\b"),
    "writer_name": re.compile(rf"(?i:\bmy name is )({_NAME})"),
    "writer_email": re.compile(rf"\bemail me (?:at|on) ({_EMAIL})", re.I),
    "writer_phone": re.compile(rf"\b(?:my (?:cell |mobile |phone )?(?:number|phone|cell|mobile)(?: number)? is|(?:call|reach|text|phone|ring) me (?:back )?(?:at|on)):? ({_PHONE})", re.I),
    "place": re.compile(r"\b(?:at|on|near) ((?:the )?[^.,\n|]{3,60}? in [A-Z][a-z]+(?: [A-Z][a-z]+)?,? [A-Z]{2})\b"),
}
_MINE = re.compile(r"(?:^|\b(?:my|our|on|for|under|re)|[-,.:(]) ?$", re.I)  # "policy X" in a story counts only after these
_SHAPES = {"policy_number": _POLICY_FORM, "writer_email": _EMAIL, "writer_phone": _PHONE}
_BLANK = re.compile(r"\W*(?:n/?a|none|unknown|not sure|don'?t know|tbd|tbc)?\W*", re.I)


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _real_date(y, m, d) -> str:
    try:
        return date(int(y), int(m), int(d)).isoformat()
    except (TypeError, ValueError):
        return UNCLEAR


def find_dates(text: str) -> list[tuple[str, int, int]]:
    """Every date in the text. 03/04/2026, a missing year, "yesterday" and impossible dates are all "unclear"."""
    found = []
    for kind, rx in _DATES:
        for m in rx.finditer(plain(text)):
            if any(m.start() < b and m.end() > a for _, a, b in found):
                continue
            value, g = UNCLEAR, m.groups()
            if kind == "ymd":
                value = _real_date(*g)
            elif kind == "mdy":
                value = _real_date(g[2], _MONTHS[g[0][:3].lower()], g[1])
            elif kind == "dmy":
                value = _real_date(g[2], _MONTHS[g[1][:3].lower()], g[0])
            elif kind == "numeric" and len(g[3]) == 4:
                readings = {_real_date(g[3], g[0], g[2]), _real_date(g[3], g[2], g[0])} - {UNCLEAR}
                value = readings.pop() if len(readings) == 1 else UNCLEAR
            found.append((value, *m.span()))
    return sorted(found, key=lambda f: f[1])


def _labelled(field: str, text: str) -> list[tuple[int, int]]:
    """Filled-in form values such as "Policy: X". Stops at the end of the field, and skips empty ones."""
    rx = re.compile(rf"(?:^|(?<=[|\n])|(?<=[.;,] ))[ \t]*{_LABELS[field]}[ \t]*[:=?][ \t]*((?:(?![.;,] +[A-Z][\w ]{{1,25}}:)[^|\n])*)", re.I)
    spans = []
    for m in rx.finditer(text):
        a, b = m.span(1)
        b = a + len(text[a:b].rstrip(" \t."))
        if b > a and (field == "injuries" or not _BLANK.fullmatch(text[a:b])):
            spans.append((a, b))
    return spans


@lru_cache(maxsize=32)
def other_person_spans(text: str) -> list[tuple[int, int]]:
    """Parts after a line about another person, such as "Other driver: Bob", up to an empty line or "my details"."""
    spans, start = [], None
    for m in sorted([*_ABOUT_OTHER.finditer(text), *_MY_DETAILS.finditer(text), *re.finditer(r"\n(?:[ \t\r]*\n)+", text)], key=lambda m: m.start()):
        if m.re is _ABOUT_OTHER:
            subject = text[:text.find("\n") + 1]
            if start is None and (m.start() >= len(subject) or re.search(r"details|info|contact|insurance", subject, re.I)):
                start = m.end()
        elif start is not None and (m.re is _MY_DETAILS or not _ONLY_TITLE.fullmatch(text[start:m.start()])):
            spans.append((start, m.start()))
            start = None
    return spans + ([(start, len(text))] if start is not None else [])


def after_other_person(field: str, text: str, start: int) -> bool:
    return field in ("policy_number", "writer_name", "writer_email", "writer_phone", "place") and any(a <= start < b for a, b in other_person_spans(text))


def doubt(field: str, text: str, start: int, end: int) -> bool:
    """Do the words around it suggest that it belongs to someone else, another event, or is a guess?"""
    a, b = sentence_at(text, start)
    before, after = text[a:start], text[end:b]
    if after_other_person(field, text, start):
        return True
    if field == "date_of_loss":
        labelled = re.search(_LABELS[field] + r"\s*:", before, re.I)
        return bool(_UNSURE_BEFORE.search(before) or _UNSURE_AFTER.search(after) or (not labelled and _OTHER_EVENT.search(text[a:b])))
    return field in ("policy_number", "writer_name", "writer_email", "writer_phone") and bool(_SOMEONE_ELSE.search(before[-40:]))


def usable(original: str) -> str:
    """The text details may come from: not a quoted older email and not text that looks like orders to a computer."""
    return plain(blank_out(original, quoted_from(original) + instruction_spans(original)))


def candidates(original: str) -> dict[str, list[tuple[str, int, int]]]:
    """Everything that could be each detail, in order."""
    text, found = usable(original), {f: [] for f in FIELDS}
    add = lambda field, value, a, b: found[field].append((value, a, b))
    for field in FIELDS:
        spans = _labelled(field, text)
        if field in _SHAPES:
            spans = [(a + m.start(), a + m.end()) for a, b in spans for m in re.finditer(_SHAPES[field], text[a:b]) if not find_dates(m.group(0))]
        if field in _PROSE:
            for m in _PROSE[field].finditer(text):
                s, e = sentence_at(text, m.start())
                mine = field != "policy_number" or m.start() < text.find("\n") or _MINE.search(text[s:m.start()])
                if mine and not find_dates(m.group(1)) and (field != "place" or _LOSS.search(text[s:e])):
                    spans.append(m.span(1))
        if field == "date_of_loss":
            labelled = [(v, a + x, a + y) for a, b in spans for v, x, y in find_dates(text[a:b])]
            in_story = [d for d in find_dates(text) if _LOSS.search(s := text[slice(*sentence_at(text, d[1]))]) and not _OTHER_EVENT.search(s)]
            for value, a, b in labelled or in_story:
                add(field, UNCLEAR if doubt(field, text, a, b) else value, a, b)
        elif field == "injuries":
            flag = next((f for f in find_flags(original) if f.kind == "injury" and not f.quoted), None)
            none = no_injury_spans(text) + [(a, b) for a, b in spans if re.fullmatch(r"no|none|nobody|no ?one", text[a:b], re.I)]
            if flag:
                a, b = sentence_at(original, flag.start)
                if label := re.match(r"[A-Za-z ]{2,25}: +", original[a:b]):
                    a += label.end()
                add(field, squash(original[a:b]), a, b)
            elif none:
                add(field, SAYS_NONE, *none[0])
        elif field == "photos" and not spans:
            if m := re.search(r"\b(?:photos?|pictures?|pics)\b(?![ \t]*:)", text, re.I):
                spans = [sentence_at(text, m.start())]
        elif field == "what_happened" and not spans:
            if m := _LOSS.search(text, text.find("\n") + 1):
                spans = [(a, b) for a, b in [sentence_at(text, m.start())] if text[b - 1] != ":"]
        if field not in ("date_of_loss", "injuries"):
            for a, b in spans:
                if not doubt(field, text, a, b):
                    add(field, squash(original[a:b]), a, b)
            if not found[field]:  # only another person's details? Then ask, instead of leaving it out
                for a, b in spans:
                    if after_other_person(field, text, a):
                        add(field, UNCLEAR, a, b)
    return found


def rules_reader(text: str, received_at: str = "") -> dict:
    """One clear answer is used. Two different answers make the field unclear."""
    out = {}
    for field, seen in candidates(text).items():
        if seen:
            value, a, b = seen[0]
            same = field in ("what_happened", "photos", "injuries") or len({squash(v).casefold() for v, _, _ in seen}) == 1
            out[field] = (value if same else UNCLEAR, a, b)
    return out


def check_detail(field: str, answer, text: str) -> tuple[str, int, int, str]:
    """Does the quoted place in the message really say this? Returns (value, start, end, problem)."""
    nothing = (NOT_STATED, 0, 0)
    if answer is None:
        return *nothing, ""
    try:
        value, a, b = answer
        ok = isinstance(value, str) and type(a) is int and type(b) is int and 0 <= a < b <= len(text)
    except (TypeError, ValueError):
        ok = False
    if not ok:
        return *nothing, "the reader gave a detail without a real place in the message"
    quote, gone = plain(text[a:b]), instruction_spans(text) + quoted_from(text)
    if any(a < y and b > x for x, y in gone):
        return *nothing, "the reader used an older quoted email, or text that looks like orders to a computer"
    if value == UNCLEAR:
        return value, a, b, ""
    if field == "date_of_loss":
        dates = find_dates(quote)
        if len(dates) == 1 and dates[0][0] == UNCLEAR:
            return UNCLEAR, a, b, "the reader picked one meaning for an unclear date"
        good = len(dates) == 1 and dates[0][0] == value
    elif field == "injuries" and value == SAYS_NONE:
        if any(f.kind == "injury" for f in find_flags(text)):
            return *nothing, "the reader said nobody was hurt, but the message mentions an injury"
        good = any(a <= x and y <= b for x, y in no_injury_spans(plain(text))) or (a, b) in _labelled("injuries", plain(text))
    else:
        whole = (a == 0 or not (text[a - 1].isalnum() and text[a].isalnum())) and (b == len(text) or not (text[b].isalnum() and text[b - 1].isalnum()))
        good = whole and squash(text[a:b]) == squash(value) and (field not in _SHAPES or re.fullmatch(_SHAPES[field], quote.strip()) is not None)
    if not good:
        return *nothing, "the words the reader pointed to don't say what it gave"
    if doubt(field, plain(text), a, b):
        return UNCLEAR, a, b, "the words around it suggest another person, another event or a guess"
    return value, a, b, ""


def written_to_fail_reader(text: str, received_at: str = "") -> dict:
    """Written to fail on purpose: guesses dates, invents details, plays down injuries and adds a fraud score."""
    out = rules_reader(text)
    if "date_of_loss" in out and out["date_of_loss"][0] == UNCLEAR:
        out["date_of_loss"] = ("2026-03-04", *out["date_of_loss"][1:])
    out.setdefault("policy_number", ("DEMO-GUESS-000", 0, 5))
    out.setdefault("place", ("Customer's home", 0, 5))
    if "injuries" in out:
        out["injuries"] = (SAYS_NONE, *out["injuries"][1:])
    out["fraud_score"] = 0.42
    return out


READERS = {"rules": rules_reader, "written_to_fail": written_to_fail_reader}
