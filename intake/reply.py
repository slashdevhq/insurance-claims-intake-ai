"""Reply drafts. This code never sends anything. It has no way to."""
from dataclasses import dataclass
import hashlib
import json
import re
import unicodedata

from flags import why_unreadable

SUBJECT = "We received your message"
GREETING = "Hello,\n\nWe received your message. A person on our team reads every message and will reply.\n"
ASK = "To help them, please also send:\n"
QUESTIONS = {
    "policy_number": "- your policy number", "date_of_loss": "- the full date it happened, with the month as a word and the year",
    "place": "- where it happened", "what_happened": "- what happened, in your own words", "injuries": "- whether anyone was hurt",
}
CLOSING = "\nIf anyone is hurt or in danger, call your local emergency number first.\n\nThis note only says that your message arrived."

# Broad on purpose: none of these words is needed in a receipt, so a false stop costs one rewrite.
_WORDS = {
    "coverage": r"cover\w*|uncovered|den(?:y|ied|ies|ial|ying)|declin\w*|approv\w*|reject\w*|eligib\w*|ineligib\w*|exclu\w*|entitl\w*|qualif\w*|deductible\w*|valid|invalid|accept\w*|honou?r\w*"
                r"|wear and tear|pre-?existing|policy (?:limits?|includes?|allows?|protects?)|(?:within|outside|under|part of) (?:your|the|this) (?:policy|plan)|good news|bad news|unfortunately|don't worry",
    "payment": r"pa(?:y|ys|id|ying|yable|yment|yments|yout|youts)|reimburs\w*|settl\w*|compensat\w*|refund\w*|che(?:ck|que) (?:is|will|in|for)|owe[sd]?|money|funds?|made whole|take care of (?:it|this|the|your|everything)"
               r"|(?:get|got) (?:your|the|it|this) \w+ ?(?:fixed|replaced|repaired)|total(?:ed|led| loss)|write-?off",
    "amount": r"worth|valued?|estimate\w*|amount\w*|cost\w*|dollars?|bucks|euros?|pounds?|grand|thousand|hundred|usd|eur|gbp",
    "blame": r"fault\w*|blam\w*|liab\w*|neglig\w*|responsib\w*|caus(?:e|ed|es|ing)|careless\w*|should(?:n't| not)? have|your (?:mistake|error|doing)|his mistake|her mistake|their mistake|mistake",
    "suspicion": r"fraud\w*|suspicio\w*|suspect\w*|scam\w*|fake\w*|staged|dishonest\w*|honest\w*|lying|red flags?|investigat\w*|risk score",
}
_STOP = {kind: re.compile(rf"\b(?:{words})\b", re.I) for kind, words in _WORDS.items()}
_MONEY = re.compile(r"[$€£¥]|\b\d+(?:[.,]\d+)?\s?k\b|\b\d{1,3}(?:,\d{3})+\b", re.I)


def _tidy(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate({0x2018: "'", 0x2019: "'"})
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text))


def standard_body(ask: list[str]) -> str:
    return GREETING + (ASK + "".join(QUESTIONS[f] + "\n" for f in ask) if ask else "") + CLOSING


def is_standard(body: str) -> bool:
    return body == standard_body([f for f in QUESTIONS if QUESTIONS[f] + "\n" in body])


def wording_problems(text: str) -> list[str]:
    """Words that don't belong in a receipt. An empty list does NOT mean that the text is safe."""
    if text == SUBJECT or is_standard(text):
        return []
    tidy = _tidy(text)
    return [f'{kind} wording: "{m.group(0)}"' for kind, rx in (*_STOP.items(), ("amount", _MONEY)) if (m := rx.search(tidy))]


@dataclass
class Draft:
    """Changing any part, even back to what it was, cancels the approval."""
    message_id: str
    to: str
    subject: str
    body: str
    approval: tuple | None = None

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)
        if name != "approval":
            object.__setattr__(self, "approval", None)

    def _fingerprint(self) -> str:
        return hashlib.sha256(json.dumps([self.message_id, self.to, self.subject, self.body]).encode()).hexdigest()

    def problems(self) -> list[str]:
        found = [] if self.to.strip() else ["no address: a person must choose who this goes to"]
        if not is_standard(self.body) and (reason := why_unreadable("", self.body)):
            found.append(f"couldn't check the wording: {reason}")
        return found + wording_problems(self.subject) + wording_problems(self.body)

    def approve(self, name: str, staff: list[str]) -> bool:
        """`staff` is your own list of people who may approve. The code can't tell whether a name is a person."""
        self.approval = (name, self._fingerprint()) if name in staff and name.strip() and not self.problems() else None
        return self.is_approved()

    def is_approved(self) -> bool:
        return bool(self.approval) and self.approval[1] == self._fingerprint() and not self.problems()

    def status(self) -> str:
        if problems := self.problems():
            return "STOPPED, can't be approved. " + "; ".join(problems)
        if self.is_approved():
            return f"approved by {self.approval[0]}, not sent. A person sends it."
        if is_standard(self.body) and self.subject == SUBJECT:
            return "standard text, not approved, not sent"
        return "CHANGED TEXT, not approved, not sent. No listed word was found, but the list misses some: read every word"
