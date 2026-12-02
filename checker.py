"""Check a support answer against the policy supplied by the caller."""

import re
from dataclasses import dataclass
from typing import Literal

from claim_parser import iter_claims


@dataclass(frozen=True)
class Verdict:
    """A claim and its status, with a source excerpt when support was found."""

    claim: str
    status: Literal["supported", "unsupported"]
    evidence: str | None = None


_NEGATION = re.compile(r"\b(is|are|was|were|may|must|can|will|should) not (?!(?:only|just)\b)")
_DATA_UNIT = re.compile(r"(?:(?<=\d)|(?<=\d ))(?:[kKMGTPE]i?)?[bB](?:/s|ps)?\b")


def _normalize(text: str) -> str:
    text = " ".join(text.split()).removesuffix(".")
    # Preserve the bit/byte distinction in quantities such as 8 Mb and 8 MB.
    parts = []
    start = 0
    for unit in _DATA_UNIT.finditer(text):
        parts.extend((text[start:unit.start()].lower(), unit[0]))
        start = unit.end()
    parts.append(text[start:].lower())
    return "".join(parts)


def _policy_evidence(reference: str) -> dict[str, str]:
    """Index the first matching excerpt and discard directly conflicting keys."""
    evidence: dict[str, str] = {}
    for claim in iter_claims(reference):
        evidence.setdefault(_normalize(claim.text), claim.passage)

    conflicts: set[str] = set()
    for key in evidence:
        for negation in _NEGATION.finditer(key):
            counterpart = key[:negation.end(1)] + " " + key[negation.end():]
            if counterpart in evidence:
                conflicts.update((key, counterpart))
    for key in conflicts:
        del evidence[key]
    return evidence


def check(reference: str, answer: str) -> list[Verdict]:
    """Return verdicts in answer order. Unsupported means no support was established."""
    evidence = _policy_evidence(reference)
    verdicts = []
    for claim in iter_claims(answer):
        excerpt = evidence.get(_normalize(claim.text))
        if excerpt is None:
            verdicts.append(Verdict(claim.text, "unsupported"))
        else:
            verdicts.append(Verdict(claim.text, "supported", excerpt))
    return verdicts
