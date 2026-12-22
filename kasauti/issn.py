"""ISSN parsing and checksum. No network."""
import re

_ISSN = re.compile(r"(?<![\dA-Za-z-])(\d{4})[-\u2010-\u2015 ]?(\d{3})([\dXx])(?![\dA-Za-z])")


def normalise(text):
    """'20971338' or '2097 1338' -> '2097-1338'. Returns None if it is not ISSN-shaped."""
    m = _ISSN.fullmatch(text.strip())
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}{m.group(3).upper()}"


def is_valid(issn):
    """True when the eighth character matches the ISSN check digit (ISO 3297)."""
    n = normalise(issn or "")
    if not n:
        return False
    digits = n.replace("-", "")
    total = sum(int(d) * w for d, w in zip(digits[:7], range(8, 1, -1)))
    check = (11 - total % 11) % 11
    return digits[7] == ("X" if check == 10 else str(check))


def find_all(text):
    """Every ISSN-shaped string in the text, in order, without duplicates.

    Hyphenless matches are kept only when the check digit is right, because
    eight bare digits are far more often a phone number or an amount.
    """
    out = []
    for m in _ISSN.finditer(text or ""):
        raw = m.group(0)
        n = f"{m.group(1)}-{m.group(2)}{m.group(3).upper()}"
        has_hyphen = len(raw) == 9 and not raw[4].isspace()
        if not has_hyphen and not is_valid(n):
            continue
        if n not in out:
            out.append(n)
    return out
