"""Turn the typed text into (word, weight) entries."""
import re
import unicodedata

_QUOTED_OR_PLAIN = re.compile(r'"([^"]+)"|“([^”]+)”|(\S+)')
_WEIGHT = re.compile(r"^(.*?)\s*\|\s*([1-5])\s*$")
_KEEP = set("#@&%*_-'’")  # punctuation that can belong to a word, as in C#


def _trim(word):
    def junk(c):
        return unicodedata.category(c).startswith("P") and c not in _KEEP

    start, end = 0, len(word)
    while start < end and junk(word[start]):
        start += 1
    while end > start and junk(word[end - 1]):
        end -= 1
    return word[start:end].strip("-'’")


def parse_favourites(text):
    """Comma-separated words, including Arabic and East Asian commas."""
    parts = re.split(r"[,،、，\n]", unicodedata.normalize("NFC", text))
    return list(dict.fromkeys(p.strip() for p in parts if p.strip()))


def parse_words(text, split_spaces=False):
    """One entry per line, or per space when split_spaces is on.

    A line may end with "| 3" to give its words a weight from 1 to 5.
    Duplicates are merged and keep their highest weight.
    """
    found = {}
    for line in unicodedata.normalize("NFC", text).splitlines():
        weight = 1
        match = _WEIGHT.match(line)
        if match:
            line, weight = match.group(1), int(match.group(2))
        if split_spaces:
            words = []
            for quoted, curly, plain in _QUOTED_OR_PLAIN.findall(line):
                word = (quoted or curly).strip() or _trim(plain)
                if any(unicodedata.category(c)[0] in "LN" for c in word):
                    words.append(word)
        else:
            words = [line.strip()]
        for word in words:
            if word:
                found[word] = max(weight, found.get(word, 0))
    return list(found.items())
