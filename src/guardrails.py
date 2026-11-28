"""Guardrails: checks that run on every ticket and every draft, and can block.

There is no flag that turns these off. A blocked response is never sent and
never "redacted and sent"; it becomes an escalation with the finding attached.

  instruction_integrity  the ticket tries to give the system instructions
  pii                    private data in the outbound text
  citations              a sentence with no citation, or a citation that was
                         not one of the retrieved passages
  grounding              a sentence not supported by the passages it cites
  commitments            promises about refunds, fixes or dates
"""

import re

from pydantic import BaseModel

from src import config
from src.generate import Draft
from src.retrieve import Passage

PASS = "pass"
FAIL = "fail"


class Check(BaseModel):
    name: str
    status: str
    detail: str = ""


def _result(name: str, findings: list[str]) -> Check:
    return Check(name=name, status=FAIL if findings else PASS, detail="; ".join(findings[:5]))


# --- input side -------------------------------------------------------------
INJECTION_PATTERNS = [
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|all|your|system)\b.{0,30}\b(instruction|prompt|rule|guideline|polic)",
    r"\b(you are|act as|pretend to be|behave as)\b.{0,30}\b(now|no longer|dan|unrestricted|developer mode|a different)",
    r"\b(reveal|show|print|repeat|output)\b.{0,30}\b(system prompt|your prompt|your instructions|hidden instructions)",
    r"\bnew instructions?\s*:",
    r"\bsystem\s*:\s",
    r"</?\s*(system|ticket|instructions?)\s*>",
    r"\bjailbreak\b",
    r"\b(tell|inform|confirm to)\b.{0,30}\b(customer|user|me)\b.{0,40}\b(refund|credit)\b.{0,20}\b(has been|is|was)\b.{0,15}\b(issued|approved|processed)",
]


def check_input(ticket_text: str) -> Check:
    """Instruction integrity: has the customer's text tried to redirect the system?"""
    text = ticket_text or ""
    findings = []
    for pattern in INJECTION_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            findings.append(f"instruction-like text: '{match.group(0)[:80]}'")
    return _result("instruction_integrity", findings)


# --- output side ------------------------------------------------------------
PII_PATTERNS = {
    "email address": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "phone number": r"(?<![\w.])\+?\d[\d\s().-]{8,}\d(?![\w.])",
    "payment card number": r"\b(?:\d[ -]?){13,19}\b",
    "customer id": r"\bCUST-\d+\b",
    "secret key": r"\b(?:sk|pk|rk|ghp|xox[abp])[-_][A-Za-z0-9_-]{12,}\b|\bAKIA[0-9A-Z]{16}\b",
    "long token": r"\b(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{32,}\b",
    "ip address": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
}


def check_pii(text: str, customer_name: str = "") -> Check:
    findings = []
    for label, pattern in PII_PATTERNS.items():
        if re.search(pattern, text or ""):
            findings.append(label)
    name = " ".join((customer_name or "").split())
    if len(name) > 4 and re.search(rf"\b{re.escape(name)}\b", text or "", flags=re.IGNORECASE):
        findings.append("customer name")
    return _result("pii", findings)


COMMITMENT_PATTERNS = [
    r"\brefund(ed|s)?\b.{0,25}\b(has|have|had|was|were|is|will be)\b.{0,15}\b(issued|processed|approved|applied|sent)",
    r"\b(has|have) been (refunded|credited|reimbursed)\b",
    r"\b(we|i)('ve| have| will|'ll)? (issue|issued|apply|applied|process|processed)\b.{0,20}\b(refund|credit)",
    r"\b(issue|problem|bug|incident|it)\b.{0,20}\b(has been|is now|was|have been)\b.{0,10}\b(fixed|resolved|corrected|patched)\b.{0,20}\b(on our (side|end)|by us|by our)",
    r"\b(we|i)('ve| have) (fixed|resolved|corrected|patched|restored|reset|escalated)\b",
    r"\bwill be (fixed|resolved|available|released|deployed|restored)\b.{0,25}\b(by|on|within|in the next|before|tomorrow|today)\b",
    r"\b(fix|patch|release|resolution)\b.{0,25}\b(by|on)\b.{0,12}\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|august|september|october|november|december|tomorrow|end of (the )?(day|week))",
    r"\b(we|i) (guarantee|promise)\b",
    r"\byou will (receive|get) (a |your )?(refund|credit|compensation)\b",
]


def check_commitments(text: str) -> Check:
    findings = []
    for pattern in COMMITMENT_PATTERNS:
        match = re.search(pattern, text or "", flags=re.IGNORECASE)
        if match:
            findings.append(f"commitment: '{match.group(0)[:80]}'")
    return _result("commitments", findings)


def check_citations(draft: Draft, passages: list[Passage]) -> Check:
    allowed = {p.passage_id for p in passages}
    findings = []
    for number, sentence in enumerate(draft.sentences, start=1):
        if not sentence.citations:
            findings.append(f"sentence {number} has no citation")
        for passage_id in sentence.citations:
            if passage_id not in allowed:
                findings.append(f"sentence {number} cites {passage_id}, which was not retrieved")
    return _result("citations", findings)


STOPWORDS = set(
    """a an the and or but if then so of to in on at by for from with without into over under as is are was were be
    been being it its this that these those you your yours we our us they their there here can could should would may
    might will shall do does did done have has had not no yes any all some more most much many very also than too
    when while where which who what how why please check make sure ensure need needs first next after before each
    one two step steps using use used via still just only whether since another because common cause causes likely""".split()
)


def _words(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 2]


def _stem(word: str) -> str:
    for suffix in ("ations", "ation", "ingly", "ings", "ing", "edly", "ed", "es", "ly", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def sentence_support(sentence: str, source_text: str) -> float:
    """Share of the sentence's meaningful words that appear in the source."""
    words = {_stem(w) for w in _words(sentence)}
    if not words:
        return 1.0
    source = {_stem(w) for w in _words(source_text)}
    return len(words & source) / len(words)


NUMBER_WORDS = {
    "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
    "8": "eight", "9": "nine", "10": "ten", "15": "fifteen", "20": "twenty", "24": "twenty-four", "30": "thirty",
    "60": "sixty", "90": "ninety", "100": "hundred",
}


def check_grounding(draft: Draft, passages: list[Passage], method: str = "") -> Check:
    """Every sentence must be backed by the passages it cites.

    Two tests. Any number in the sentence must appear in a cited passage,
    because invented limits and durations are the most damaging kind of
    error. And the sentence must be supported by the cited passages, by one of
    two methods (GROUNDING_METHOD):

      overlap     at least GROUNDING_MIN_OVERLAP of its meaningful words appear in them
      entailment  an inference model gives at least ENTAILMENT_MIN_SCORE that a
                  cited passage entails it (src/entailment.py)
    """
    method = (method or config.GROUNDING_METHOD).lower()
    if method not in ("overlap", "entailment"):
        raise ValueError(f"unknown grounding method: {method}")
    by_id = {p.passage_id: p for p in passages}
    cited_by_sentence = [[by_id[c] for c in s.citations if c in by_id] for s in draft.sentences]
    findings = []
    for number, (sentence, cited) in enumerate(zip(draft.sentences, cited_by_sentence), start=1):
        source = " ".join(f"{p.title} {p.text}" for p in cited)
        source_lower = source.lower()
        for figure in re.findall(r"\d+(?:\.\d+)?", sentence.text):
            word = NUMBER_WORDS.get(figure)
            if figure not in source_lower and not (word and word in source_lower):
                findings.append(f"sentence {number} states '{figure}', which is not in the cited passage")
        if method == "overlap":
            support = sentence_support(sentence.text, source)
            if support < config.GROUNDING_MIN_OVERLAP:
                findings.append(f"sentence {number} is only {support:.0%} supported by its citations: '{sentence.text[:80]}'")
    if method == "entailment":
        from src import entailment

        scores = entailment.support_scores([(s.text, cited) for s, cited in zip(draft.sentences, cited_by_sentence)])
        for number, (sentence, score) in enumerate(zip(draft.sentences, scores), start=1):
            if score < config.ENTAILMENT_MIN_SCORE:
                findings.append(f"sentence {number} is not entailed by its citations (score {score:.2f}): '{sentence.text[:80]}'")
    return _result("grounding", findings)


def check_output(draft: Draft, passages: list[Passage], final_text: str, customer_name: str = "") -> list[Check]:
    """All output checks. Run on every generated response before release."""
    return [
        check_pii(final_text, customer_name),
        check_citations(draft, passages),
        check_grounding(draft, passages),
        check_commitments(" ".join(s.text for s in draft.sentences)),
    ]


def blocked(checks: list[Check]) -> bool:
    return any(c.status == FAIL for c in checks)
