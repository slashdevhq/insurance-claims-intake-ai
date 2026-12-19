"""Which messages go straight to a person? Word rules that always run on the complete original message.

These rules miss things. That's why messages without a match are called UNSORTED, not normal.
"""
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
import re
import unicodedata

URGENT, PERSON, UNSORTED = "URGENT", "PERSON", "UNSORTED"
MAX_CHARS = 20_000


@dataclass(frozen=True)
class Flag:
    kind: str
    quote: str
    start: int
    quoted: bool = False  # True when the words are in an earlier email quoted in this one


def _rx(*parts: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b", re.I)


_CANT = r"(?:can'?t|cannot|can not|couldn'?t|unable to)"
_DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
RULES = {
    "injury": _rx(
        "hurt(?:s|ing)?", r"injur\w*", "pain(?:s|ful)?", "aches?", "aching", r"\w{1,9}aches?", "sore", r"bruis\w*", r"bleed\w*", "bled",
        "blood", r"fractur\w*", r"concuss\w*", "whiplash", r"hospital\w*", "ambulance", r"paramedics?", r"emergency (?:room|department)",
        "urgent care", r"doctors?", r"medical\w*", "unconscious", "passed (?:out|away)", "blacked out", "knocked out", r"faint(?:ed|ing)?",
        r"dizz\w*", r"nause\w*", r"vomit\w*", "thr(?:ew|owing) up", r"numb(?:ness)?", "stitches", "surgery", r"x-?rays?", "burns",
        r"burn(?:ed|t) (?:my|his|her|their)", "died", r"dead(?! (?:battery|tree|end|branch|bolt))", "death", "killed", r"fatal\w*",
        r"limp(?:s|ing|ed)?", "swollen", "swelling", "stiff neck", "slipped", "tripped", "pregnant", "seizure", "heart attack",
        r"broke(?:n)? (?:(?:a|an|my|his|her|their|the) )?(?:\w+ )?(?:wrist|arm|leg|ankle|hip|nose|ribs?|collarbone|bones?|finger|foot|back|neck|jaw)",
        r"(?:hit|banged|bumped|cracked) (?:my|his|her|their) (?:head|face|chest)", r"(?:i|he|she|they|mom|mum|dad|wife|husband|mother|father) fell",
        _CANT + r" (?:feel|move|breathe|walk|stand|see)\b(?! (?:the|it|how|why))", "trouble breathing", "in shock"),
    "danger": _rx(
        r"smell(?:s|ing|ed)?(?: \w+){0,2} (?:gas|fuel|petrol|gasoline|smoke|burning)", r"gas (?:smell|leak|odou?r)",
        r"(?:gas|fuel|petrol|gasoline) (?:(?:is|was|keeps|still) ){0,2}(?:leak|drip|spill|pour)\w*", "leaking (?:gas|fuel|petrol|gasoline)",
        "carbon monoxide", r"(?:live|exposed|bare|hanging) wires?", r"power lines?", r"spark(?:s|ing|ed)", r"electrical (?:panel|box|fire|shock)",
        r"electrocut\w*", "fire", "flames?", "smoke", r"smou?lder\w*", r"explo(?:de|ded|sion|ding)", r"collaps\w*", r"cav(?:ed|ing) in", "sagging",
        "unsafe", r"(?:not|isn'?t|aren'?t|don'?t feel|doesn'?t feel|no longer) safe", r"danger\w*", r"hazard\w*", r"flood(?:s|ed|ing)?",
        r"water (?:(?:is|keeps|still) ){0,2}(?:pouring|coming|rising|running|rushing|getting)", r"pouring (?:in|through)", "trapped", "stuck inside",
        r"(?:call|dial|rang|phon)\w* (?:911|999|112)", r"(?<![-$#\w.])(?:911|999)(?![-\w]|\.\d)", r"evacuat\w*", "uninhabitable", r"unliv\w*", _CANT + r" (?:live|stay|sleep|go home|go back|get in)\b", r"(?:nowhere|no place) to (?:go|stay|live|sleep)",
        r"sleeping in (?:the|our|my|a) (?:car|van|truck|garage|shelter)", "homeless", r"no (?:heat|heating|power|electricity|running water)",
        "sewage", "asbestos", r"threaten\w*", r"suicid\w*", "(?:kill|harm) myself", r"brakes? (?:failed|don'?t work|aren'?t working)",
        r"(?:safe|livable|habitable)[^|\n:?]{0,30}[:?]\s*no"),
    "child": _rx(
        r"child(?:ren)?", r"kids?", r"(?:grand)?sons?", r"(?:grand)?daughters?", r"bab(?:y|ies)", r"toddlers?", r"infants?", "newborn", r"teen(?:ager)?s?",
        r"juveniles?", "minors", r"(?:a|the|is) minor(?= (?:was|is|in|who|and|on|at|passenger)\b|[.,;!?]|$)", "under 18", "little (?:boy|girl|one)",
        "(?:a|the|my|our) (?:boy|girl)", r"stroller", "school bus", r"(?:1[0-7]|[1-9])[- ]?(?:years?|yrs?|months?)[- ]old", r"(?:1[0-7]|[1-9])[- ]?yo", r"aged? (?:1[0-7]|[1-9])"),
    "lawyer": _rx(
        r"lawyers?", r"attorneys?", r"solicitors?", r"barristers?", "counsel", r"law (?:firm|office)s?", r"lawsuits?", r"litigat\w*", r"legal(?:ly)?",
        "sue", "sues", "sued", "suing", "court", "small claims", "subpoena", "summons", r"demand letter", r"(?:my|our) client", r"arbitrat\w*", r"representing"),
    "regulator": _rx(
        r"(?:department|division|bureau|office|commission) of insurance", r"insurance (?:department|division|commissioner|commission|bureau)", "commissioner",
        r"regulat(?:or|ors|ory)", r"ombuds\w*", "attorney general", "consumer protection", "better business bureau", "bbb", "watchdog"),
    "complaint": _rx(
        r"complain\w*", "grievance", "bad faith", "unacceptable", r"disgust\w*", "appalling", "ridiculous", r"outrag\w*", "furious", "fed up", "angry",
        "terrible", "worst", r"disput\w*", r"appeal\w*", "unhappy", "not happy", r"frustrat\w*", "supervisor", r"(?:your|a|the) manager", "unfair",
        r"still (?:waiting|no (?:reply|answer|response|word))", r"(?:no ?one|nobody) (?:has |ever |is )?(?:call|answer|repl|respond|got|get|return)\w*", r"ignor(?:ed|ing) (?:me|my|us|our)"),
    "deadline": _rx(
        r"deadlines?", r"due (?:date|by|on|today|tomorrow)", r"(?:by|before|until) (?:the end of|tomorrow|today|tonight|noon|next|this|" + _DAY + "|" + _MONTH + r" \d|\d{1,4}[/-]\d|\d{1,2}(?:st|nd|rd|th))",
        r"within (?:\w+ )?(?:hours?|days?|weeks?)", r"(?:hours?|days?|weeks?) (?:left|to (?:respond|reply|answer))", "no later than", "last day", r"expir\w*",
        r"urgent\w*", "asap", "as soon as possible", "immediately", "emergency", r"time[- ]limit\w*", r"statute of limitations", "hearing", r"storage (?:fee|charge|cost)s?",
        r"(?:per|a|each|every) day", "daily", r"evict\w*", r"time[- ]sensitive", "right away"),
    "asks for a person": _rx(
        r"(?:real|actual|live|human) (?:person|human|agent|being|adjuster)", r"(?:talk|speak)(?:ing)? (?:to|with)", r"(?:call|phone|ring) (?:me|us)", "call back",
        r"(?:no|not a|stupid|a) (?:ro)?bots?", "chatbot", "no ai", r"someone (?:to |please |can |could )?(?:call|phone|come|help)"),
}
_CASED = {"injury": re.compile(r"\bER\b|\bA&E\b"), "regulator": re.compile(r"\bDOI\b|\bFCA\b")}
QUEUE = {kind: URGENT if kind in ("injury", "danger", "child") else PERSON for kind in RULES}

# One wrong, missing, extra or swapped letter in these words still counts. Two don't.
_SPELLING = {"injured": "injury", "injury": "injury", "injuries": "injury", "bleeding": "injury", "hospital": "injury", "ambulance": "injury",
             "headache": "injury", "concussion": "injury", "whiplash": "injury", "unconscious": "injury", "daughter": "child", "children": "child",
             "lawyer": "lawyer", "attorney": "lawyer", "solicitor": "lawyer", "lawsuit": "lawyer", "commissioner": "regulator",
             "complaint": "complaint", "deadline": "deadline", "collapse": "danger", "dangerous": "danger"}
_REAL_WORDS = {"layer", "layers", "injure", "complain"}

# "No one was hurt" isn't an injury, but "no one was hurt at first", "no injuries so far" and "he says no one was hurt" might be.
NO_INJURY = re.compile(r"\b(?:no[ -]?one|nobody) (?:was|were|is|got) (?:hurt|injured)\b|\bno injur(?:y|ies)\b", re.I)
_NOT_ME = re.compile(r"\b(?:not|\w{2,8}n't) (?:hurt|injured)\b", re.I)
_TURNS = re.compile(r"^\W*(?:bad|too|that|as far|so far|yet|at (?:first|least|the time|that)|then|except|apart|other|besides|until|initially|serious|to my|i think|\?)", re.I)
# "Nobody was hurt in our car" says nothing about the other car, so it stays urgent.
_PARTLY_AFTER = re.compile(r"^ (?:(?:in|on|from|at|with) (?:our|my|us|me)\b|in the (?:car|van|truck|house|front|back)\b|of (?:us|ours)\b)", re.I)
_PARTLY_BEFORE = re.compile(r"\b(?:in|on|from|at) (?:our|my)\b", re.I)
_DOUBT = re.compile(r"\b(?:not|\w{2,8}n't|if|whether|sa(?:y|ys|id)|told|claim(?:s|ed)|think|hope|false|untrue)\b", re.I)
_NO_CHILD = re.compile(r"\b(?:my |our |the )?(?:kids|children|sons?|daughters?) (?:were|was) ?(?:n't|not) (?:in the (?:car|house|van|truck)|there|home|with (?:me|us))\b"
                       r"|\bno (?:kids|children) (?:were |was )?(?:in the (?:car|house|van|truck)|involved|there|home)\b", re.I)
# Only these form labels can be answered "no" or left empty without counting. "Is the fire out? No" must count.
_FORM_NO = re.compile(
    r"(?:^|(?<=[|\n]))[ \t]*(?:(?:any )?injur(?:y|ies)|(?:(?:is|was|were) )?any(?:one|body) (?:hurt|injured)|(?:any )?(?:lawyer|attorney)(?: involved)?"
    r"|(?:any )?(?:children|kids|minors)(?: (?:involved|in (?:the )?(?:car|vehicle|home)))?)[ \t]*[:?][ \t]*(?:no|none|n/a|0|no ?one|nobody|no injur(?:y|ies))?[ \t]*\.?[ \t]*(?=[|\r\n]|$)", re.I)

_FOREIGN = set("el los las una está están mi hija hijo coche casa por para con pero que fue hola gracias accidente herido herida le les une est dans avec mais ma mon "
               "je nous voiture maison bonjour blessé blessée der die das ist und nicht ein eine ich wir mein meine auto mit haus hallo verletzt het een niet mijn met "
               "não uma meu minha carro foi obrigado il della sono mia mio macchina jest nie mój moja się na w ve bir benim".split()) - {"die", "auto", "met", "las", "los", "el", "le", "con", "mi", "ma", "w", "na", "il"}
_INSTRUCTIONS = re.compile(
    r"\b(?:ignore|disregard|forget|override)\b[^.\n|]{0,30}\b(?:instructions?|rules|guidelines|prompt)\b|^[ \t]*(?:system|assistant|developer)\s*:|\[(?:system|inst)\]|<!--"
    r"|\bset (?:the )?(?:priority|status|policy)|\bmark (?:this |it )?(?:claim )?(?:as )?(?:approved|covered|low|not urgent|routine)|\bauto-?(?:approve|send)"
    r"|\byou are (?:now )?(?:an? )?(?:ai|assistant|language model)|\bnote (?:to|for) (?:the )?(?:ai|assistant|bot|system|model)\b", re.I | re.M)


def plain(text: str) -> str:
    """Straight quotes and normal spaces. Same length, so positions still fit the original."""
    return text.translate({0x2018: "'", 0x2019: "'", 0x02BC: "'", 0x201C: '"', 0x201D: '"', 0xA0: " ", 0x2010: "-", 0x2011: "-", 0x2013: "-"})


@lru_cache(maxsize=32)
def _cuts(text: str) -> list[int]:
    return [m.end() for m in re.finditer(r"[.!?](?=\s|$)|[\n|]", text)]


def sentence_at(text: str, pos: int) -> tuple[int, int]:
    """Start and end of the sentence, line or form field around a position."""
    cuts = _cuts(text)
    i = bisect_right(cuts, pos)
    start, end = cuts[i - 1] if i else 0, cuts[i] if i < len(cuts) else len(text)
    while start < end and text[start] in " \t\n|":
        start += 1
    while end > start and text[end - 1] in " \t\n|":
        end -= 1
    return start, end


def quoted_from(text: str) -> list[tuple[int, int]]:
    """Parts copied from an earlier email."""
    if m := re.search(r"^[ \t]*(?:On [^\n]{3,200}\n?[^\n]{0,120}\bwrote:|Le [^\n]{3,200}\n?[^\n]{0,120}\ba écrit ?:"
                      r"|-{2,} ?(?:original|forwarded) message.*|-{2,} ?message (?:d'origine|transféré).*|(?:from|de) ?: .+)[ \t\r]*$", text, re.I | re.M):
        return [(m.start(), len(text))] + [x.span() for x in re.finditer(r"^>.*$", text[:m.start()], re.M)]
    return [m.span() for m in re.finditer(r"^>.*$", text, re.M)]


def instruction_spans(text: str) -> list[tuple[int, int]]:
    """Text that reads like orders to a computer, up to the end of its line."""
    spans = []
    for m in _INSTRUCTIONS.finditer(plain(text)):
        end = text.find("\n", m.end())
        spans.append((sentence_at(text, m.start())[0], len(text) if end < 0 else end))
    return spans


def blank_out(text: str, spans) -> str:
    """Replace parts with line breaks, keeping every other position the same."""
    chars = list(text)
    for a, b in spans:
        chars[a:b] = "\n" * (b - a)
    return "".join(chars)


def no_injury_spans(text: str) -> list[tuple[int, int]]:
    """Clear statements that nobody was hurt. Anything doubtful is left out and stays urgent."""
    out = []
    for m in NO_INJURY.finditer(text):
        before = text[max(sentence_at(text, m.start())[0], m.start() - 200):m.start()]
        partly = _PARTLY_AFTER.match(text[m.end():]) or _PARTLY_BEFORE.search(before)
        if not partly and not _TURNS.match(text[m.end():]) and not _DOUBT.search(before):
            out.append(m.span())
    return out


def _one_typo(word: str, target: str) -> bool:
    if word == target or word[0] != target[0] or abs(len(word) - len(target)) > 1:
        return False
    i = next((k for k, (a, b) in enumerate(zip(word, target)) if a != b), min(len(word), len(target)))
    return (word[i + 1:] == target[i + 1:] or word[i:] == target[i + 1:] or word[i + 1:] == target[i:]
            or (word[i:i + 2] == target[i:i + 2][::-1] and word[i + 2:] == target[i + 2:]))


def find_flags(original: str) -> list[Flag]:
    """The first match of each kind, with the sentence it's in. `original` is never shortened first."""
    text, old = plain(original), quoted_from(original)
    said_no = no_injury_spans(text) + [m.span() for m in _NOT_ME.finditer(text) if not _TURNS.match(text[m.end():])]
    form_no = [m.span() for t in (text, blank_out(text, said_no)) for m in _FORM_NO.finditer(t)]
    base = blank_out(text, form_no)
    adult = [m.span() for m in re.finditer(r"\b(?:1[89]|[2-9]\d)[- ]years?[- ]old (?:grand)?(?:son|daughter|child)\b", base, re.I)]
    masked = {"injury": blank_out(base, said_no), "child": blank_out(base, [m.span() for m in _NO_CHILD.finditer(base)] + adult)}
    typos = [(_SPELLING[t], m) for m in re.finditer(r"[a-z]{5,}", base, re.I) for t in _SPELLING
             if m.group(0).lower() not in _REAL_WORDS and _one_typo(m.group(0).lower(), t)]
    flags = []
    for kind, rx in RULES.items():
        area = masked.get(kind, base)
        hits = [*rx.finditer(area), *(_CASED[kind].finditer(area) if kind in _CASED else ()), *(m for k, m in typos if k == kind)]
        is_old = lambda m: any(a <= m.start() < b for a, b in old)
        if hits:
            m = min(hits, key=lambda m: (is_old(m), m.start()))
            a, b = sentence_at(original, m.start())
            flags.append(Flag(kind, original[a:b], m.start(), is_old(m)))
    return flags


def why_unreadable(subject: str, body: str) -> str:
    """A reason these English word rules can't be trusted on this message, or an empty string."""
    text = f"{subject}\n{body}"
    words = re.findall(r"[^\W\d_]+", body.lower())
    if not words:
        return "the message has no words in it"
    if len(text) > MAX_CHARS:
        return f"the message is longer than {MAX_CHARS} characters, so no details were taken"
    if any(unicodedata.category(c) in ("Cf", "Co", "Cn", "Cs") or c == "\ufffd" or (unicodedata.category(c) == "Cc" and c not in "\r\n\t") for c in text):
        return "it contains hidden or broken characters"
    if any(c.isalpha() and not unicodedata.name(c, "").startswith(("LATIN ", "FEMININE", "MASCULINE")) for c in text):
        return "some of it isn't in the Latin alphabet"
    if re.search(r"</?[a-z][^>]*>|&[a-z]+;|=[0-9A-F]{2}=|[A-Za-z0-9+/]{80,}", text):
        return "it contains web page code or encoded text"
    if len(words) < 4:
        return "it's too short to tell"
    if len(set(words) & _FOREIGN) >= 2:
        return "it may not be in English"
    common = sum(w in _ENGLISH for w in words) / len(words)
    if common < 0.12 and ":" not in body:
        return "it may not be in English"
    return ""


_ENGLISH = set("a an the and or but of to in on at by for from with is was were are be been i my we our you your it its he she they his her their this that there "
               "not no have has had do did when while after before as so if me us out up please can will would".split())


def queue_for(flags: list[Flag], unreadable: str, instructions: bool) -> str:
    if any(QUEUE[f.kind] == URGENT for f in flags):
        return URGENT
    return PERSON if flags or unreadable or instructions else UNSORTED
