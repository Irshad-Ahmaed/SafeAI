"""Extract claims from short English policy and answer texts, preserving their context."""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Claim:
    """A detected assertion and its original surrounding passage."""

    text: str
    passage: str


_BULLET_MARKER = r"(?:[-*•]|\d+[.)])[ \t]+"
_BULLET = re.compile(r"([ \t]*)" + _BULLET_MARKER)
_BLOCK_BREAK = re.compile(r"\r?\n[ \t]*\r?\n|\r?\n(?=[ \t]*" + _BULLET_MARKER + r")")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
_ABBREVIATION = re.compile(r"\b(?:[a-z]\.[a-z]|mr|mrs|ms|dr|no)\.$", re.IGNORECASE)
_HEADING = re.compile(
    r"""
    ^[ \t]{0,3}
    (?:
        (?P<hashes>\#{1,6})[ \t]+(?P<title>[^\r\n]+)
        | (?P<label>[^\r\n]+:[ \t]*(?:[*_]{1,2}[ \t]*)?)
    )
    (?=\r?$)
    """,
    re.MULTILINE | re.VERBOSE,
)
_SCOPED_HEADING = re.compile(
    r"^(?:for|if|when)\b|\b(?:only|domestic|international|clearance|final[ -]sale)\b|"
    r"^(?!(?:all|how|what|which|where)\b)\S(?:.*\S)?[ \t]+(?:members?|customers?|orders?|subscribers?)$",
    re.IGNORECASE,
)
_EXCEPTION_HEADING = re.compile(r"\b(?:exceptions?|exclusions?)\b", re.IGNORECASE)
_LABEL = re.compile(r"(?:answer|policy|response|summary):", re.IGNORECASE)
_TRAILING_SCOPE = re.compile(r"[^,.;!?]{1,60}\bonly[.!]?", re.IGNORECASE)
_RESTRICTION_PHRASE = (
    r"(?:appl(?:y|ies) only|only appl(?:y|ies)|doesn['’]t apply|does not apply|do not apply|"
    r"is limited to|are limited to)\b"
)
_FOLLOWUP = re.compile(
    r"^(?:however\b|except\b|exceptions?\b|unless\b|subject to\b|only\b|excludes?\b|"
    r"not (?:available|valid|eligible)\b|"
    r"(?:if|provided|when)\b[^,]*$|"
    r"[^.!?]{1,80}\b(?:is|are) (?:excluded|ineligible|exempt)\b|"
    r"(?:(?:this|that|these|those|the (?:above|preceding|rules?|policy))\b.{0,50}\b)?"
    + _RESTRICTION_PHRASE + r")",
    re.IGNORECASE,
)
_GROUP_FOLLOWUP = re.compile(r"^(?:these|those|only|the (?:above|preceding|rules))\b", re.IGNORECASE)
_SCOPE_WORDS = re.compile(
    r"\b(?:if|unless|except|only|exclud(?:ed|ing)|ineligible|exempt|provided|"
    r"subject to|in case|otherwise|when|whether|that|although|as long as|either|neither|or|nor)\b",
    re.IGNORECASE,
)
_CLAUSE_BREAK = re.compile(r";\s+|(?:,\s*|\s+)and\s+", re.IGNORECASE)
_INLINE_DELIMITER = re.compile(r'[\[\](){}"“”]')
# Recognize a subset of common policy statements with an explicit subject.
_INTRANSITIVE_VERB = r"(?:apply|applies|qualif(?:y|ies)|ships?)"
_STATEMENT = re.compile(
    r"(?!(?:after|and|as|because|before|but|for|in|on|once|or|since|until|when|where|while)\b)"
    r"(?:(?!(?:and|or)\b)[\w'-]+\s+){1,6}"
    rf"(?:{_INTRANSITIVE_VERB}\b(?=\s*[.!]?$)|"
    rf"(?:{_INTRANSITIVE_VERB}|is|are|was|were|may|must|can|will|should|do|does|has|have|"
    r"costs?|takes?|requires?|covers?|includes?)\b\s+\S)",
    re.IGNORECASE,
)


def _cue_text(text: str) -> str:
    # Formatting is ignored for scope detection only. Evidence keeps its original text.
    return text.strip(" \t\r\n*_\"'“”‘’")


def _ranges(
    start: int, end: int, boundaries: Iterable[re.Match[str]]
) -> Iterator[tuple[int, int]]:
    """Yield source offsets without changing the text inside each range."""
    for match in boundaries:
        yield start, match.start()
        start = match.end()
    yield start, end


def _sentence_boundaries(text: str, start: int, end: int) -> Iterator[re.Match[str]]:
    for match in _SENTENCE_BREAK.finditer(text, start, end):
        stop = match.start()
        if not _ABBREVIATION.search(text[max(start, stop - 12):stop]):
            yield match
            start = match.end()


def _sections(text: str) -> Iterator[tuple[int, int, bool]]:
    """Keep recognized scope headings with their text, including subheadings."""
    start = 0
    scope_level = None
    for heading in _HEADING.finditer(text):
        title = _cue_text(heading["title"] or heading["label"])
        if heading["hashes"]:
            title = title.rstrip(" #")
        title = title.rstrip(":").strip()
        exception = _EXCEPTION_HEADING.search(title)
        scoped = _SCOPED_HEADING.search(title)
        if heading["hashes"] is None and not (exception or scoped):
            continue
        level = len(heading["hashes"]) if heading["hashes"] else 6
        if scope_level is not None and level > scope_level:
            continue
        if exception:
            scope_level = level
            continue  # Keep an adjacent exception section with the preceding rules.
        yield start, heading.start(), scope_level is not None
        scope_level = level if scoped else None
        start = heading.start() if scope_level is not None else heading.end()
    yield start, len(text), scope_level is not None


def _prose_spans(text: str, section_start: int, section_end: int) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    scoped_list = False
    previous_block_start = 0
    previous_bullet_indent = None
    previous_item_start = 0
    boundaries = _BLOCK_BREAK.finditer(text, section_start, section_end)
    for start, end in _ranges(section_start, section_end, boundaries):
        while start < end:
            line_end = text.find("\n", start, end)
            stop = end if line_end < 0 else line_end
            line = text[start:stop]
            if line.strip() and not _LABEL.fullmatch(_cue_text(line)):
                break
            start = min(stop + 1, end)
        if start == end:
            continue

        bullet = _BULLET.match(text, start, end)
        if bullet and not text[bullet.end():end].strip():
            continue
        indent = len(bullet[1].expandtabs(4)) if bullet else None
        # A nested bullet belongs to its parent until indentation returns to that level.
        if (
            indent is not None
            and previous_bullet_indent is not None
            and indent > previous_bullet_indent
        ):
            spans[previous_item_start:] = [(spans[previous_item_start][0], end)]
            continue
        if bullet and spans and (
            scoped_list or text[spans[-1][0]:spans[-1][1]].rstrip().endswith(":")
        ):
            spans[-1] = (spans[-1][0], end)
            scoped_list = True
            continue

        scoped_list = False
        item_start = len(spans)
        same_list = indent is not None and previous_bullet_indent is not None
        block_start = previous_block_start if same_list else item_start
        previous_bullet_indent = indent
        if bullet:
            start = bullet.end()
        for left, right in _ranges(start, end, _sentence_boundaries(text, start, end)):
            sentence = text[left:right].strip()
            if not sentence:
                continue
            cue = _cue_text(sentence)
            trailing_scope = _TRAILING_SCOPE.fullmatch(cue)
            if spans and (trailing_scope or _FOLLOWUP.match(cue)):
                anchor = len(spans) - 1
                if trailing_scope or _GROUP_FOLLOWUP.match(cue):
                    anchor = block_start if block_start < len(spans) else previous_block_start
                spans[anchor:] = [(spans[anchor][0], right)]
                block_start = min(block_start, anchor)
                item_start = min(item_start, anchor)
            else:
                spans.append((left, right))
        previous_block_start = block_start
        previous_item_start = item_start
    return spans


def _passages(text: str) -> Iterator[str]:
    for start, end, scoped in _sections(text):
        if scoped:
            yield text[start:end].strip()
        else:
            for left, right in _prose_spans(text, start, end):
                yield text[left:right].strip()


def _split_claims(passage: str) -> list[str]:
    # Guards also keep context that spans several sentences or a section attached.
    if (
        passage.startswith("#")
        or ":" in passage
        or _SCOPE_WORDS.search(passage)
        or _INLINE_DELIMITER.search(passage)
        or next(_sentence_boundaries(passage, 0, len(passage)), None) is not None
    ):
        return [passage]

    clauses = []
    start = 0
    for boundary in _CLAUSE_BREAK.finditer(passage):
        left = passage[start:boundary.start()].rstrip()
        if _STATEMENT.match(left) and _STATEMENT.match(passage, boundary.end()):
            clauses.append(left)
            start = boundary.end()
    clauses.append(passage[start:].strip())
    return clauses


def iter_claims(text: str) -> Iterator[Claim]:
    """Yield detected assertions in source order."""
    for passage in _passages(text):
        if passage.rstrip("!.").endswith("?"):
            continue
        for claim in _split_claims(passage):
            if any(character.isalnum() for character in claim):
                yield Claim(text=claim, passage=passage)
