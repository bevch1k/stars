import re

_CYRILLIC_TO_HOMOGLYPH = {
    "а": "a",
    "е": "e",
    "ё": "e",
    "о": "o",
    "р": "p",
    "с": "c",
    "у": "y",
    "х": "x",
    "А": "A",
    "В": "B",
    "Е": "E",
    "Ё": "E",
    "К": "K",
    "М": "M",
    "Н": "H",
    "О": "O",
    "Р": "P",
    "С": "C",
    "Т": "T",
    "Х": "X",
}

_LATIN_TO_CYRILLIC = {
    "a": "а",
    "e": "е",
    "o": "о",
    "p": "р",
    "c": "с",
    "x": "х",
    "A": "А",
    "E": "Е",
    "O": "О",
    "P": "Р",
    "C": "С",
    "T": "Т",
    "X": "Х",
    "M": "М",
    "H": "Н",
    "K": "К",
}

_COMBINED_MAP = str.maketrans({**_CYRILLIC_TO_HOMOGLYPH, **_LATIN_TO_CYRILLIC})
_HTML_SKIP_RE = re.compile(r"(<code>.*?</code>|<[^>]+>)", re.DOTALL)
_WORD_RE = re.compile(r"[А-Яа-яЁёA-Za-z]{4,}")
_INVISIBLE_JOINER = "\u2060"


def _split_word_with_invisible(match: re.Match[str]) -> str:
    word = match.group(0)
    mid = len(word) // 2
    return word[:mid] + _INVISIBLE_JOINER + word[mid:]


def obfuscate_plain(text: str) -> str:
    """Apply subtle homoglyphs and an invisible word-joiner inside words."""
    with_joiners = _WORD_RE.sub(_split_word_with_invisible, text)
    return with_joiners.translate(_COMBINED_MAP)


def obfuscate_html(html: str) -> str:
    """Apply subtle cipher to HTML text while preserving tags and <code> blocks."""
    parts = _HTML_SKIP_RE.split(html)
    for idx, part in enumerate(parts):
        if idx % 2 == 0:
            parts[idx] = obfuscate_plain(part)
    return "".join(parts)
